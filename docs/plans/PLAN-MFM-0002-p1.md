# PLAN-MFM-0002: Onda P1 — CRM, Frota/Combustível e Assistente

> **Skill**: `plan_v2` · **ADR**: [ADR-002](../adr/ADR-002-p1-crm-fleet-assistant.md) · **Ticket**: `MFM-0002`

---

## 1. Problema & KPIs

Entregar os três pilares P1 sobre o MVP verde: captar clientes com método, medir custo real por km e responder perguntas do negócio em linguagem natural.

- Score de lead determinístico e explicável (0–100).
- Consumo calibrado a partir de odômetro e litros (nunca sobrescrever histórico).
- Alertas de manutenção por km **e** por data, com regras configuráveis.
- Assistente com contexto sem PII e `source` explícito (`llm`/`local`).
- Suíte completa verde e sem regressão dos 45 testes P0.

## 2. Matriz de Trade-offs

| Critério | Opção A (Recomendada) | Opção B (Alternativa) |
| :--- | :--- | :--- |
| **Descoberta de leads** | Assistida por IA (pipeline + score + mensagem) | Scraping automático de empresas na web |
| **Assistente** | LLM via OpenRouter + fallback local | Somente LLM (sem fallback) |
| **Calibração de consumo** | Média ponderada por tanques cheios, histórico imutável | Último abastecimento apenas |
| **Manutenção** | Regras configuráveis por item (km/dias) | Intervalos fixos no código |
| **Custo** | Tokens sob demanda + zero infra extra | Idem + risco de bloqueios/ToS |
| **LGPD** | Nenhum dado pessoal sai do banco | Coleta ativa de dados públicos/pessoais |

## 3. Contratos (novos DTOs)

```python
class LeadStage(StrEnum):
    DISCOVERED; UNQUALIFIED; QUALIFIED; CONTACT_PENDING; CONTACTED
    INTERESTED; NEGOTIATING; PROPOSAL_SENT; WON; LOST; FOLLOW_UP

class LeadCreate(FrozenDTO):
    company_name: str; contact_name: str | None; phone: str | None; email: EmailStr | None
    city: str = "Rio Claro"; segment: str | None
    estimated_monthly_revenue: Decimal = 0; service_frequency: str | None
    source: str | None; notes: str | None

class LeadRead(LeadCreate):
    id: UUID; stage: LeadStage; score: int; conversion_probability: Decimal
    next_action_at: datetime | None; created_at: datetime

class LeadActivityCreate(FrozenDTO):
    kind: str  # CALL|WHATSAPP|EMAIL|VISIT|NOTE
    summary: str
    happened_at: datetime

class OutreachSuggestion(FrozenDTO):
    message: str; source: str  # llm|template

class FuelRecordCreate(FrozenDTO):
    odometer_km: Decimal; liters: Decimal; price_per_liter: Decimal
    fueled_at: datetime; full_tank: bool = True

class FuelRecordRead(FuelRecordCreate):
    id: UUID; vehicle_id: UUID; total_amount: Decimal; created_at: datetime

class ConsumptionRead(FrozenDTO):
    vehicle_id: UUID; calibrated_km_per_l: Decimal | None; samples: int
    baseline_min: Decimal; baseline_max: Decimal

class MaintenanceKind(StrEnum): OIL; FILTER; TIRES; BRAKES; BATTERY; INSPECTION; OTHER

class MaintenanceCreate(FrozenDTO):
    kind: MaintenanceKind; odometer_km: Decimal; cost: Decimal
    performed_at: datetime; workshop: str | None; notes: str | None

class MaintenanceRuleRead(FrozenDTO):
    kind: MaintenanceKind; interval_km: int; interval_days: int

class MaintenanceAlert(FrozenDTO):
    kind: MaintenanceKind; status: str  # OK|DUE_SOON|OVERDUE
    last_km: Decimal | None; due_km: Decimal | None; due_at: datetime | None
    remaining_km: Decimal | None; remaining_days: int | None

class AssistantQuestion(FrozenDTO):
    question: str = Field(min_length=3, max_length=500)

class AssistantAnswer(FrozenDTO):
    answer: str; source: str  # llm|local
    model: str | None = None
```

**Erros**: mesmos códigos do P0 (`400/401/404/409/422`) + `502` apenas se o LLM falhar **e** não houver fallback possível.

## 4. STRIDE

- **Spoofing**: todos os endpoints novos exigem sessão; lead → cliente exige ação explícita.
- **Tampering**: score e calibração são funções puras determinísticas; histórico imutável (append-only).
- **Repudiation**: `audit_logs` para mutações de leads, abastecimento, manutenção e consultas ao assistente.
- **Information Disclosure**: o contexto do LLM agrega dados e exclui telefone/e-mail/documento/nome de contato; `.env` nunca vai ao frontend.
- **DoS**: `httpx` com timeout curto; limite de tamanho da pergunta; nenhuma chamada LLM sem pergunta.
- **EoP**: assistant é read-only; nenhum agente executa escrita sem endpoint explícito.

## 5. Rollback & Blast Radius

- Blast radius: tabelas novas (`leads`, `lead_activities`, `fuel_records`, `maintenance_records`, `maintenance_rules`) e 3 telas novas; nenhum contrato P0 é alterado.
- Rollback: `alembic downgrade -1` + `git revert` do commit da onda; dados P0 intactos.

## 6. Roteiro de Arquivos

```text
app/models.py                 # + Lead, LeadActivity, FuelRecord, MaintenanceRecord, MaintenanceRule
app/contracts.py              # + DTOs acima
app/crm.py                    # score_lead(), CRUD de leads/atividades, conversão, sugestão de abordagem
app/fleet_ops.py              # abastecimento, calibração km/L, manutenção, regras e alertas
app/assistant.py              # contexto agregado (sem PII), chamada LLM httpx + fallback local
app/api.py                    # + routers /leads, /vehicles/{id}/fuel, /maintenance, /assistant
app/seeds.py                  # + regras de manutenção padrão
alembic/versions/...          # migração da onda
tests/test_crm_leads.py       # RED
tests/test_fleet_ops.py       # RED
tests/test_assistant.py       # RED
frontend/src/App.tsx          # + telas Leads, Frota, Assistente
```

## 7. Síntese Staff

- **Analogia**: “extrato bancário com conferência” — cada abastecimento é uma linha que recalibra a média, sem apagar as anteriores.
- **Macete**: calibre consumo só entre tanques cheios (diferença de odômetro ÷ litros) e trate o resto como amostra parcial.
- **Defesa de entrevista**: manter funções puras (score, km/L, alertas) testáveis por unidade separadas de I/O (LLM, banco).
