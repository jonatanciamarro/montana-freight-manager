# ADR-003: Onda P2 — Inteligência, Retenção e Contratos Recorrentes

- **Status**: Aceito
- **Data**: 2026-12-14
- **Autores / Decisores**: Operador (Montana Freight) + Corp-Pipeline / Frontier Staff Advisor
- **Ticket / Contexto**: `MFM-0004`

---

## 1. Contexto e Declaração do Problema

Com P0 e P1 entregues (70 testes verdes, MCP/hooks ativos), o negócio precisa transformar histórico em decisão: saber qual cliente/veículo/rota dá dinheiro, detectar clientes esfriando, formalizar contratos recorrentes B2B e exportar relatórios. Marketing/landing page é um produto público separado e fica fora desta onda.

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas
- [x] Facilidade de Manutenção e Débito Técnico
- [x] Segurança e Compliance (LGPD)
- [x] Tempo de Entrega

## 3. Opções Consideradas

### Opção A: Inteligência determinística + retenção + contratos com OS assistida (Escolhida)
- **Descrição**: agregações SQL em `Decimal` (rentabilidade, evolução, eficiência, conversão), insights determinísticos com narrativa LLM opcional; alertas de retenção; contratos recorrentes com radar e geração assistida de OS; relatórios CSV e PDF.
- **Prós**:
  - (+) Números auditáveis e reprodutíveis; LLM só redige.
  - (+) Nenhum dado pessoal sai do banco além do agregado.
  - (+) Contratos viram receita operacional sem automação cega.
- **Contras**:
  - (-) Previsões são estatística simples, não ML.
  - (-) PDF exige dependência extra (`fpdf2`).

### Opção B: Previsões via LLM e automação mensal de contratos
- **Descrição**: LLM calcula previsões e o sistema emite OS/cobranças sozinho.
- **Prós**:
  - (+) Menos código de análise.
- **Contras**:
  - (-) Números não determinísticos (inaceitável para dinheiro).
  - (-) Ações automáticas com consequência financeira sem humano no loop.

## 4. Decisão Escolhida & Justificativa

Adotar a **Opção A**:
1. **Inteligência**: endpoints de overview e insights calculados no backend (`SUM/AVG` em `Numeric`), com `narrative` opcional via LLM do `.env` e fallback determinístico.
2. **Retenção**: alertas de clientes inativos (sem serviço há > 45 dias), pagamentos em atraso, candidatos a contrato e feedback pendente.
3. **Contratos**: CRUD com valor mensal, frequência, vigência e template de serviço; radar de oportunidades; geração assistida de cotação + OS (nunca automática).
4. **Feedback**: nota 1–5 + comentário por OS, agregada por cliente.
5. **Relatórios**: CSV nativo e PDF via `fpdf2`, com registry de relatórios e download autenticado.

## 5. Consequências & Impactos

- **Positivas**: decisão orientada por dados, retenção acionável, receita recorrente formalizada e relatórios para contabilidade.
- **Negativas / Riscos a Mitigar**:
  - Amostras pequenas podem enganar → todo insight declara `samples`/confiança e nunca afirma causalidade.
  - PDF com acentos exige encoding correto → testes verificam o conteúdo.
  - Geração de OS a partir de contrato não pode duplicar OS → checagem de duplicidade.
