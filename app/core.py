"""Configuracao, dinheiro, erros de dominio e seguranca local."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

CENT = Decimal("0.01")
_SCRYPT_PARAMS = {"n": 2**14, "r": 8, "p": 1}
SESSION_COOKIE = "mfm_session"


class Settings(BaseSettings):
    """Configuracao por ambiente (prefixo MFM_, opcionalmente via .env)."""

    model_config = SettingsConfigDict(
        env_prefix="MFM_", env_file=".env", extra="ignore", populate_by_name=True
    )

    database_url: str = "sqlite:///./data/mfm.sqlite3"
    session_secret: str = "dev-secret-change-me"
    session_ttl_hours: int = 12
    admin_username: str = "operator"
    admin_password: str = "changeme"
    seed_data: bool = True
    # Reaproveita as chaves ja existentes no .env do projeto.
    openrouter_api_key: str = Field(default="", validation_alias="OPENROUTER_API_KEY")
    assistant_model: str = Field(default="", validation_alias="CORP_SWARM_MODEL")
    qualp_api_key: str = Field(default="", validation_alias="QUALP_API_KEY")
    qualp_base_url: str = "https://api.qualp.com.br"
    backup_dir: str = "./data/backups"
    backup_keep: int = 30
    cookie_secure: bool = False
    login_max_attempts: int = 5
    login_window_seconds: int = 300
    business_name: str = "Montana Freight"
    business_phone: str = ""
    business_city: str = "Rio Claro"
    contact_max_attempts: int = 10
    contact_window_seconds: int = 600


def money(value: object) -> Decimal:
    """Converte para Decimal com 2 casas (BRL), nunca float silencioso."""
    if isinstance(value, float):
        value = repr(value)
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def utcnow() -> datetime:
    return datetime.now(UTC)


class DomainError(Exception):
    """Erro de negocio mapeado para HTTP pelo handler da API."""

    status_code = 400


class AuthError(DomainError):
    status_code = 401


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


class RateLimitError(DomainError):
    status_code = 429


class LoginRateLimiter:
    """Janela deslizante em memoria (single-process) para frear brute force."""

    def __init__(self, *, max_attempts: int = 5, window_seconds: int = 300) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        cutoff = now - self.window_seconds
        return [moment for moment in self._attempts.get(key, []) if moment > cutoff]

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key, time.monotonic())) >= self.max_attempts

    def register_failure(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._attempts[key] = self._recent(key, now) + [now]

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)


# ---------------------------------------------------------------------------
# Senhas (scrypt da stdlib, sem dependencia externa)
# ---------------------------------------------------------------------------
def hash_password(password: str, *, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT_PARAMS)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, salt_hex, digest_hex = encoded.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=bytes.fromhex(salt_hex), **_SCRYPT_PARAMS
    )
    return hmac.compare_digest(digest.hex(), digest_hex)


# ---------------------------------------------------------------------------
# Sessao assinada (HMAC-SHA256), sem dependencia externa
# ---------------------------------------------------------------------------
def create_session_token(
    username: str,
    secret: str,
    ttl_hours: int = 12,
    *,
    now: datetime | None = None,
) -> str:
    moment = now or utcnow()
    payload = {
        "sub": username,
        "exp": int((moment + timedelta(hours=ttl_hours)).timestamp()),
    }
    raw = (
        base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        .decode("ascii")
        .rstrip("=")
    )
    signature = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{signature}"


def verify_session_token(token: str, secret: str, *, now: datetime | None = None) -> str | None:
    try:
        raw, signature = token.rsplit(".", 1)
    except ValueError:
        return None
    expected = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    try:
        padded = raw + "=" * (-len(raw) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    except (ValueError, TypeError):
        return None
    if not isinstance(payload, dict):
        return None
    exp = payload.get("exp")
    if not isinstance(exp, int) or exp < int((now or utcnow()).timestamp()):
        return None
    subject = payload.get("sub")
    return subject if isinstance(subject, str) else None
