# ADR-005: Onda P3b — Marketing e Crescimento

- **Status**: Aceito
- **Data**: 2026-12-14
- **Autores / Decisores**: Operador (Montana Freight) + Corp-Pipeline / Frontier Staff Advisor
- **Ticket / Contexto**: `MFM-0006`

---

## 1. Contexto e Declaração do Problema

O sistema já cobre operação, finanças, contratos e inteligência (104 testes verdes, publicado com HTTPS). O que falta da Fase 7 é o lado voltado ao mercado: uma presença pública, captura de leads, indicações e materiais comerciais, medidos por analytics.

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas (formulário público)
- [x] Segurança e Compliance (LGPD, anti-spam)
- [x] Facilidade de Manutenção
- [x] Tempo de Entrega

## 3. Opções Consideradas

### Opção A: Landing no próprio FastAPI + captura de lead + indicações + materiais (Escolhida)
- **Descrição**: página pública `/site` com catálogo, cidades e CTA WhatsApp; formulário cria Lead; cada cliente tem código de indicação; mensagens por segmento e one-pager PDF; analytics de visitas e conversão por origem.
- **Prós**:
  - (+) Sem novo deploy ou domínio; mesma stack e banco.
  - (+) Leads já entram no pipeline existente.
  - (+) `referral_code` rastreia aquisição sem coletar dados extras.
- **Contras**:
  - (-) HTML servido pelo backend (sem SEO avançado/SSG).
  - (-) Exposição pública exige anti-spam e atenção à LGPD.

### Opção B: Site separado (Astro/Next) + integração via API
- **Descrição**: landing em outro projeto/domínio.
- **Prós**:
  - (+) SEO e performance melhores.
- **Contras**:
  - (-) Novo deploy, domínio e CORS antes de validar o canal.

## 4. Decisão Escolhida & Justificativa

Adotar a **Opção A**:
1. **Landing** pública em `/site` (sem auth), contando visitas em `landing_views`, com catálogo, cidades atendidas (Rio Claro, Limeira, Piracicaba, Araras, Americana, São Carlos), CTA WhatsApp e formulário com honeypot + limites.
2. **Captura de lead**: `POST /site/contact` cria Lead no pipeline existente (`source=landing` ou `indicacao` quando há `ref`).
3. **Indicações**: `customers.referral_code` único (gerado no cadastro/backfill) e `leads.referred_by_customer_id`.
4. **Materiais comerciais**: mensagens por segmento (template + LLM opcional) e one-pager PDF reutilizando `fpdf2`.
5. **Analytics**: visitas da landing e conversão por origem dos leads.

## 5. Consequências & Impactos

- **Positivas**: canal de aquisição mensurável, reuso do CRM e do gerador de PDF.
- **Negativas / Riscos a Mitigar**:
  - Spam no formulário → honeypot, validação e rate limit em memória.
  - LGPD → coletar apenas nome/telefone/cidade/mensagem, sem campos sensíveis.
  - Landing sem SEO avançado → aceitável para o MVP; site dedicado fica como evolução.
