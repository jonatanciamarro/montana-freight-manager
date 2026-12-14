# Estado Atual do Projeto (`state.md`)

> **Documento Vivo de Estado e Continuidade de Sessão**
> *Este arquivo DEVE ser lido no início de cada sessão por qualquer agente e atualizado ao final de cada entrega para garantir transição suave e contexto perene.*

---

## 1. Visão Geral & Saúde do Projeto

| Métrica / Aspecto | Status Atual | Detalhes |
|---|---|---|
| **Projeto** | `sistema fretes` | Novo projeto operando sob o Corp-Pipeline (Corporate Engineer) |
| **Versão** | `0.1.0` | Python 3.11.9 (`.venv` local) |
| **Branch Ativa** | `main` | 🟢 Commit inicial `0681cdd` (entrega da fatia P0); sem remote configurado |
| **Ambiente Local** | `.venv` (Python 3.11.9) | `corporate-engineer` instalado em modo editável a partir do repositório-fonte, extras `dev,test,onnx` |
| **Armazenamento Total** | 🟢 **72.1 GB Livres** | Workspace em sandbox Windows |
| **Testes (Pytest + Hypothesis)** | 🟢 **128/128 PASS** | Suíte do MVP + P1 + P2 + P3a + P3b + P4a (unit, integração, E2E e performance smoke) em `tests/` |
| **Linter & Formatação (Ruff)** | 🟢 **0 Erros** | `ruff check app tests` limpo |
| **Tipagem Estática (Mypy)** | 🟢 **0 Erros** | `mypy app` limpo (13 arquivos) |
| **Scanner de Segredos** | 🟢 **0 Vazamentos** | Guard `pre_tool_security_guard` ativo no harness |
| **Wiring & Scorecard EDD** | ⚪ **A medir** | Executar `corporate-engineer audit` quando houver código |
| **Orquestrador Central** | 🟢 **Corp-Pipeline Always-On Ativo** | Plugin OpenCode `.opencode/plugins/corp-pipeline/index.js` + hooks em `.agents/hooks.json` |
| **Registros de Capacidades** | 🟢 **Vendorizados** | `.agents/orchestration/` copiado do framework Corporate Engineer |
| **Lifecycle Hooks & MCP** | 🟢 **Disparo Vivo no Harness** | MCP `corporate-engineer` conectado (24 tools) + hooks `SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop` |
| **System-One (ONNX NLI)** | 🟢 **Neural (`onnx-nli`)** | `models/model_int8.onnx` + `tokenizer.json` presentes; inferência real OK (`/sysinit`: `prob=0.02`) |
| **Último `/sysinit`** | 🟡 **DEGRADED (esperado)** | `environment_doctor` PASS, `onnx_nli_probe` PASS, `mcp_stdio_handshake` PASS (24/24), `fast_quality_gate` PASS; WARN: sem repositório Git e adaptadores Claude/Gemini ausentes |

---

## 2. O Que Foi Feito Recentemente

### Onda Concluída ✅ — Adoção do Corporate Engineer / Corp-Pipeline:
- Estrutura `.agents/` (skills, regras, workflows, hooks, plugins) e `.opencode/` (plugin de ciclo de vida + comandos `/pipeline` e `/sysinit`) integradas ao projeto.
- `.venv` criada com Python 3.11.9 e `corporate-engineer` instalado em modo editável (`[dev,test,onnx]`).
- MCP `corporate-engineer` configurado em `opencode.json` apontando para o workspace deste projeto.
- Artefatos ONNX (`model_int8.onnx`, `tokenizer.json`, `config.json`) copiados para `models/`; System-One operando em modo neural.
- `/sysinit` validado: MCP stdio handshake **24/24 tools**, ONNX NLI inferência real, EnvironmentDoctor HEALTHY e fast quality gate PASS.
- Runtime VC++ ajustado localmente (`.venv/Scripts` + `sitecustomize.py`) para carregar `onnxruntime` no sandbox.
- Patch local de UTF-8 em `.agents/orchestration/hooks/run_hook.py` (stdout/stderr em UTF-8) para os hooks emitirem emojis no pipe do Windows; **pode ser sobrescrito em futuras ressincronizações do framework**.

### Onda Concluída ✅ — Verificação Completa do Framework no Projeto:
- **Hooks (5/5)**: `session_start` (contexto injetado), `proactive_advisor` (bloco `[CORP-PIPELINE / PROACTIVE INTELLIGENCE]` observado no loop), `pre_tool_security_guard` (allow para escrita segura, deny para wipe destrutivo, bloqueio real de comando nesta sessão), `post_tool_auto_healer` (corrigiu `mutable_default_argument` via AST) e `session_turnover_gate` (exit 0).
- **MCP (24/24 tools)**: `quality_gate` PASS, `swarm_consensus` APPROVED (2 agentes, modo determinístico), `staff_brief` dossiê completo, `sysinit_probe` executado.
- **Gates**: `gate-advise` GATE_1 `CONFIRM` e GATE_2 `CONFIRM`; pipeline `run --dry-run --auto-approve-gates` executou Fases 0→1.7 e parou no Gate 1 fail-closed (advisor `REPROMPT`) — comportamento correto.
- **Swarm com LLM**: `swarm --llm` executado com as credenciais do `.env` do workspace (`active=True`, modelo `openrouter/meta/muse-ember-1.1:free`, 2 agentes `AGENT_EXECUTED`, consenso `APPROVED`, exit 0).
- **Suíte do framework**: 848/849 testes PASS (1 golden snapshot com drift de classificação de domínio, dependente de catálogo/ONNX, sem relação com esta instalação).

### Onda Concluída ✅ — Fatia Vertical P0 (Backend + PWA):
- **Ticket `MFM-0001`** com ADR-001 (`docs/adr/`) e plano `plan_v2` (`docs/plans/PLAN-MFM-0001-mvp.md`); Red Team retornou `INSUFFICIENT_EVIDENCE` (sem código à época) e Gate 1 aprovado pelo operador.
- **Backend FastAPI** (`app/`): contratos Pydantic v2 frozen, dinheiro em `Decimal`/`Numeric(12,2)`, sessão HMAC + senha scrypt, FSM de OS, precificação determinística, financeiro com contribuição real e dashboard.
- **Banco**: SQLAlchemy 2 + SQLite (WAL/FK) + Alembic com migração inicial validada em ciclo upgrade → downgrade → upgrade.
- **PWA**: React + TypeScript + Vite + vite-plugin-pwa (`frontend/`), telas de login, painel, veículos, clientes, cotação, ordens e financeiro; servida pelo FastAPI quando `frontend/dist` existe.
- **TDD**: RED certificado antes da implementação → GREEN **45/45**; Pre-Flight `ruff 0`, `mypy 0`; smoke test HTTP ao vivo (login, 2 veículos semeados, dashboard, PWA 200).

### Onda Concluída ✅ — P1: CRM, Frota/Combustível e Assistente (`MFM-0002`):
- **CRM/Leads**: estágios do pipeline, score determinístico 0–100, atividades, conversão lead → cliente e sugestão de abordagem (LLM com fallback de template).
- **Frota**: abastecimentos com total calculado, calibração km/L entre tanques cheios (histórico imutável), manutenção com regras configuráveis (km/dias) e alertas `OK/DUE_SOON/OVERDUE`.
- **Assistente**: contexto agregado sem PII, chamada OpenRouter via `httpx` com timeout e fallback local determinístico (`source=llm|local`).
- **Entrega**: TDD RED → GREEN **65/65**, Pre-Flight verde (ruff/mypy/secret scan), PWA com 3 telas novas, migração Alembic aplicada, Gate 2 `CONFIRM`.

### Onda Concluída ✅ — Correções de UI + Breakdown + Qualp (`MFM-0003`):
- **Veículos/Clientes**: edição e exclusão na PWA, coluna de segmento e mensagens de validação legíveis (fim do `[object Object]`), ano numérico.
- **Cotação**: breakdown completo persistido (combustível, pedágio, reservas, custo, mínimo, recomendado, premium, margem) exibido na PWA.
- **Qualp**: cliente `POST /rotas/v4` conforme OpenAPI oficial, com `Access-Token`, parsing de distância/duração/pedágios e degradação segura sem chave; endpoint `POST /api/routes/quote` e botão na cotação.
- **Gerar Rota (site Qualp)**: abre a Qualp e copia origem/destino/ida-e-volta/veículo/consumo médio/combustível para a área de transferência, além de link pré-preenchido do Google Maps (o site da Qualp só aceita deep link com token criptografado da API).
- **Entrega**: TDD RED→GREEN **70/70**, Pre-Flight verde, PWA compilada, migração aplicada, Gate 2 `CONFIRM`.

### Onda Concluída ✅ — P2: Inteligência, Retenção, Contratos e Relatórios (`MFM-0004`):
- **BI determinístico** (`app/intelligence.py`): rentabilidade por cliente/veículo/rota, evolução mensal, eficiência de combustível calibrada, conversão de leads, ticket médio, insights com amostra explícita e narrativa LLM opcional com fallback.
- **Retenção**: clientes inativos (45+ dias), recebíveis em atraso, candidatos a contrato e feedback pendente.
- **Contratos B2B** (`app/contracts_b2b.py`): CRUD, radar de oportunidades/renovações e geração assistida de OS idempotente por período.
- **Feedback** por OS (1–5) agregado por cliente; **relatórios** CSV/PDF autenticados via `fpdf2` (`app/reports.py`).
- **Entrega**: TDD RED→GREEN **92/92**, Pre-Flight verde, PWA com abas Inteligência/Contratos, migração `dbdc966ab646`, Gate 2 `CONFIRM`.

### Onda Concluída ✅ — P3a: Hardening, Backup e Publicação HTTPS (`MFM-0005`):
- **Backup** (`app/backup.py`): cópia consistente via API do SQLite, 1×/dia no startup e antes de migrações (`start.bat`), retenção configurável (30), restauração documentada.
- **Observabilidade** (`app/middleware.py`): `GET /health` público, `X-Request-ID` e log JSON por requisição.
- **Segurança**: headers defensivos, rate limit de login (5 → 429), cookie `Secure` configurável.
- **Deploy HTTPS**: `cloudflared 2026.12.0` instalado, `deploy/start_tunnel.bat`, `docs/DEPLOYMENT.md` (PWA instalável no celular) e `README.md` do produto.
- **Entrega**: TDD RED→GREEN **104/104**, Pre-Flight verde, Gate 2 `CONFIRM`.

### Onda Concluída ✅ — P3b: Marketing e Crescimento (`MFM-0006`):
- **Landing pública** `/site` com catálogo, cidades, CTA WhatsApp e formulário; visitas registradas em `landing_views`.
- **Captura de lead** (`/site/contact`) com honeypot e rate limit; origem `landing`/`indicacao`.
- **Indicações**: `customers.referral_code` único + `leads.referred_by_customer_id`.
- **Materiais**: mensagem por segmento (LLM + template) e one-pager PDF; **analytics** de visitas e conversão por origem; aba Marketing na PWA.
- **Entrega**: TDD RED→GREEN **116/116**, Pre-Flight verde, migração `790ad813db33`, Gate 2 `CONFIRM`.

### Onda Concluída ✅ — P4a: Importação em Lote e Recibos (`MFM-0007`):
- **Importação CSV** (`app/importing.py`): clientes e leads, aliases PT/EN, validação por linha, duplicados pulados/reportados, template baixável e relatório com linha/campo do erro.
- **Recibos** (`app/receipts.py`): PDF por pagamento com cliente, OS, valor, método, data, quitação e assinatura (não substitui documento fiscal).
- **PWA**: aba Dados (upload/colar CSV + relatório) e links de recibo na OS.
- **Entrega**: TDD RED→GREEN **128/128**, Pre-Flight verde, sem mudança de schema, Gate 2 `CONFIRM`.

---

## 3. Próximos Passos

- [ ] Inicializar o projeto (código-fonte, `pyproject.toml`, testes) usando `/pipeline`.
- [ ] Rodar `/sysinit` para o wake-up universal e conferir `READY`.
- [ ] `git init` + primeiro commit quando o escopo inicial estiver definido.

---

## 4. Turnover

| Data | Agente | Resumo |
|---|---|---|
| 2026-12-13 | SubQ Savant | Bootstrap do Corp-Pipeline no projeto `sistema fretes` (MCP + hooks + skills + `.venv`). |
| 2026-12-13 | SubQ Savant | Ressincronização do framework (`.agents`/`.opencode`/modelos) e reinstalação editable; `/sysinit` revalidado (MCP 24/24, ONNX NLI, Doctor HEALTHY, quality gate PASS). |
| 2026-12-14 | SubQ Savant | `MFM-0001`: fatia vertical P0 entregue (FastAPI + SQLite/Alembic + PWA), 45 testes PASS, Pre-Flight verde, Gate 2 aprovado, commit `0681cdd`. |
| 2026-12-14 | SubQ Savant | `MFM-0002`: onda P1 (CRM/leads, frota/combustível, assistente IA), 65 testes PASS, Pre-Flight verde, Gate 2 aprovado. |
| 2026-12-14 | SubQ Savant | `MFM-0003`: correções de UI (editar/excluir, erros legíveis), breakdown da cotação e integração Qualp; 70 testes PASS, Gate 2 aprovado. |
| 2026-12-14 | SubQ Savant | `MFM-0004`: onda P2 (inteligência/BI, retenção, contratos recorrentes, feedback, relatórios CSV/PDF), 92 testes PASS, Pre-Flight verde, Gate 2 aprovado. |
| 2026-12-14 | SubQ Savant | `MFM-0005`: hardening P3a (backup, health/logs, headers, rate limit, túnel HTTPS, docs), 104 testes PASS, Gate 2 aprovado. |
| 2026-12-14 | SubQ Savant | `MFM-0006`: marketing P3b (landing pública, captura de lead, indicações, materiais, analytics), 116 testes PASS, Gate 2 aprovado. |
| 2026-12-14 | SubQ Savant | `MFM-0007`: importação CSV em lote + recibos PDF, 128 testes PASS, Gate 2 aprovado. |
