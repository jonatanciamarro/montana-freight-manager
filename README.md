# Montana Freight Manager

Sistema operacional de negócio para um operador autônomo de fretes em Rio Claro-SP: captação de clientes, precificação determinística, ordens de serviço, execução, financeiro, frota, inteligência e relatórios.

## Stack

- **Backend**: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, SQLite (portável para PostgreSQL).
- **Frontend**: React 18, TypeScript, Vite, PWA (`vite-plugin-pwa`).
- **Qualidade**: pytest, Hypothesis, ruff, mypy, secret scanner.
- **Governança**: Corp-Pipeline (Corporate Engineer) com MCP + lifecycle hooks.

## Módulos

| Módulo | O que faz |
|---|---|
| Painel | indicadores do dia, ordens por status, melhores clientes |
| Veículos | frota (Montana/NMAX), consumo, preço do combustível |
| Clientes | cadastro e histórico |
| Cotação | custo operacional, preço mínimo/recomendado/premium, breakdown, rota Qualp/Google Maps |
| Ordens | cotação → OS, FSM de execução, comprovante de entrega |
| Financeiro | despesas, pagamentos, contribuição real |
| Leads | pipeline comercial, score 0–100, conversão em cliente, abordagem por IA |
| Frota | abastecimentos, consumo calibrado km/L, manutenção e alertas |
| Assistente | perguntas em linguagem natural (LLM + fallback local, sem PII) |
| Contratos | contratos recorrentes B2B, radar de oportunidades, OS assistida |
| Inteligência | rentabilidade por cliente/veículo/rota, evolução, retenção, insights, relatórios CSV/PDF |
| Qualp | site da Qualp embutido (iframe) |

## Rodar

```powershell
start.bat
```

Interface em `http://127.0.0.1:8000`. Para usar no celular em campo, siga [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Testes e qualidade

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check app tests
.venv\Scripts\mypy.exe app
```

## Estrutura

```text
app/           # FastAPI: core, db, models, contracts, pricing, orders, finance, crm, fleet_ops, assistant, intelligence, reports, api
alembic/       # migrações
frontend/      # PWA React/TS
tests/         # unit, integração e E2E
docs/          # AUDIT, ADRs, planos, DEPLOYMENT
.agents/       # Corp-Pipeline (skills, hooks, registries)
```

## Segurança

- Sessão assinada (HMAC) + senha scrypt; rate limit de login.
- Dinheiro sempre em `Decimal`/`NUMERIC`.
- `.env`, banco e modelos ONNX não são versionados.
- Troque `MFM_ADMIN_PASSWORD` antes de expor publicamente.
