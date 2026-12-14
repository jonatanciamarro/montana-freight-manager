# AUDIT.md — Fase 0 (Discovery & Auditoria)

> Projeto: **Montana Freight Manager — E2E Business Operations**
> Workspace: `C:\Users\WDAGUtilityAccount\Downloads\sistema fretes`
> Data: 2026-12-14 · Ticket: `MFM-0001`

## 1. Inventário do workspace

| Item | Estado |
|---|---|
| Código de aplicação (`src/`, `tests/`, frontend) | ❌ inexistente — projeto greenfield |
| Repositório Git | ❌ não inicializado |
| Framework Corp-Pipeline (`.agents/`, `.opencode/`) | ✅ integrado (hooks, skills, comandos, registries) |
| `.venv` | ✅ Python 3.11.9 com `corporate-engineer` editable (`dev,test,onnx`) |
| Artefatos ONNX (`models/model_int8.onnx`) | ✅ presentes (System-One neural) |
| `state.md` / `AGENTS.md` / `opencode.json` | ✅ presentes |
| `.env` no workspace | ✅ presente (`OPENROUTER_API_KEY`, `CORP_SWARM_*`, `COARENA_*`) — valores não inspecionados |

## 2. Ambiente e ferramentas detectadas

| Ferramenta | Versão / Estado |
|---|---|
| Python | 3.11.9 (`.venv` + runtime `uv`) |
| uv | ✅ (gerenciador de dependências) |
| Node.js | ✅ v24.15.0 (`C:\Program Files\nodejs`) |
| npm/npx | ⚠️ existem junto ao Node, mas a pasta não está no PATH desta sessão |
| Git | ✅ 2.55.0 |
| GitHub CLI | ✅ autenticado (`jonatanciamarro`) |
| Docker / Docker Compose | ❌ indisponível |
| PostgreSQL / psql | ❌ indisponível |
| MCP Corporate Engineer | ✅ 24 tools conectadas |
| OpenRouter (LLM) | ✅ chave no `.env` (swarm LLM validado) |

## 3. Capacidades do framework disponíveis

- **Pipeline**: Fases 0→6 com Red Team/Transcendência/Re-Verificação, Gates 1/2, Staff Mentor, Pre-Flight.
- **Skills relevantes**: `corp-pipeline`, `grill-me_v2`, `plan_v2`, `o-que-voce-faria`, `staff-mentor`, `tdd-workflow`, `python-patterns`, `python-testing`, `api-design`, `security-review`, `architecture-decision-records`, `verification-loop`, `agentic-engineering`, `mcp-server-patterns`.
- **MCP tools**: `dialectic`, `frontier_advise`, `quality_gate`, `swarm_consensus`, `staff_brief`, `blast_radius`, `ast_symbols`, `eval_scorecard`, `sysinit_probe`, entre outras.

## 4. Lacunas técnicas (gaps)

1. Sem repositório Git nem histórico de commits.
2. Sem `pyproject.toml`, dependências de aplicação ou estrutura de código.
3. Sem banco de dados disponível localmente (Docker/PostgreSQL ausentes).
4. Sem toolchain de frontend instalada (`npm` fora do PATH da sessão).
5. Sem CI/CD, migrations ou suíte de testes do produto.
6. Sem dados reais de operação (abastecimentos, pedágios, odômetros) — apenas parâmetros iniciais.

## 5. Riscos e restrições identificadas

| Risco | Impacto | Mitigação inicial |
|---|---|---|
| Sem PostgreSQL/Docker no ambiente | Alto para o stack proposto | SQLite no MVP via SQLAlchemy (schema portável); Postgres/Supabase quando disponível |
| Valores financeiros imprecisos | Alto (dinheiro) | `Decimal`/`Numeric` em todo o domínio; nunca `float` |
| Custos iniciais são estimativas | Médio | Calibração contínua com odômetro, abastecimento e pedágio reais |
| LGPD / dados de clientes | Médio | Minimização de dados, consentimento, export/delete, sem PII em logs |
| Offline em campo | Médio | PWA com fila local para registros críticos |
| Sem credenciais de deploy | Médio | Rodar localmente primeiro; Supabase/Cloud só se aprovado |
| Dependências pagas | Médio | Documentar custo/alternativas antes de adotar |
| Sandbox Windows sem admin | Baixo/Médio | Ferramentas portáteis (uv/Python/Node já funcionam) |

## 6. Premissas não bloqueantes (a validar no grill)

- Banco local SQLite no MVP (compatível com migração futura para PostgreSQL).
- Aplicação em português (pt-BR) para o operador.
- Single-tenant inicial, mas modelos preparados para multi-tenant.
- LLM via OpenRouter (já configurado), com fallback determinístico.
- Interface mobile-first (PWA) + dashboard desktop.

## 7. Menor fatia vertical útil (proposta)

**Cotação → Ordem de Serviço → Execução → Financeiro** para um cliente e um veículo:

1. Cadastro de veículos (Montana/NMAX) com parâmetros de consumo.
2. Cadastro de clientes.
3. Motor de precificação determinístico (custo operacional, margem, preço mínimo).
4. Cotação gerada a partir de um destino.
5. Conversão em ordem de serviço.
6. Registro de execução (km inicial/final, abastecimento, pedágio, despesas).
7. Contabilização de receita e contribuição real.
8. Testes unitários/integração/E2E dessa fatia.

## 8. Veredito da Fase 0

Workspace limpo, ambiente funcional para desenvolvimento local (Python/Node/Git/LLM), porém sem banco relacional e sem Docker. A arquitetura deve ser decidida com essas restrições em mente. Prosseguir para Fase 1 (grill-me_v2 + plan_v2) após parecer do frontier advisor (`CONFIRM`, Degrau 2).
