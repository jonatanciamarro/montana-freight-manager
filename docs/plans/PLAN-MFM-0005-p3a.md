# PLAN-MFM-0005: Onda P3a — Hardening, Backup e Publicação HTTPS

> **Skill**: `plan_v2` · **ADR**: [ADR-004](../adr/ADR-004-p3a-hardening-deploy.md) · **Ticket**: `MFM-0005`

---

## 1. Problema & KPIs

Tornar o sistema usável em campo e resiliente antes do marketing. **KPIs**: backup restaurável verificado por teste; `/health` público < 20 ms; headers de segurança em todas as respostas; 429 após 5 logins inválidos; 92 testes atuais sem regressão.

## 2. Matriz de Trade-offs

| Critério | Opção A (Recomendada) | Opção B (Alternativa) |
| :--- | :--- | :--- |
| **Publicação** | Cloudflare quick tunnel (grátis, PC ligado) | VPS paga 24/7 |
| **Backup** | `sqlite3.backup` + retenção 30 dias | `copy` do arquivo (inconsistente com WAL) |
| **Logs** | JSON por request com request-id | Log texto livre |
| **Rate limit** | Memória por processo | Redis/DB (complexidade extra) |
| **Health** | Endpoint público sem PII | Sem endpoint |

## 3. Contratos (novos DTOs)

```python
class HealthRead(FrozenDTO):
    status: str          # "ok" | "degraded"
    version: str
    database: str        # "ok" | "error"
    timestamp: datetime

class BackupInfo(FrozenDTO):
    name: str
    size_bytes: int
    created_at: datetime
```

`Settings` ganha: `backup_dir: str = "./data/backups"`, `backup_keep: int = 30`, `cookie_secure: bool = False`, `login_max_attempts: int = 5`, `login_window_seconds: int = 300`.

## 4. STRIDE

- **Spoofing**: rate limit de login + cookie `Secure` opcional + senha scrypt.
- **Tampering**: backups somente leitura por convenção; restore manual documentado.
- **Repudiation**: logs JSON com request-id e actor autenticado nas rotas mutáveis.
- **Information Disclosure**: `/health` não expõe caminhos, versões de sessão nem PII; logs sem corpo de requisição.
- **Denial of Service**: rate limit de login; timeouts de DB já existentes.
- **Elevation of Privilege**: nenhuma rota nova mutável sem `require_user`.

## 5. Rollback & Blast Radius

- Blast radius: inicialização e middleware; banco intacto.
- Rollback: `git revert` do commit; desligar túnel; backups antigos permanecem.
- Restore: parar o servidor, substituir `data/mfm.sqlite3` pelo arquivo escolhido em `data/backups/`, reiniciar.

## 6. Roteiro de Arquivos

```text
app/core.py            # + settings de backup/segurança
app/backup.py          # backup_database(), prune_backups(), latest_backup()
app/middleware.py      # RequestContextMiddleware (request-id + log JSON), SecurityHeadersMiddleware
app/api.py             # + GET /health (público), rate limit no login
app/main.py            # + middlewares, backup diário no lifespan
tests/test_backup.py
tests/test_api_hardening.py
tests/test_performance_smoke.py
start.bat             # backup antes do alembic upgrade
deploy/start_tunnel.bat
deploy/install_cloudflared.ps1
docs/DEPLOYMENT.md
README.md
```

## 7. Síntese Staff

- **Analogia**: “caixa-preta do avião” — backup e logs contam a história mesmo quando algo falha.
- **Macete**: use a API de backup do SQLite (não copie o arquivo) para consistência com WAL.
- **Defesa de entrevista**: disponibilidade barata primeiro (túnel), com caminho de migração para VPS sem reescrever o domínio.
