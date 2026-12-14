# ADR-004: Onda P3a — Hardening, Backup e Publicação HTTPS

- **Status**: Aceito
- **Data**: 2026-12-14
- **Autores / Decisores**: Operador (Montana Freight) + Corp-Pipeline / Frontier Staff Advisor
- **Ticket / Contexto**: `MFM-0005`

---

## 1. Contexto e Declaração do Problema

O sistema está funcional localmente (92 testes verdes, GitHub publicado), mas ainda não pode ser usado em campo: a PWA só roda em `127.0.0.1`, sem HTTPS, sem backup automático e sem observabilidade. Antes de marketing (Fase 7), é preciso tornar o sistema confiável e instalável no celular (Fase 8).

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas (backup/restore)
- [x] Segurança e Compliance (headers, rate limit, cookie)
- [x] Facilidade de Manutenção (logs estruturados, health check)
- [x] Tempo de Entrega (sem custo de infraestrutura)

## 3. Opções Consideradas

### Opção A: Hardening local + Cloudflare Tunnel (Escolhida)
- **Descrição**: backup automático do SQLite com retenção, `/health`, logs JSON com request-id, headers de segurança, rate limit de login e publicação via `cloudflared` quick tunnel (HTTPS sem custo, dados permanecem no PC).
- **Prós**:
  - (+) HTTPS imediato no celular sem servidor pago.
  - (+) Nenhuma migração de banco; dados continuam locais.
  - (+) Reversível: desligar o túnel volta ao modo local.
- **Contras**:
  - (-) Depende do PC ligado e do túnel ativo.
  - (-) URL aleatória do quick tunnel muda a cada reinício.

### Opção B: VPS paga + Postgres
- **Descrição**: mover a aplicação para servidor dedicado.
- **Prós**:
  - (+) Disponibilidade 24/7 e domínio estável.
- **Contras**:
  - (-) Custo mensal, credenciais e migração de banco antes de validar uso real.

## 4. Decisão Escolhida & Justificativa

Adotar a **Opção A**, em duas ondas: `MFM-0005` (hardening + deploy) e `MFM-0006` (marketing/landing). Detalhes:
1. **Backup**: cópia consistente via API `sqlite3.backup` (funciona com WAL), antes de cada migração e no máximo 1×/dia no startup; retenção configurável (30 dias).
2. **Observabilidade**: `GET /health` público (sem dados sensíveis), middleware de request-id + log JSON (`método, rota, status, duração`).
3. **Segurança**: headers (`nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`), rate limit de login em memória, cookie `Secure` configurável (`MFM_COOKIE_SECURE=1` atrás do túnel).
4. **Deploy**: `cloudflared` quick tunnel (`trycloudflare.com`) iniciado por script; documentação em `docs/DEPLOYMENT.md`.

## 5. Consequências & Impactos

- **Positivas**: app instalável no celular com HTTPS, dados protegidos por backup, diagnóstico rápido.
- **Negativas / Riscos a Mitigar**:
  - URL do quick tunnel é efêmera → documentar tunnel nomeado (com conta Cloudflare) como evolução.
  - Rate limit é em memória (single process) → suficiente para 1 operador.
  - Exposição pública exige senha forte → alertar sobre `MFM_ADMIN_PASSWORD`.
