# Fonte — Demanda PDRF "Pilar 1 — Fechar o piloto"

> **Tipo:** registro de demanda (entrada de discovery), não é specification
> aprovada nem autoriza implementação.
> **Recebida em:** 2026-12-22, via sessão orquestradora (conversa OpenCode).
> **Solicitante/autoridade:** Product Owner do produto (aprovador designado:
> `tiagoBarbano`, conforme histórico do run `mvp`).

## Escopo solicitado

Conduzir o processo de Product Discovery (PDRF) para o escopo "Pilar 1 —
Fechar o piloto" do Fluxium AI Product Management e produzir um Discovery
Brief pronto para revisão humana do Product Owner.

## Contexto declarado na demanda

- Run SDD `mvp` concluído/terminal (`docs/plan/sdd-runs/mvp.json`;
  deployment `not_applicable`). Este discovery visa uma próxima entrega; o
  run `mvp` não deve ser reaberto nem alterado.
- Plataforma implementada e rodando em Docker (backend FastAPI, frontend
  Next.js, Mongo rs0, Redis, Ollama qwen3:4b, worker de readiness).
- Meta do piloto (specification `mvp` §18.1, decisão confirmada em
  2026-12-21 por `tiagoBarbano`): 1 equipe piloto ativa, ≥5 oportunidades
  registradas, ≥3 Discovery concluídas.

## Features candidatas (lista bruta da demanda, resultado de análise pós-MVP)

1. Gestão de usuários/membros com UI Admin (inexistente; admin semeado
   manualmente via IdentityService no container).
2. Bootstrap do primeiro acesso (sem auto-registro nem fluxo "primeiro
   admin"; barreira de adoção).
3. Notificações de decisões pendentes (in-app/e-mail) — Proposals `PENDING`
   dependem de aprovação humana (RN-001) e ninguém é avisado.
4. Progresso dos Key Results — KR tem `target`/`current_value` mas a demanda
   afirma ausência de atualização de progresso e de visão de andamento do
   ciclo OKR. *(Correção apurada na análise: a atualização via API existe —
   ver discovery-brief.md, seção 6.)*
5. Resolver questão em aberto: Business Plan Canvas vs Detail view. *(A
   demanda atribui a questão à revisão independente; a referência correta é
   `implementation-plan.md` §15 item 2 e §18.5 — ver brief, seção 6.)*
6. Medir NFR-MVP-003 (P95 ≤ 500 ms em operações sem IA) — meta adiada ao
   piloto, sem medição real.
7. Busca e filtros em listas (opportunities, initiatives, products).

## Restrições declaradas

- Não inventar aprovações, aprovadores, datas ou decisões humanas.
- Parar no ponto que exigir decisão do Product Owner.
- Não alterar o run `mvp`.

## Referências consultadas na análise

- `docs/domains/product-management/mvp/specification.md`
- `docs/domains/product-management/mvp/implementation-plan.md` (§15, §18.5)
- `docs/domains/product-management/mvp/reviews/mvp-independent-review.md`
- `docs/plan/sdd-runs/mvp.json`
- Código: `backend/app/shared/auth/identity_router.py`,
  `backend/app/features/okrs/`, `backend/app/features/proposals/`,
  `frontend/src/features/` (verificação de fatos na seção 4 do brief).