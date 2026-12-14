# ADR-006: Onda P4a — Importação em Lote e Recibos de Pagamento

- **Status**: Aceito
- **Data**: 2026-12-14
- **Autores / Decisores**: Operador (Montana Freight) + Corp-Pipeline / Frontier Staff Advisor
- **Ticket / Contexto**: `MFM-0007`

---

## 1. Contexto e Declaração do Problema

O operador já usa o sistema (116 testes verdes, publicado no GitHub). Faltam duas capacidades operacionais simples e de alto valor: migrar dados existentes em massa (planilhas de clientes/leads) e comprovar pagamentos com recibo em PDF para o cliente.

## 2. Drivers de Decisão

- [x] Confiabilidade (importação linha a linha com relatório)
- [x] Segurança e Compliance (LGPD, sem upload persistido)
- [x] Facilidade de Manutenção
- [x] Tempo de Entrega

## 3. Opções Consideradas

### Opção A: CSV como texto JSON + recibos gerados sob demanda (Escolhida)
- **Descrição**: `POST /api/import` recebe `csv_text` (a PWA lê o arquivo localmente), valida linha a linha com Pydantic e devolve relatório; recibos em PDF por pagamento via `fpdf2`.
- **Prós**:
  - (+) Nenhum arquivo é gravado no servidor (LGPD).
  - (+) Sem dependência de multipart; fácil de testar.
  - (+) Reuso direto dos DTOs e do gerador de PDF existente.
- **Contras**:
  - (-) Arquivos grandes trafegam como texto (limite de 2 MB imposto).

### Opção B: Upload multipart + armazenamento temporário
- **Descrição**: `UploadFile` salvo em disco e processado.
- **Prós**:
  - (+) Suporta arquivos grandes.
- **Contras**:
  - (-) Exige `python-multipart` e gestão de retenção/limpeza de PII.

## 4. Decisão Escolhida & Justificativa

Adotar a **Opção A**:
1. **Importação** de `customers` e `leads` por CSV com cabeçalho PT-BR ou EN (aliases), validação por linha, duplicados ignorados e reportados (`created/skipped/failed` + erros com linha e campo).
2. **Template** CSV baixável por entidade.
3. **Recibos**: PDF por pagamento individual com cliente, OS, valor, método, data, texto de quitação e assinatura do operador.
4. **UI**: aba “Dados” para importar (arquivo lido no navegador) e links de recibo na OS.

## 5. Consequências & Impactos

- **Positivas**: migração de planilhas sem digitação; comprovante profissional para o cliente.
- **Negativas / Riscos a Mitigar**:
  - CSV malformado → relatório detalhado em vez de exceção.
  - Recibo sem valor jurídico fiscal → texto deixa claro que é recibo de pagamento, não NF.
  - Duplicados por nome/telefone → heurística documentada e configurável (`skip_duplicates`).
