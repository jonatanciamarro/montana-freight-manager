"""Marketing e crescimento: landing publica, materiais comerciais e analytics."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from fpdf import FPDF
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contracts import (
    LeadStage,
    MarketingAnalytics,
    MarketingCatalog,
    MarketingMessage,
    MarketingMessageRequest,
    ServiceCatalogItem,
    SourceStat,
)
from app.core import Settings
from app.models import LandingView, Lead

CITIES = (
    "Rio Claro",
    "Limeira",
    "Piracicaba",
    "Araras",
    "Americana",
    "São Carlos",
)
SERVICES = (
    ServiceCatalogItem(
        code="entrega-local",
        title="Entrega local",
        description="Coletas e entregas rápidas dentro de Rio Claro.",
    ),
    ServiceCatalogItem(
        code="intermunicipal",
        title="Frete intermunicipal",
        description="Transporte entre Rio Claro e cidades da região.",
    ),
    ServiceCatalogItem(
        code="pecas-urgentes",
        title="Peças e documentos urgentes",
        description="Entrega expressa de peças, documentos e pequenos volumes.",
    ),
    ServiceCatalogItem(
        code="moto-express",
        title="Moto express",
        description="Agilidade para volumes pequenos com a NMAX.",
    ),
    ServiceCatalogItem(
        code="contrato-b2b",
        title="Contrato recorrente B2B",
        description="Rotas fixas e demanda previsível para empresas.",
    ),
)

CONVERSION_QUANT = Decimal("0.0001")


def _latin(text: str) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def _whatsapp_link(settings: Settings) -> str:
    digits = "".join(ch for ch in (settings.business_phone or "") if ch.isdigit())
    return f"https://wa.me/55{digits}" if digits else "#contato"


def catalog(settings: Settings) -> MarketingCatalog:
    return MarketingCatalog(
        business_name=settings.business_name,
        business_city=settings.business_city,
        business_phone=settings.business_phone or None,
        cities=list(CITIES),
        services=list(SERVICES),
    )


def render_landing(settings: Settings, *, ref: str | None = None) -> str:
    services_html = "".join(
        f"<li><strong>{item.title}</strong> — {item.description}</li>" for item in SERVICES
    )
    cities_html = " · ".join(CITIES)
    referral = (ref or "").strip().upper()
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{settings.business_name} — Fretes e entregas em {settings.business_city}</title>
<style>
  :root {{ --green:#0f3d2e; --sand:#f5f7f4; }}
  * {{ box-sizing:border-box; }}
  body {{
    margin:0; font-family:"Segoe UI",system-ui,sans-serif;
    color:#1b1f1d; background:var(--sand);
  }}
  header {{ background:var(--green); color:#fff; padding:2.5rem 1.2rem; text-align:center; }}
  header h1 {{ margin:0 0 .4rem; font-size:1.9rem; }}
  header p {{ margin:0 0 1.2rem; opacity:.9; }}
  .cta {{
    display:inline-block; background:#25d366; color:#06301b; font-weight:700;
    padding:.7rem 1.2rem; border-radius:10px; text-decoration:none;
  }}
  main {{ max-width:760px; margin:0 auto; padding:1.2rem; }}
  section {{
    background:#fff; border:1px solid #dfe6e1; border-radius:14px;
    padding:1.2rem; margin-top:1rem;
  }}
  h2 {{ font-size:1.05rem; margin:0 0 .7rem; color:var(--green); }}
  ul {{ padding-left:1.1rem; line-height:1.6; }}
  input, textarea {{
    width:100%; padding:.6rem; margin-bottom:.6rem;
    border:1px solid #dfe6e1; border-radius:8px; font:inherit;
  }}
  button {{
    background:var(--green); color:#fff; border:0; border-radius:8px;
    padding:.7rem 1rem; font-weight:700; cursor:pointer;
  }}
  .hp {{ position:absolute; left:-9999px; }}
  footer {{ text-align:center; color:#6b7772; font-size:.8rem; padding:1.5rem; }}
</style>
</head>
<body>
<header>
  <h1>{settings.business_name}</h1>
  <p>Fretes e entregas em {settings.business_city} e região com carro de carga e moto.</p>
  <a class="cta" href="{_whatsapp_link(settings)}">Falar no WhatsApp</a>
</header>
<main>
  <section>
    <h2>Serviços</h2>
    <ul>{services_html}</ul>
  </section>
  <section>
    <h2>Onde atendemos</h2>
    <p>{cities_html}</p>
  </section>
  <section id="contato">
    <h2>Peça uma cotação</h2>
    <form id="lead-form">
      <input name="name" placeholder="Seu nome ou empresa" required maxlength="120">
      <input name="phone" placeholder="WhatsApp / telefone" maxlength="30">
      <input name="city" value="{settings.business_city}" maxlength="80">
      <textarea name="message" placeholder="O que você precisa transportar?"
        maxlength="1000"></textarea>
      <input type="hidden" name="ref" value="{referral}">
      <input name="website" class="hp" tabindex="-1" autocomplete="off">
      <button type="submit">Enviar</button>
    </form>
    <p id="result"></p>
  </section>
</main>
<footer>{settings.business_name} · {settings.business_city} · Atendimento com hora marcada</footer>
<script>
document.getElementById('lead-form').addEventListener('submit', async (event) => {{
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target).entries());
  const result = document.getElementById('result');
  try {{
    const response = await fetch('/site/contact', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify(data),
    }});
    result.textContent = response.ok
      ? 'Recebemos seu contato! Retornaremos em breve.'
      : 'Não foi possível enviar. Tente novamente.';
    if (response.ok) event.target.reset();
  }} catch (error) {{
    result.textContent = 'Falha de conexão. Tente novamente.';
  }}
}});
</script>
</body>
</html>
"""


def generate_message(payload: MarketingMessageRequest, settings: Settings) -> MarketingMessage:
    company = payload.company_name or "sua empresa"
    template = (
        f"Olá, {company}! Sou operador de fretes em {settings.business_city} e atendo entregas "
        f"locais e regionais com carro de carga e moto. Para o segmento de {payload.segment}, "
        "posso ajudar com coletas e entregas urgentes de peças, documentos e pequenos volumes. "
        "Tenho disponibilidade de rota fixa ou avulsa. "
        "Posso enviar uma tabela de preços por destino?"
    )
    if settings.openrouter_api_key:
        from app.assistant import generate_text

        prompt = (
            "Escreva uma mensagem curta de WhatsApp, em portugues do Brasil, para prospeccao "
            f"comercial de uma empresa do segmento {payload.segment} chamada {company}. "
            "O remetente e um operador autonomo de fretes com carro de carga e moto. "
            "Nao invente precos; termine com uma pergunta de baixo compromisso."
        )
        text = generate_text(prompt, settings)
        if text:
            return MarketingMessage(message=text, source="llm")
    return MarketingMessage(message=template, source="template")


def render_flyer_pdf(settings: Settings) -> bytes:
    pdf = FPDF()
    pdf.set_title(_latin(settings.business_name))
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.multi_cell(
        0,
        12,
        _latin(settings.business_name),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(
        0,
        6,
        _latin(f"Fretes e entregas em {settings.business_city} e região — carro de carga e moto."),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "Serviços", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for item in SERVICES:
        pdf.multi_cell(
            0,
            6,
            _latin(f"- {item.title}: {item.description}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "Atendemos", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, _latin(", ".join(CITIES)), new_x="LMARGIN", new_y="NEXT")
    if settings.business_phone:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12)
        pdf.multi_cell(
            0,
            7,
            _latin(f"WhatsApp: {settings.business_phone}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    return bytes(pdf.output())


def analytics(session: Session) -> MarketingAnalytics:
    landing_views = session.scalar(select(func.count()).select_from(LandingView)) or 0
    leads = list(session.scalars(select(Lead)))
    grouped: dict[str, dict[str, int]] = {}
    for lead in leads:
        source = lead.source or "manual"
        entry = grouped.setdefault(source, {"leads": 0, "won": 0})
        entry["leads"] += 1
        if lead.stage == LeadStage.WON.value:
            entry["won"] += 1
    by_source = [
        SourceStat(
            source=source,
            leads=entry["leads"],
            won=entry["won"],
            conversion_rate=(Decimal(entry["won"]) / Decimal(entry["leads"])).quantize(
                CONVERSION_QUANT, rounding=ROUND_HALF_UP
            ),
        )
        for source, entry in sorted(grouped.items())
    ]
    return MarketingAnalytics(
        landing_views=int(landing_views),
        leads_total=len(leads),
        referrals=sum(1 for lead in leads if lead.referred_by_customer_id),
        by_source=by_source,
    )
