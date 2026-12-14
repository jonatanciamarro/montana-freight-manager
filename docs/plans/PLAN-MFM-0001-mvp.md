# PLAN-MFM-0001: MVP Operacional do Montana Freight Manager

> **Skill**: `plan_v2` · **ADR**: [ADR-001](../adr/ADR-001-mvp-architecture.md) · **Ticket**: `MFM-0001`
> **RequestFeedback**: true · **UserFacing**: true

---

## 1. Declaração do Problema & Drivers de Negócio

Construir a primeira fatia vertical operacional do Montana Freight Manager: o operador cadastra veículos e clientes, recebe um pedido, calcula o preço com custo real por km, gera a cotação, converte em ordem de serviço, executa a entrega (km, despesas, comprovante) e enxerga a contribuição real do serviço no financeiro.

**KPIs de sucesso técnicos e de negócio**
- Preço mínimo e recomendado calculados de forma determinística (0 uso de `float` em dinheiro).
- Contribuição real = receita recebida − despesas reais da OS, com rastreabilidade.
- Fluxo E2E cotação → OS → execução → pagamento coberto por teste automatizado.
- Tempo de resposta p95 < 200 ms para endpoints locais.
- Nenhum segredo/PII em logs ou no repositório.

## 2. Matriz de Trade-offs de Arquitetura

| Critério | Opção A (Recomendada) | Opção B (Alternativa) |
| :--- | :--- | :--- |
| **Arquitetura** | Monólito modular FastAPI, domínios isolados por pacote | Microsserviços por domínio (comercial/financeiro/frota) |
| **Persistência** | SQLite (WAL, FK on) via SQLAlchemy + Alembic, portável a PostgreSQL | PostgreSQL/Supabase desde o início |
| **Precificação** | Motor determinístico server-side (Decimal), testável por unidade | Fórmulas no frontend |
| **Offline** | Fila local PWA apenas para registros críticos (OS/despesas) | Sem offline (online-only) |
| **Latência estimada** | Baixa (<200 ms p95 local) | Varia por serviço/rede |
| **Custo de Infra/Tokens** | Zero infraestrutura; LLM só na onda P1 | Custo recorrente de cloud/DB |
| **Complexidade Cognitiva** | Baixa/média (um processo, fronteiras explícitas) | Alta (deploys, rede, consistência) |
| **Tolerância a Falhas** | Média (backup do arquivo + migrations reversíveis) | Alta (replicação gerenciada) |

Decisão: **Opção A** (ver ADR-001).

## 3. Contratos Formais & DTOs (Shift-Left)

Convenções: `Money = Decimal` quantizado em 2 casas (BRL); IDs `UUID`; timestamps timezone-aware; DTOs Pydantic v2 `frozen=True`.

```python
# app/domain/shared/money.py
Money = Decimal  # quantize(Decimal("0.01"), ROUND_HALF_UP)

# app/domain/fleet/contracts.py
class VehicleKind(str, Enum): CAR = "CAR"; MOTORCYCLE = "MOTORCYCLE"
class FuelType(str, Enum): ETHANOL = "ETHANOL"; GASOLINE = "GASOLINE"; FLEX = "FLEX"

class VehicleCreate(BaseModel):
    kind: VehicleKind
    make: str; model: str; year: int
    fuel_type: FuelType
    consumption_km_per_l_min: Decimal  # > 0
    consumption_km_per_l_max: Decimal  # >= min
    fuel_price_per_l: Decimal
    plate: str | None = None

class VehicleRead(VehicleCreate):
    id: UUID
    active: bool = True

# app/domain/customers/contracts.py
class CustomerCreate(BaseModel):
    name: str
    document: str | None = None  # CPF/CNPJ, mascarado em logs
    phone: str | None = None
    email: EmailStr | None = None
    city: str = "Rio Claro"
    segment: str | None = None
    payment_terms_days: int = 0
    notes: str | None = None

class CustomerRead(CustomerCreate):
    id: UUID

# app/domain/pricing/contracts.py
class PricingRequest(BaseModel):
    vehicle_id: UUID
    distance_km: Decimal
    return_distance_km: Decimal = Decimal("0")
    tolls: Decimal = Decimal("0")
    extra_costs: Decimal = Decimal("0")
    target_margin: Decimal = Decimal("0.30")  # 0 < margin < 1
    customer_price: Decimal | None = None

class PricingResult(BaseModel):
    fuel_cost: Money
    toll_cost: Money
    maintenance_reserve: Money
    tire_reserve: Money
    depreciation_reserve: Money
    extra_costs: Money
    total_operational_cost: Money
    minimum_price: Money
    recommended_price: Money
    premium_price: Money
    expected_contribution: Money
    expected_margin: Decimal

# app/domain/services/contracts.py
class QuotationStatus(str, Enum):
    DRAFT = "DRAFT"; SENT = "SENT"; ACCEPTED = "ACCEPTED"; REJECTED = "REJECTED"; EXPIRED = "EXPIRED"

class ServiceStatus(str, Enum):
    ACCEPTED = "ACCEPTED"; SCHEDULED = "SCHEDULED"; IN_PROGRESS = "IN_PROGRESS"
    PICKED_UP = "PICKED_UP"; DELIVERED = "DELIVERED"; AWAITING_PAYMENT = "AWAITING_PAYMENT"
    PAID = "PAID"; CLOSED = "CLOSED"; CANCELLED = "CANCELLED"; FAILED = "FAILED"

class QuotationCreate(BaseModel):
    customer_id: UUID; vehicle_id: UUID
    origin: str; destination: str
    distance_km: Decimal; return_distance_km: Decimal = Decimal("0")
    price: Money; cost_estimate: Money
    valid_until: datetime | None = None
    notes: str | None = None

class ServiceOrderRead(BaseModel):
    id: UUID; quotation_id: UUID; status: ServiceStatus
    odometer_start_km: Decimal | None = None
    odometer_end_km: Decimal | None = None
    actual_distance_km: Money | None = None
    delivered_at: datetime | None = None
    proof_of_delivery: str | None = None

# app/domain/finance/contracts.py
class ExpenseCategory(str, Enum):
    FUEL = "FUEL"; TOLL = "TOLL"; MAINTENANCE = "MAINTENANCE"; TIRES = "TIRES"
    PARKING = "PARKING"; FOOD = "FOOD"; OTHER = "OTHER"

class ExpenseCreate(BaseModel):
    service_order_id: UUID
    category: ExpenseCategory
    amount: Money  # > 0
    paid_at: datetime
    note: str | None = None

class PaymentMethod(str, Enum):
    PIX = "PIX"; CASH = "CASH"; CARD = "CARD"; TRANSFER = "TRANSFER"

class PaymentCreate(BaseModel):
    service_order_id: UUID
    amount: Money
    method: PaymentMethod
    received_at: datetime
    note: str | None = None

class ServiceContribution(BaseModel):
    service_order_id: UUID
    revenue: Money
    expenses: Money
    contribution: Money
    margin: Decimal
```

**Erros**: `400` contrato inválido · `401` não autenticado · `404` recurso inexistente · `409` transição de status inválida · `422` validação semântica · `500` erro interno sem vazamento de stack.

**FSM da OS** (transições permitidas apenas):
`ACCEPTED → SCHEDULED → IN_PROGRESS → PICKED_UP → DELIVERED → AWAITING_PAYMENT → PAID → CLOSED`, com `CANCELLED` a partir de estados não finalizados e `FAILED` a partir de `IN_PROGRESS`/`PICKED_UP`.

## 4. Modelagem de Ameaças (STRIDE)

- **Spoofing**: senha com hash (argon2/bcrypt), cookie de sessão `HttpOnly`, `SameSite=Lax`, expiração; usuário único no MVP.
- **Tampering**: validação Pydantic em toda borda, transições de FSM centralizadas, constraints no banco, dinheiro em `NUMERIC(12,2)`.
- **Repudiation**: `audit_logs` append-only para mutações financeiras e de OS (quem/quando/antes/depois).
- **Information Disclosure**: PII mínima, mascaramento de documento/telefone em logs, `.env` no `.gitignore`, sem chave de LLM no frontend.
- **Denial of Service**: limite de tentativas de login, `max_length` nos payloads, timeout de requisição.
- **Elevation of Privilege**: endpoints financeiros exigem sessão; agentes de IA (P1) nunca escrevem sem aprovação humana.

## 5. Estratégia de Rollback & Blast Radius

- **Blast Radius**: aplicação greenfield e single-tenant; o impacto máximo é o banco local `data/mfm.sqlite3` e a PWA servida localmente. Nenhum consumidor externo.
- **Rollback**:
  1. Backup automático do SQLite antes de cada `alembic upgrade` (cópia datada em `data/backups/`).
  2. `alembic downgrade -1` para reverter a última migração; restaurar backup se necessário.
  3. Código revertido via `git revert` do commit da onda (branch isolada por ticket).
  4. Frontend PWA: rollback do build estático (versionado por commit).

## 6. Roteiro Cirúrgico de Execução

```text
Raiz
├── pyproject.toml                  # deps backend: fastapi, uvicorn, sqlalchemy, alembic, pydantic-settings, passlib, python-jose/itsdangerous, pytest, httpx, hypothesis
├── app/
│   ├── main.py                     # FastAPI app factory + routers
│   ├── core/{config,db,money,security,logging,errors}.py
│   ├── domain/
│   │   ├── fleet/{contracts,models,service,repository}.py
│   │   ├── customers/{contracts,models,service,repository}.py
│   │   ├── pricing/{contracts,engine}.py
│   │   ├── services/{contracts,models,fsm,service,repository}.py
│   │   ├── finance/{contracts,models,service,repository}.py
│   │   └── identity/{contracts,models,service}.py
│   ├── api/{deps,routers/{auth,vehicles,customers,quotations,service_orders,finance,dashboard}.py}
│   └── seeds/catalog.py            # veículos e tabela de preços iniciais do master prompt
├── alembic/ + alembic.ini
├── tests/
│   ├── unit/{test_money,test_pricing_engine,test_service_fsm}.py
│   ├── integration/{test_api_vehicles,test_api_customers,test_api_quotations,test_api_finance}.py
│   └── e2e/test_business_lifecycle.py
└── frontend/
    ├── package.json / vite.config.ts / tsconfig.json
    └── src/{app,pages/{Dashboard,Customers,Vehicles,Quotations,ServiceOrders,Finance},api,components}
```

**Sequência atômica**: (1) scaffold + config + DB + migration inicial; (2) contratos e testes RED de dinheiro/precificação; (3) engine de precificação GREEN; (4) fleet/customers CRUD + testes; (5) cotação → OS + FSM; (6) execução/despesas/pagamentos; (7) dashboard financeiro; (8) PWA mínima; (9) E2E + pre-flight (pytest, ruff, mypy, secret scanner, audit --wiring).

## 7. Síntese Pedagógica & Defesa Staff

- **Analogia**: "Planta hidráulica com etiqueta de lacração" — antes de quebrar a parede, o engenheiro consulta a planta (Blast Radius) e, se nada mudou (hash SHA-256 igual), não precisa inspecionar de novo.
- **Macetes de produção**: AST vence regex/substring em auditoria de código; testes cirúrgicos orientados pelo raio de impacto.
- **Defesa de entrevista**: análise estrutural via AST + cache endereçado por conteúdo (SHA-256), escolhida em vez de confiar apenas em testes pós-implementação.

## 8. Red Team, Transcendência & Re-Verificação (Fases 1.5–1.7)

- **Veredito**: `INSUFFICIENT_EVIDENCE` (não bloqueado; `residual_risk=LOW`).
- **Eixos**: `CONCURRENCY`, `FAULT_TOLERANCE`, `PRIVILEGE_MCP`, `NETWORK_TIMEOUTS`, `DATA_INTEGRITY` → `UNKNOWN` (sem código-fonte no workspace para evidência AST; cobertura 0/5).
- **Vulnerabilidades**: 0 detectadas; nenhum hardening necessário nesta rodada.
- **Matriz de Caos (obrigatória na Fase 2)**:
  - `CHAOS-001` — Injeção de caos baseline: timeout e cancelamento; garante encerramento limpo de recursos sem vazamentos; cenário TDD `test_chaos_baseline_cancellation` (descritivo).
- **Leitura honesta**: o selo `VERIFIED` só será obtido após existir código para o Red Team analisar; a próxima rodada dialética deve ocorrer sobre os módulos reais (`pricing`, `fsm`, `finance`, `money`).
