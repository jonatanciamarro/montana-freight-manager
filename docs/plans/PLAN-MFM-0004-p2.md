# PLAN-MFM-0004: Onda P2 — Inteligência, Retenção e Contratos

> **Skill**: `plan_v2` · **ADR**: [ADR-003](../adr/ADR-003-p2-intelligence-retention-contracts.md) · **Ticket**: `MFM-0004`

---

## 1. Problema & KPIs

Transformar histórico em decisão e receita recorrente: rentabilidade por cliente/veículo/rota, evolução de receita, eficiência de combustível, conversão de leads, retenção e contratos B2B. **KPIs**: todo insight determinístico com amostra explícita; CSV/PDF exportáveis autenticados; OS gerada de contrato sem duplicidade; 0 `float` em dinheiro.

## 2. Matriz de Trade-offs

| Critério | Opção A (Recomendada) | Opção B (Alternativa) |
| :--- | :--- | :--- |
| **Insights** | Agregações SQL determinísticas + narrativa LLM opcional | LLM calcula direto |
| **Contratos** | CRUD + radar + OS assistida | Geração automática mensal |
| **PDF** | `fpdf2` (puro Python, offline) | WeasyPrint (exige GTK no Windows) |
| **Retenção** | Alertas calculados na consulta | Tabela de alertas materializada |
| **Dados** | Sem novas tabelas para BI | Snapshots pré-calculados |

## 3. Contratos (novos DTOs)

```python
class ContractFrequency(StrEnum): DAILY; WEEKLY; BIWEEKLY; MONTHLY
class ContractCreate(FrozenDTO):
    customer_id: UUID; title: str; monthly_value: Decimal; frequency: ContractFrequency
    start_date: date; end_date: date | None = None
    vehicle_id: UUID | None = None
    origin: str; destination: str
    distance_km: Decimal; return_distance_km: Decimal = 0
    notes: str | None = None
class ContractRead(ContractCreate):
    id: UUID; active: bool; created_at: datetime
class FeedbackCreate(FrozenDTO):
    rating: int  # 1..5
    comment: str | None = None
class FeedbackRead(FeedbackCreate):
    id: UUID; service_order_id: UUID; created_at: datetime
class ProfitabilityRow(FrozenDTO):
    key: str; label: str; revenue: Decimal; expenses: Decimal; contribution: Decimal
class MonthlyRevenue(FrozenDTO):
    month: str; revenue: Decimal; expenses: Decimal; contribution: Decimal
class Insight(FrozenDTO):
    code: str; severity: str  # INFO|WARNING|OPPORTUNITY
    title: str; detail: str; samples: int
class IntelligenceOverview(FrozenDTO):
    by_customer: list[ProfitabilityRow]; by_vehicle: list[ProfitabilityRow]
    by_route: list[ProfitabilityRow]; revenue_evolution: list[MonthlyRevenue]
    fuel_efficiency: dict[str, Decimal | None]
    lead_conversion_rate: Decimal; average_ticket: Decimal
    insights: list[Insight]; narrative: str | None = None
class RetentionReport(FrozenDTO):
    inactive_customers: list[dict]; overdue_receivables: list[dict]
    contract_candidates: list[dict]; pending_feedback: list[dict]
```

**Erros**: `404` contrato/OS inexistente · `409` contrato inativo ou OS duplicada · `422` validação · `400` relatório desconhecido.

## 4. STRIDE

- **Spoofing/Tampering**: endpoints autenticados; contrato validado (valor > 0, datas coerentes); OS gerada só por endpoint explícito.
- **Repudiation**: `audit_logs` para contrato, feedback e geração de OS.
- **Information Disclosure**: relatórios exigem sessão; narrativa LLM recebe apenas agregados.
- **DoS**: período limitado (máx. 24 meses), sem varredura de arquivos.
- **EoP**: nenhuma ação financeira automática.

## 5. Rollback & Blast Radius

- Tabelas novas (`contracts`, `customer_feedback`); nenhum contrato P0/P1 alterado.
- Rollback: `alembic downgrade -1` + `git revert`; dados antigos intactos.

## 6. Roteiro de Arquivos

```text
app/models.py        # + Contract, CustomerFeedback
app/contracts.py     # + DTOs acima
app/contracts_b2b.py # CRUD, radar e geração assistida de OS
app/intelligence.py  # agregações, insights, retenção e narrativa LLM
app/reports.py       # registry CSV/PDF (fpdf2)
app/api.py           # + /contracts, /intelligence, /retention, /reports, /feedback
app/seeds.py         # sem novos seeds obrigatórios
tests/test_contracts.py
tests/test_intelligence.py
tests/test_reports.py
tests/test_feedback.py
frontend/src/{types.ts,api.ts,App.tsx}  # abas Inteligência e Contratos + downloads
```

## 7. Síntese Staff

- **Analogia**: “raio-x do negócio” — o BI mostra o esqueleto (receita, custo, margem) sem inventar carne.
- **Macete**: toda previsão simples declara a amostra e nunca vira certeza; LLM só escreve, não calcula.
- **Defesa de entrevista**: separar cálculo (determinístico) de narrativa (LLM) mantém dinheiro auditável.
