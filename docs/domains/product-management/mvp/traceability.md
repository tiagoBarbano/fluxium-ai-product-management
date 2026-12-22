# Traceability — Fluxium AI Product Management MVP

> **Domínio:** `product-management` • **Feature:** `mvp`
> **Specification:** `docs/domains/product-management/mvp/specification.md`
> **Implementation Plan:** `docs/domains/product-management/mvp/implementation-plan.md`
> **Run SDD:** `docs/plan/sdd-runs/mvp.json`
>
> Matriz reconciliada na etapa `traceability` do run `mvp` (2026-12-21):
> numeração canônica da specification consolidada (`REQ-MVP-001` a
> `REQ-MVP-012`, `AC-MVP-001` a `AC-MVP-012`, `NFR-MVP-###`, `RN-###`).
> O mapeamento da numeração legada está na seção 2.
>
> `traceability.completed` no run exige matriz atualizada e checklist
> preenchido, ou justificativas para itens não aplicáveis.

---

## 1. Matriz Requisito -> Critério -> Implementação -> Testes

> Coluna Código derivada dos marcadores `SDD:` no código
> (`python3 sdd/scripts/check_traceability.py <specification> backend frontend`
> — resultado: "ok: marcadores consistentes com a specification").
> Observação do kit: o validador reconhece apenas `REQ-\d{3}`; os IDs deste
> projeto são `REQ-MVP-\d{3}` (IDs estáveis herdados do PRD v0.1, decisão
> registrada na specification), portanto os marcadores `REQ-MVP-###` são
> verificados manualmente por este grep e pela matriz abaixo.

### 1.1 Requisitos funcionais

| Requisito | Critério | Código (backend) | Código (frontend) | Testes | Status |
|---|---|---|---|---|---|
| REQ-MVP-001 Isolamento de workspace | AC-MVP-001 | `shared/auth/auth_model.py`, `shared/auth/authorization.py`, `shared/auth/security.py`, `features/workspaces/service.py`; checagem de workspace em todos os Services de feature | `src/lib/authorization.ts`, `src/components/app-shell.tsx` | `tests/unit/test_auth.py`; testes cross-workspace de `products`, `okrs`, `evidence`, `hypotheses`, `initiatives`; integração `test_product_discovery_mongo.py::test_mongodb_filters_isolate_tenant_and_workspace` | `concluido` |
| REQ-MVP-002 Gestão de Product | AC-MVP-002 | `features/products/{router,service,repository,domain,schemas}` | `src/features/products/`, `src/app/workspace/products/page.tsx` | `tests/unit/features/products/` (24); E2E `workspace/flow-01-product-objective.spec.ts` | `concluido` |
| REQ-MVP-003 Registro de Opportunity | AC-MVP-003 | `features/opportunities/{router,service,repository,domain,schemas}` | `src/features/opportunities/`, `src/app/workspace/opportunities/` | `tests/unit/features/opportunities/` (21); E2E `workspace/flow-02-opportunity-discovery.spec.ts` | `concluido` |
| REQ-MVP-004 Sessão de Discovery | AC-MVP-004 | `features/discovery/*` (sessão, mensagens, contexto, transição `NEW -> DISCOVERY`, modo manual) | `src/features/discovery/`, `src/app/workspace/opportunities/[opportunityId]/discovery/page.tsx` | `tests/unit/features/discovery/` (10); integração `test_discovery_service_transitions_opportunity_and_persists_messages`; E2E `flow-02`, `flow-03-discovery-manual.spec.ts` | `concluido` |
| REQ-MVP-005 Problem/Evidence/Hypothesis com origem | AC-MVP-005 | `features/business_problems/*`, `features/evidence/*`, `features/hypotheses/*` | `src/features/business-problems/`, `src/features/evidence/`, `src/features/hypotheses/` | `tests/unit/features/business_problems/` (13), `evidence/` (3), `hypotheses/` (3); integração `test_evidence_links_problem_and_opportunity_and_rejects_cross_scope_reference`, `test_business_problem_and_hypothesis_replacements_reject_stale_versions` | `concluido` |
| REQ-MVP-006 Initiative com relacionamentos e escopo | AC-MVP-006 | `features/initiatives/*` (relacionamentos, escopo/fora de escopo, transições de status) | `src/features/initiatives/`, `src/app/workspace/initiatives/` | `tests/unit/features/initiatives/` (20); E2E `flow-04-initiative-empty-plan.spec.ts`, `flow-09-version-conflict.spec.ts`, `flow-10-detail-history.spec.ts` | `concluido` |
| REQ-MVP-007 Product Readiness explicável | AC-MVP-007 | `features/readiness/*` (score determinístico, confiança separada, dimensões), `features/ai_gateway/*`, `shared/jobs/*`, `workers/readiness_worker.py`, `config/settings.py` (pesos parametrizáveis) | `src/features/readiness/components/readiness-review.tsx`, `src/app/readiness/[initiativeId]/page.tsx` | `tests/unit/features/readiness/` (11), `ai_gateway/` (8), `shared/test_jobs.py` (7), `workers/test_readiness_worker.py`; integração `test_readiness_redis.py` (2); E2E `readiness/flow-06-readiness-result.spec.ts` | `concluido` |
| REQ-MVP-008 Aprovação humana de propostas | AC-MVP-008 | `features/proposals/*`, `shared/auth/authorization.py::can_approve_ai_proposal` | `src/features/proposals/components/initiative-proposal-history.tsx`, modal de aprovação em `readiness-review.tsx` | `tests/unit/features/proposals/test_service.py` (10), `test_router.py` (2); `test_auth.py::test_approval_policy_contains_only_allowed_roles`; E2E `flow-07-propose-approve.spec.ts`, `flow-08-contributor-blocked.spec.ts` | `concluido` |
| REQ-MVP-009 Versionamento e auditoria | AC-MVP-009 | `shared/audit/*`, `features/readiness/{service,async_service}.py` (assessment imutável com snapshot de contexto), versionamento otimístico (`expected_version`) | `src/features/audit/`, seções de histórico em `initiative-detail.tsx` e `initiative-proposal-history.tsx` | `tests/unit/shared/test_audit.py` (7); `proposals/test_service.py` (imutabilidade e conflito de versão); integração `test_opportunity_transition_is_optimistic_and_atomic`, `test_business_problem_and_hypothesis_replacements_reject_stale_versions`; E2E `flow-09`, `flow-10` | `concluido` |
| REQ-MVP-010 Operação sem IA | AC-MVP-010 | `features/discovery/service.py` (modo manual), `features/business_plans/*` (edição manual), `features/ai_gateway/service.py` (falha tipada preserva conteúdo manual) | Canvas e Discovery manual em `src/features/business-plans/`, `src/features/discovery/` | `ai_gateway/test_service.py::test_provider_timeout_is_typed_and_manual_content_is_preserved`, `::test_untyped_provider_failure_is_wrapped_without_mutating_manual_content`; `readiness/test_async_service.py::test_provider_failure_marks_job_failed_without_creating_assessment`; integração `test_redis_submit_worker_marks_failed_without_real_ollama`; E2E `flow-03` (zero chamadas de provider), `flow-04`, `flow-05` | `concluido` |
| REQ-MVP-011 Gestão de OKRs | AC-MVP-011 | `features/okrs/*` (Objective qualitativo + KR quantitativo com alvo e prazo; 1 ciclo ativo por Product) | `src/features/okrs/`, `src/app/workspace/okrs/page.tsx`, modal em `workspace-context.tsx` | `tests/unit/features/okrs/` (19); E2E `flow-01` (Objective com dois KRs) | `concluido` |
| REQ-MVP-012 Business Plan 5W2H | AC-MVP-012 | `features/business_plans/*` (5W2H opcional, versionamento otimístico, auditável) | `src/features/business-plans/`, canvas da Initiative | `tests/unit/features/business_plans/` (5); E2E `flow-04` (vazio), `initiatives/flow-05-canvas-5w2h.spec.ts` (parcial) | `concluido` |

### 1.2 Regras de negócio

| Regra | Código | Testes | Status |
|---|---|---|---|
| RN-001 IA não muta sem aprovação humana | `shared/auth/authorization.py`, `features/proposals/service.py`, frontend `src/lib/authorization.ts` | `proposals/test_router.py::test_contributor_cannot_approve_proposal`, `::test_viewer_cannot_reject_proposal`; `test_auth.py::test_approval_policy_contains_only_allowed_roles`; E2E `flow-08` | `concluido` |
| RN-002 IA não inventa dados | `features/ai_gateway/service.py` (saída estruturada, sem acesso a banco, sem ações externas), `features/discovery/service.py` (perguntas sem inventar dados ausentes) | `ai_gateway/test_service.py::test_generate_returns_minimal_auditable_payload`; testes de Discovery; E2E `flow-03` | `concluido` |
| RN-003 Presença de result/confidence/missing_information/provider/model/prompt_version/context_version | `features/ai_gateway/service.py`, `features/proposals/service.py`, `features/readiness/{service,async_service}.py` | `readiness/test_service.py`; `proposals/test_service.py::test_business_document_contains_all_readiness_questions_and_answers`; `ai_gateway/test_service.py::test_generate_does_not_invent_confidence_when_provider_omits_it` | `concluido` |
| RN-004 Assessments imutáveis | `features/readiness/service.py` (novo registro por avaliação, snapshot de contexto), `async_service.py` | `readiness/test_service.py::test_calcula_score_ponderado_e_cria_assessment_imutavel`; E2E `flow-10` | `concluido` |
| RN-005 Score ≠ confiança | `features/readiness/domain/entities.py`, `service.py`, frontend `readiness-review.tsx` (exibição separada) | `readiness/test_service.py` (score ponderado e dimensões); E2E `flow-06` (score e confiança distintos) | `concluido` |
| RN-006 Objective qualitativo / KR quantitativo | `features/okrs/domain/entities.py` | `okrs/test_entities.py::test_key_result_rejects_missing_quantitative_fields`, `test_objective_accepts_multiple_key_results`; `okrs/test_schemas.py` | `concluido` |
| RN-007 Conversão não apaga histórico da Opportunity | `features/opportunities/service.py`, `features/initiatives/service.py` (conversão referencia a Opportunity, sem exclusão) | `initiatives/test_service.py` (criação referencia Opportunity preservada); `opportunities/test_domain.py` (transições independentes) | `concluido` |

### 1.3 Requisitos não funcionais

| NFR | Código | Testes/Evidência | Status |
|---|---|---|---|
| NFR-MVP-001 Isolamento por org/workspace | `shared/auth/auth_model.py` (`tenant_id`, `workspace_ids`), repositories tenant-scoped | integração `test_mongodb_filters_isolate_tenant_and_workspace`; unitários cross-workspace das features | `concluido` |
| NFR-MVP-002 Alterações auditáveis | `shared/audit/service.py`, auditoria de decisões em `proposals/service.py` | `shared/test_audit.py` (7); E2E `flow-10` (histórico de propostas/audit) | `concluido` |
| NFR-MVP-003 Latência P95 ≤ 500 ms sem IA | Operações síncronas sem job/provider no caminho manual | Validação de desempenho pendente — ver seção 3 | `pendente` |
| NFR-MVP-004 Timeout/estado/falha em operações de IA | `shared/jobs/*` (estados, idempotência, retry), `features/ai_gateway/service.py` (timeout tipado), `features/readiness/async_service.py` | `shared/test_jobs.py` (7); `ai_gateway/test_ollama.py::test_ollama_timeout_is_typed`; `readiness/test_async_service.py` (falha e retry); integração `test_readiness_redis.py` (sucesso e falha) | `concluido` |
| NFR-MVP-005 Segredos nunca no frontend | Credenciais de provider apenas em `config/settings.py` (backend); frontend consome somente `/api/v1` | Verificação: nenhuma referência a provider/`api_key` em `frontend/src/`; E2E `flow-03` (nenhuma chamada de provider a partir do frontend) | `concluido` |
| NFR-MVP-006 API stateless; Discovery persistido | Rotas stateless; mensagens de Discovery persistidas em Mongo | integração `test_discovery_service_transitions_opportunity_and_persists_messages` | `concluido` |
| NFR-MVP-007 CorrelationId/TraceId | `shared/observability/request_context.py` | `shared/test_jobs.py::test_submit_is_idempotent_and_preserves_correlation`; integração `test_readiness_redis.py` (correlation_id propagado ao job) | `concluido` |
| NFR-MVP-008 Troca de provider sem alterar domínio | `features/ai_gateway/protocols.py` (porta), implementações/fakes atrás do protocolo | `ai_gateway/` (8) usando `FakeAIProvider`; integração com fake local | `concluido` |
| NFR-MVP-009 Dados e eventos em UTC | Entidades e modelos usam `datetime.now(UTC)`/`timezone.utc` (domain, audit, jobs, readiness) | Testes de domínio constroem entidades com timestamps UTC (`products/test_domain.py`, `initiatives/test_domain.py`) | `concluido` |
| NFR-MVP-010 Testes de regras, erros, isolamento e fluxos críticos | — | `docs/domains/product-management/mvp/testing-evidence.md` (193 unitários, 10 integração, 12 E2E, casos negativos §12.4) | `concluido` |

## 2. Reconciliação da numeração legada

A matriz anterior (herdada da entrega incremental) usava semânticas distintas
para `REQ-MVP-003..014`. Mapeamento para os IDs canônicos da specification
consolidada (questão em aberto da specification §18, resolvida nesta etapa):

| ID legado (semântica) | ID canônico atual |
|---|---|
| REQ-MVP-001 (workspace multi-tenant) | REQ-MVP-001 |
| REQ-MVP-002 (gestão de Product) | REQ-MVP-002 |
| REQ-MVP-003 (OKR com múltiplos Objectives/KRs) | REQ-MVP-011 |
| REQ-MVP-004 (Opportunity Discovery) | REQ-MVP-003 + REQ-MVP-004 |
| REQ-MVP-005 (IA assistiva e auditável) | REQ-MVP-007 + REQ-MVP-008 (e REQ-MVP-010 no fallback) |
| REQ-MVP-006 (jobs assíncronos) | NFR-MVP-004 (mecanismo de jobs) |
| REQ-MVP-007 (Product Readiness) | REQ-MVP-007 |
| REQ-MVP-008 (aprovação humana restrita) | REQ-MVP-008 |
| REQ-MVP-009 (auditoria e rastreabilidade) | REQ-MVP-009 + NFR-MVP-002 |
| REQ-MVP-010 (retenção e operação local) | specification §16 (retenção de cinco anos; política, não requisito funcional do MVP) |
| REQ-MVP-011 (gestão de OKRs) | REQ-MVP-011 |
| REQ-MVP-012 (Business Plan 5W2H) | REQ-MVP-012 |
| REQ-MVP-013 (Initiative e Business Plan) | REQ-MVP-006 + REQ-MVP-012 |
| REQ-MVP-014 (worker Redis de Readiness) | NFR-MVP-004 |
| SEC-001 (identidade/OIDC interno) | Contrato de identidade congelado (specification §16 e §18.1 item 6); implementação em `shared/auth/identity_*`, `oidc.py`, `security.py` |

## 3. Checklist da Entrega

> Itens não aplicáveis ou adiados exigem justificativa registrada (seção 4).

- [x] Escopo implementado conforme specification aprovada — etapa
  `implementation` concluída (gate aprovado em 2026-12-21, commit `e6ef99b`;
  status dos increments em `implementation-plan.md` §19.5).
- [x] Critérios de aceite cobertos por testes — AC-MVP-001..012 mapeados na
  seção 1.1 e evidenciados em `testing-evidence.md` (193 unitários, 10
  integração, 12 E2E; casos negativos obrigatórios §12.4 completos).
- [x] Standards aplicáveis verificados — `tsc --noEmit`, ESLint e build do
  frontend limpos; suítes backend e integração passando; evidências em
  `testing-evidence.md` seções 1–4.
- [x] Segurança, observabilidade e operação consideradas — autorização e
  isolamento (REQ-MVP-001/RN-001), auditoria (NFR-MVP-002), correlation/trace
  (NFR-MVP-007), worker com lease e retry (NFR-MVP-004), segredos fora do
  frontend (NFR-MVP-005).
- [x] Documentação atualizada — specification §19 preenchida nesta etapa;
  plano §19/§20; `testing-evidence.md`; OpenAPI gerado pelo FastAPI
  (44 paths, 70 schemas) e revisado junto aos contratos implementados.
- [x] Revisão independente pré-PR realizada em contexto novo — executada na
  etapa `codeReview` (lifecycle, Etapa 7): relatório
  `reviews/mvp-independent-review.md` (sem BLOCKER; achados REQUIRED/RISK
  tratados ou agendados — ver adendo da seção 8 do relatório); não substitui a
  aprovação humana.

## 4. Justificativas de Não Aplicabilidade / Adiamento

| Item | Justificativa |
|---|---|
| Revisão independente pré-PR | **Resolvida na etapa `codeReview`**: o adiamento registrado nesta etapa foi cumprido — o SDD Review Agent foi delegado em sessão nova, sem histórico do implementador, e o relatório `reviews/mvp-independent-review.md` foi registrado como evidência (commits `49070db` e `abc1aed`, esta última com o adendo de remediação). O relatório não substitui a aprovação humana do PR. |
| NFR-MVP-003 (P95 ≤ 500 ms) | Validação de desempenho não executada no MVP: a specification marca a meta como "inicial, sujeita a validação", e o ambiente de testes do MVP não inclui infraestrutura de carga. Operação sem IA é síncrona (sem job/provider no caminho); medição real fica para o ciclo do piloto. |

## 5. Evidências

- `docs/domains/product-management/mvp/testing-evidence.md` (commit
  `369684c`): execução completa das suítes — 193 unitários, 10 integração
  (Mongo+Redis), 12 E2E Playwright; mapeamento §12.1–12.4.
- `python3 sdd/scripts/check_traceability.py docs/domains/product-management/mvp/specification.md backend frontend`
  — "ok: marcadores consistentes com a specification" (RN-001/002/003/007
  com marcador obrigatorio; RN-004/005/006 informativos).
- Marcadores `SDD:` em 33 arquivos de `backend/app/` cobrindo
  `REQ-MVP-001..012`, `RN-001..005` e `NFR-MVP-002/004/007/008`; frontend
  `src/lib/authorization.ts` marca RN-001/RN-007.
- Commits de referência: increments de implementação `1d9a185`, `95a59c8`,
  `e4047d2`; gate `implementation` `e6ef99b`; E2E `abf9e7f`; negativos
  backend `f9d1fac`; gate `testing` `a064780`.
- OpenAPI: `create_app().openapi()` — 44 paths, 70 schemas.