"""Backup e retencao do banco SQLite local."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from app.core import utcnow

BACKUP_PREFIX = "mfm_"
BACKUP_SUFFIX = ".sqlite3"


def sqlite_path_from_url(database_url: str) -> Path:
    if not database_url.startswith("sqlite"):
        raise ValueError("Backup automatico suporta apenas bancos SQLite")
    raw = database_url.split("///", 1)[-1]
    if raw in {"", ":memory:"}:
        raise ValueError("Backup requer um arquivo SQLite persistente")
    return Path(raw)


def prune_backups(backup_dir: str | Path, *, keep: int = 30) -> list[Path]:
    directory = Path(backup_dir)
    if not directory.exists() or keep <= 0:
        return []
    backups = sorted(
        directory.glob(f"{BACKUP_PREFIX}*{BACKUP_SUFFIX}"),
        key=lambda path: path.name,
        reverse=True,
    )
    removed: list[Path] = []
    for stale in backups[keep:]:
        stale.unlink()
        removed.append(stale)
    return removed


def latest_backup(backup_dir: str | Path) -> Path | None:
    backups = sorted(
        Path(backup_dir).glob(f"{BACKUP_PREFIX}*{BACKUP_SUFFIX}"),
        key=lambda path: path.name,
        reverse=True,
    )
    return backups[0] if backups else None


def backup_database(
    database_url: str,
    backup_dir: str | Path,
    *,
    now: datetime | None = None,
    keep: int = 30,
) -> Path:
    """Copia consistente via API de backup do SQLite (segura com WAL ativo)."""
    source = sqlite_path_from_url(database_url)
    if not source.exists():
        raise FileNotFoundError(f"Banco SQLite nao encontrado: {source}")
    directory = Path(backup_dir)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = (now or utcnow()).strftime("%Y%m%d_%H%M%S")
    target = directory / f"{BACKUP_PREFIX}{stamp}{BACKUP_SUFFIX}"
    with sqlite3.connect(source) as source_conn, sqlite3.connect(target) as target_conn:
        source_conn.backup(target_conn)
    prune_backups(directory, keep=keep)
    return target


def daily_backup(
    database_url: str,
    backup_dir: str | Path,
    *,
    now: datetime | None = None,
    keep: int = 30,
) -> Path | None:
    """No maximo um backup por dia; retorna None se ja existe o do dia."""
    moment = now or utcnow()
    latest = latest_backup(backup_dir)
    if latest is not None and latest.name.startswith(f"{BACKUP_PREFIX}{moment:%Y%m%d}"):
        return None
    return backup_database(database_url, backup_dir, now=moment, keep=keep)


if __name__ == "__main__":  # pragma: no cover - utilidade operacional
    from app.core import Settings

    settings = Settings()
    path = daily_backup(settings.database_url, settings.backup_dir, keep=settings.backup_keep)
    print(path if path is not None else "Backup do dia ja existe")
