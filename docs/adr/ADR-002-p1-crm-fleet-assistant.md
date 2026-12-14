# ADR-002: Onda P1 — CRM assistido, Frota/Combustível e Assistente de IA

- **Status**: Aceito
- **Data**: 2026-12-14
- **Autores / Decisores**: Operador (Montana Freight) + Corp-Pipeline / Frontier Staff Advisor
- **Ticket / Contexto**: `MFM-0002`

---

## 1. Contexto e Declaração do Problema

A fatia P0 (precificação → OS → execução → financeiro) está entregue e verde (45 testes). O negócio agora precisa de: (a) captar e organizar novos clientes, (b) medir combustível e manutenção reais para substituir estimativas por dados operacionais, e (c) consultar o negócio em linguagem natural. O operador é uma única pessoa e não pode virar administrador de um CRM pesado.

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas
- [x] Facilidade de Manutenção e Débito Técnico
- [x] Segurança e Compliance (LGPD)
- [x] Tempo de Entrega

## 3. Opções Consideradas

### Opção A: Prospecção assistida + calibração real + assistente com fallback (Escolhida)
- **Descrição**: Pipeline de leads com score determinístico e sugestão de abordagem por IA; abastecimentos/odômetro/manutenção que calibram o consumo real e geram alertas; assistente que monta um contexto agregado do banco e consulta o LLM do `.env`, degradando para um resumo local se a chave/rede falhar.
- **Prós**:
  - (+) Sem scraping nem coleta de dados pessoais; respeita LGPD.
  - (+) Custos reais passam a substituir estimativas com histórico preservado.
  - (+) Assistente útil mesmo offline.
- **Contras**:
  - (-) Descoberta de empresas reais na web fica para P2.
  - (-) Respostas do LLM variam; mitigadas por contexto determinístico e fallback.

### Opção B: Descoberta automática de leads na web + assistente 100% LLM
- **Descrição**: Agente de browser buscando empresas e assistente sem fallback.
- **Prós**:
  - (+) Alcance comercial imediato.
- **Contras**:
  - (-) Risco de scraping, bloqueios e exposição de dados; sem revisão humana.
  - (-) Assistente inútil sem internet/rede.

## 4. Decisão Escolhida & Justificativa

Adotar a **Opção A**:
1. **CRM/Leads**: pipeline com estágios explícitos, score transparente (0–100), atividades, conversão lead → cliente e sugestão de abordagem (IA com fallback de template).
2. **Frota/Combustível**: registros de abastecimento (odômetro, litros, preço, tanque cheio), calibração de km/L por diferença de odômetro entre tanques cheios, registros de manutenção com intervalos **configuráveis** (regras semeadas, editáveis), alertas `OK / DUE_SOON / OVERDUE`.
3. **Assistente**: contexto agregado (sem telefone/e-mail/documentos de clientes), chamada OpenAI-compatible (OpenRouter) via `httpx`, timeout curto e fallback local determinístico; `source` explícito na resposta (`llm` | `local`).

## 5. Consequências & Impactos

- **Positivas**: mais receita potencial (leads), custos reais (calibração) e decisão assistida (IA), tudo local e testável.
- **Negativas / Riscos a Mitigar**:
  - Custo de tokens por consulta → contexto compacto e modelo configurável.
  - Chave de API no `.env` → nunca exposta ao frontend; `.env` no `.gitignore`.
  - Intervalos de manutenção não podem ser inventados → regras explícitas e editáveis.
