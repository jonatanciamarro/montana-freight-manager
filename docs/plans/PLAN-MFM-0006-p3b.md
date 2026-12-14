# PLAN-MFM-0006: Onda P3b — Marketing e Crescimento

> **Skill**: `plan_v2` · **ADR**: [ADR-005](../adr/ADR-005-p3b-marketing.md) · **Ticket**: `MFM-0006`

---

## 1. Problema & KPIs

Gerar demanda mensurável: presença pública, captura de leads, indicações e materiais comerciais. **KPIs**: `/site` público < 100 ms; lead criado pelo formulário com origem correta; código de indicação único por cliente; PDF comercial válido; analytics com conversão por origem.

## 2. Matriz de Trade-offs

| Critério | Opção A (Recomendada) | Opção B (Alternativa) |
| :--- | :--- | :--- |
| **Landing** | HTML no FastAPI (`/site`) | Site separado (Astro/Next) |
| **Captura** | Lead no pipeline existente | Planilha/CRM externo |
| **Indicação** | Código único por cliente | Campo livre de origem |
| **Materiais** | Template + LLM opcional + PDF | Só texto manual |
| **Analytics** | Visitas em tabela + conversão por origem | Somente conversão |

## 3. Contratos (novos DTOs)

```python
class ContactRequest(FrozenDTO):
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    city: str = Field(default="Rio Claro", max_length=80)
    message: str | None = Field(default=None, max_length=1000)
    ref: str | None = Field(default=None, max_length=16)
    website: str | None = None  # honeypot: deve vir vazio

class ContactCreated(FrozenDTO):
    status: str
    lead_id: UUID | None

class MarketingMessageRequest(FrozenDTO):
    segment: str = Field(min_length=1, max_length=80)
    company_name: str | None = Field(default=None, max_length=120)

class MarketingMessage(FrozenDTO):
    message: str
    source: str  # llm|template

class SourceStat(FrozenDTO):
    source: str
    leads: int
    won: int
    conversion_rate: Decimal

class MarketingAnalytics(FrozenDTO):
    landing_views: int
    leads_total: int
    referrals: int
    by_source: list[SourceStat]
```

`CustomerRead` ganha `referral_code: str | None`; `LeadRead` ganha `referred_by_customer_id: UUID | None`.

## 4. STRIDE

- **Spoofing**: formulário público com honeypot e rate limit; nenhuma sessão é criada.
- **Tampering**: validação Pydantic (tamanhos máximos), `ref` só vincula se o código existir.
- **Repudiation**: leads guardam origem e `referred_by_customer_id`; auditoria das ações internas.
- **Information Disclosure**: landing não expõe dados internos; analytics exige auth; material PDF só contém catálogo público.
- **Denial of Service**: rate limit do contato e payloads limitados.
- **Elevation of Privilege**: `/site*` não tem acesso a dados privados; `/api/marketing/*` exige `require_user`.

## 5. Rollback & Blast Radius

- Novas colunas (`customers.referral_code`, `leads.referred_by_customer_id`) e tabela `landing_views`.
- Rollback: `alembic downgrade -1` + `git revert`; rotas públicas novas deixam de existir.

## 6. Roteiro de Arquivos

```text
app/models.py       # + LandingView, Customer.referral_code, Lead.referred_by_customer_id
app/contracts.py    # + DTOs acima
app/marketing.py    # catalogo, mensagens, PDF, analytics
app/landing.py      # HTML publico + intake de contato (via crm.create_lead)
app/api.py          # + public_router /site, /site/contact; /api/marketing/*
app/seeds.py        # backfill de referral_code
tests/test_marketing.py
frontend/src/{types.ts,api.ts,App.tsx}  # aba Marketing (materiais + analytics)
```

## 7. Síntese Staff

- **Analogia**: “cartão de visita que anota quem entrou na loja” — a landing captura e o analytics mede.
- **Macete**: honeypot silencioso vence captcha para um operador único.
- **Defesa de entrevista**: capturar o lead no mesmo pipeline evita CRM paralelo e perda de contexto.
