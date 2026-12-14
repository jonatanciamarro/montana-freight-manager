# PLAN-MFM-0007: Onda P4a — Importação em Lote e Recibos

> **Skill**: `plan_v2` · **ADR**: [ADR-006](../adr/ADR-006-p4a-import-receipts.md) · **Ticket**: `MFM-0007`

---

## 1. Problema & KPIs

Migrar dados em massa e comprovar pagamentos. **KPIs**: importação com relatório por linha; nenhuma linha inválida gravada; recibo PDF válido com valor em `Decimal`; zero regressão de 116 testes.

## 2. Matriz de Trade-offs

| Critério | Opção A (Recomendada) | Opção B (Alternativa) |
| :--- | :--- | :--- |
| **Transporte do CSV** | Texto JSON (navegador lê o arquivo) | Multipart + arquivo temporário |
| **Duplicados** | Pular e reportar | Atualizar existentes |
| **Recibo** | PDF por pagamento | Consolidado por OS |
| **Validação** | Pydantic por linha com relatório | Tudo ou nada |

## 3. Contratos (novos DTOs)

```python
class ImportEntity(StrEnum):
    CUSTOMERS = "customers"
    LEADS = "leads"

class ImportRequest(FrozenDTO):
    entity: ImportEntity
    csv_text: str = Field(min_length=1, max_length=2_000_000)
    skip_duplicates: bool = True

class ImportRowError(FrozenDTO):
    line: int
    field: str | None = None
    message: str

class ImportReport(FrozenDTO):
    entity: ImportEntity
    total: int
    created: int
    skipped: int
    failed: int
    errors: list[ImportRowError]
```

**Recibo**: `GET /api/payments/{payment_id}/receipt.pdf` → `application/pdf` (404 se não existir, 401 sem sessão).

## 4. STRIDE

- **Spoofing**: endpoints autenticados.
- **Tampering**: validação Pydantic por linha; valores monetários em `Decimal`.
- **Repudiation**: `audit_logs` para cada importação e recibo emitido? (importação registra relatório no audit).
- **Information Disclosure**: CSV não é persistido; recibo só do próprio operador autenticado; sem PII em logs.
- **Denial of Service**: limite de 2 MB e de linhas (1000).
- **Elevation of Privilege**: sem ações automáticas.

## 5. Rollback & Blast Radius

- Sem novas tabelas ou colunas; apenas endpoints e módulos.
- Rollback: `git revert` do commit; dados importados podem ser desativados pela UI (soft delete) ou removidos manualmente.

## 6. Roteiro de Arquivos

```text
app/importing.py     # parse/aliases/validacao/duplicados/report
app/receipts.py      # recibo PDF por pagamento (fpdf2)
app/contracts.py     # + DTOs de importacao
app/api.py           # + POST /import, GET /import/template.csv, GET /payments/{id}/receipt.pdf
tests/test_importing.py
tests/test_receipts.py
frontend/src/{types.ts,api.ts,App.tsx}  # aba Dados + links de recibo
```

## 7. Síntese Staff

- **Analogia**: “portaria com crachá” — cada linha só entra se passar na validação; as rejeitadas recebem o motivo escrito.
- **Macete**: normalizar cabeçalhos (acentos/caixa/aliases) antes de validar.
- **Defesa de entrevista**: processar em lote com relatório parcial mantém a operação utilizável mesmo com planilha suja.
