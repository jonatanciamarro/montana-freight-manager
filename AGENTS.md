# AGENTS.md — sistema fretes

Este projeto opera sob o **Corp-Pipeline** (framework Corporate Engineer), com MCP e lifecycle hooks ativos via OpenCode.

## Invariantes de operação

1. **Corp-Pipeline por padrão**: toda tarefa entra no loop de orquestração (Fases 0–6) descrito em `.agents/workflows/pipeline.md`; use o comando `/pipeline`.
2. **Estado vivo**: leia `state.md` no início da sessão e atualize antes de concluir qualquer trabalho.
3. **Shift-Left TDD**: escreva o teste que falha em `tests/` antes de alterar a implementação.
4. **Tipagem estrita**: PEP 8, Python 3.11, type hints explícitos e Pydantic v2 nos contratos.
5. **Pre-Flight obrigatório**: rode `/sysinit` e o audit de qualidade antes de entregar.
6. **Registros canônicos**: capacidades, skills, workflows e ferramentas ficam em `.agents/orchestration/`.

## Comandos úteis

- Wake-up: `.venv\Scripts\python.exe -m corporate_engineer.cli sysinit --format markdown`
- Pipeline: `.venv\Scripts\python.exe -m corporate_engineer.cli run --ticket <TICKET> --task "<tarefa>"`
- Auditoria: `.venv\Scripts\python.exe -m corporate_engineer.cli audit`
- Testes: `.venv\Scripts\python.exe -m pytest`
