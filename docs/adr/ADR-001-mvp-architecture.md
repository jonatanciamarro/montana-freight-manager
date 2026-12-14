# ADR-001: Arquitetura do MVP do Montana Freight Manager

- **Status**: Aceito
- **Data**: 2026-12-14
- **Autores / Decisores**: Operador (Montana Freight) + Corp-Pipeline / Frontier Staff Advisor
- **Ticket / Contexto**: `MFM-0001`

---

## 1. Contexto e Declaração do Problema

Operador autônomo de fretes em Rio Claro-SP (1 pessoa, Chevrolet Montana 2013 flex + Yamaha NMAX 160) precisa de um sistema operacional de negócio que cubra prospecção, CRM, precificação, ordens de serviço, execução física, financeiro, frota, manutenção, retenção e inteligência. O projeto é greenfield: o workspace não tem código de aplicação, banco relacional local, Docker nem PostgreSQL. O valor precisa chegar cedo: o dono do negócio precisa decidir preços e medir lucro real por serviço, não apenas cadastrar fretes.

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas
- [x] Latência e Escalabilidade (SLAs)
- [x] Facilidade de Manutenção e Débito Técnico
- [x] Segurança e Compliance Corporativo (LGPD)
- [x] Tempo de Entrega (Time-to-Market)

## 3. Opções Consideradas

### Opção A: Monólito modular local (FastAPI + SQLite portável + PWA React) (Escolhida)
- **Descrição**: Backend FastAPI com camadas de domínio (Pydantic v2 + SQLAlchemy 2 + Alembic), banco SQLite local no MVP com schema portável para PostgreSQL, frontend React/TS/Vite como PWA mobile-first, um único processo de desenvolvimento.
- **Prós**:
  - (+) Roda no PC atual sem Docker/Postgres; zero custo de infraestrutura.
  - (+) Migração para PostgreSQL/Supabase viável sem reescrever o domínio.
  - (+) Um só deploy, fácil de operar e depurar por uma pessoa.
- **Contras**:
  - (-) SQLite tem concorrência de escrita limitada (aceitável para 1 operador).
  - (-) Sem isolamento de serviços (mitigado por fronteiras de módulo).

### Opção B: Supabase + microserviços desde o início
- **Descrição**: PostgreSQL gerenciado no Supabase, autenticação gerenciada e serviços separados por domínio.
- **Prós**:
  - (+) Escala horizontal e auth pronta.
- **Contras**:
  - (-) Exige internet, credenciais e custo recorrente desde o dia 1.
  - (-) Complexidade operacional desproporcional para 1 operador; atrasa o primeiro valor.

## 4. Decisão Escolhida & Justificativa

Adotar a **Opção A** com as seguintes decisões consolidadas na entrevista `grill-me_v2`:

1. **MVP = fatia vertical operacional P0**: veículos + clientes + precificação + cotação + ordem de serviço + execução + financeiro básico (receita, despesa, contribuição real), com testes E2E.
2. **Persistência**: SQLite local via SQLAlchemy, `Numeric`/`Decimal` para dinheiro e Alembic desde o primeiro commit; portabilidade para PostgreSQL preservada.
3. **Autenticação**: login local simples (usuário único, senha com hash e sessão).
4. **Assistente de IA**: entra na onda P1, após o fluxo operacional estar fechado e testado.
5. **Frontend**: PWA React/TS/Vite mínima, apenas as telas da fatia P0 (dashboard, clientes, veículos, cotação, OS, financeiro), mobile-first.
6. **Arquitetura**: monólito modular com domínios explícitos (`identity`, `fleet`, `customers`, `pricing`, `services`, `finance`, `agents`), sem microserviços.

## 5. Consequências & Impactos

- **Positivas**:
  - Primeiro fluxo de negócio funcional em pouco tempo, com custo zero de infraestrutura.
  - Domínio financeiro determinístico e testável desde o início.
  - Caminho de migração para PostgreSQL/Supabase documentado.
- **Negativas / Riscos a Mitigar**:
  - SQLite pode limitar concorrência futura → migração planejada.
  - Custos iniciais são estimativas → calibração com odômetro/abastecimento/pedágio reais.
  - PWA offline exige fila local e resolução de conflitos → testes de caos dedicados.
