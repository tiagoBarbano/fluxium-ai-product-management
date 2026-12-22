# Evidências de testes — run `mvp` (etapa `testing`)

- **Data da execução:** 2026-12-21
- **Ambiente:** Linux, Python 3.13 (`.venv`), Node/npm (frontend), Docker
  (MongoDB replica set `rs0` em `localhost:27017` + Redis via
  `docker/docker-compose.infra.yml`)
- **Commits de referência:** `abf9e7f` (E2E), `f9d1fac` (negativos backend),
  `515d669` (correções de teste anteriores), `ee13712` (início da etapa)
- **Estratégia:** `implementation-plan.md` §12 (12.1 unitários, 12.2 contrato
  e integração, 12.3 E2E Playwright, 12.4 casos negativos obrigatórios)

## 1. Resumo das execuções

| Suíte | Comando | Resultado |
|---|---|---|
| Unitários backend | `python -m pytest tests/unit tests/test_health.py -q` | **193 passed** |
| Integração backend | `FLUXIUM_RUN_MONGO_INTEGRATION=1 FLUXIUM_RUN_REDIS_INTEGRATION=1 python -m pytest tests/integration -q` | **10 passed** |
| E2E frontend | `npm run test:e2e` (Playwright, chromium, dev server porta 3100) | **12 passed** |
| Typecheck frontend | `npx tsc --noEmit` | sem erros |
| Lint frontend | `npm run lint` | sem erros |
| Build frontend | `npm run build` | OK (16 rotas) |

Distribuição dos unitários: 152 em `tests/unit/features/` (products 24,
opportunities 21, initiatives 20, okrs 19, business_problems 13, proposals 12,
readiness 11, discovery 10, ai_gateway 8, business_plans 5, evidence/hypotheses/workspaces 3 cada),
14 em `tests/unit/shared/`, 25 em auth/identity/settings/workers na raiz de
`tests/unit` e 2 em `tests/test_health.py`.

## 2. Cobertura §12.1 — unitários de domínio e Services

| Item do plano | Testes representativos |
|---|---|
| Transições de Opportunity e Initiative | `opportunities/test_domain.py::test_allows_valid_transitions`, `::test_rejects_invalid_transitions`, `initiatives/test_service.py::test_transicao_valida_avanca_status_e_versao`, `::test_transicao_invalida_na_entidade`, `::test_transicao_rejeita_salto_invalido` |
| Isolamento de Workspace | `products/test_service.py::test_product_rejects_workspace_outside_principal_scope`, `okrs/test_service.py::test_create_rejects_product_from_another_workspace`, `evidence/test_service.py::test_rejeita_problem_de_outro_workspace`, `hypotheses/test_service.py::test_rejeita_evidence_de_outro_workspace`, `initiatives/test_service.py::test_rejeita_objective_de_outro_workspace` |
| Autorização ADMIN/PRODUCT_MANAGER/CONTRIBUTOR/VIEWER | `test_auth.py::test_approval_policy_contains_only_allowed_roles`, `products/test_router.py::test_viewer_cannot_create_product`, `test_identity_router.py::test_non_admin_cannot_create_user`, `proposals/test_router.py` (novo) |
| Objective com vários KRs | `okrs/test_entities.py::test_objective_accepts_multiple_key_results`, `okrs/test_schemas.py::test_create_objective_request_accepts_multiple_key_results` |
| Validação de KR quantitativo, alvo e prazo | `okrs/test_entities.py::test_key_result_rejects_missing_quantitative_fields`, `okrs/test_schemas.py::test_create_key_result_request_requires_metric_target_and_due_date` |
| 5W2H ausente, parcial e completo | `business_plans/test_business_plan_domain.py::test_deve_modelar_5w2h_opcional_e_incrementar_versao`, `::test_deve_rejeitar_rationale_em_branco_e_versao_obsoleta`; fluxo parcial coberto no E2E fluxo 5 |
| `How Much` com recursos e valores | modelado no domínio de Business Plan (campos `how_much`/recursos) — `test_deve_modelar_5w2h_opcional_e_incrementar_versao` |
| Geração de diff de proposta | `proposals/test_service.py::test_create_request_rejects_unstructured_initiative_fields`, `::test_business_document_contains_all_readiness_questions_and_answers`, `::test_approval_applies_structured_changes_with_expected_version` |
| Aprovação apenas por papel autorizado | `proposals/test_router.py::test_contributor_cannot_approve_proposal` (novo), `test_auth.py::test_approval_policy_contains_only_allowed_roles` |
| Rejeição sem mutação | `proposals/test_service.py::test_rejection_is_recorded_without_changing_initiative` |
| Score e dimensões de Readiness | `readiness/test_service.py::test_calcula_score_ponderado_e_cria_assessment_imutavel`, `::test_pesos_customizados_recalculam_score` |
| Assessment stale após nova versão | `proposals/test_service.py::test_approval_returns_conflict_when_initiative_version_is_obsolete` |
| Idempotência e conflitos de versão | `readiness/test_async_service.py::test_submit_is_idempotent_and_worker_creates_assessment_after_ai_success`, `::test_failed_job_can_retry_and_succeed_without_losing_idempotent_job`, `initiatives/test_service.py::test_transicao_rejeita_versao_obsoleta`, `products/test_service.py::test_product_update_rejects_stale_version` |

## 3. Cobertura §12.2 — contrato e integração (10 testes)

Infra real via docker compose (Mongo replica set + Redis); testes de
integração condicionados às flags `FLUXIUM_RUN_MONGO_INTEGRATION` e
`FLUXIUM_RUN_REDIS_INTEGRATION`.

| Item do plano | Teste |
|---|---|
| Índices e padrões de acesso tenant/workspace | `test_product_discovery_mongo.py::test_mongodb_indexes_cover_tenant_workspace_access_patterns` |
| Filtros tenant-scoped | `test_mongodb_filters_isolate_tenant_and_workspace` |
| Versionamento otimístico (transição atômica) | `test_opportunity_transition_is_optimistic_and_atomic` |
| Stale versions (substituições) | `test_business_problem_and_hypothesis_replacements_reject_stale_versions` |
| Persistência de mensagens sem array ilimitado | `test_discovery_service_transitions_opportunity_and_persists_messages` |
| Referências entre escopos (cross-scope) | `test_evidence_links_problem_and_opportunity_and_rejects_cross_scope_reference` |
| Identity: persistência e rotação de tokens | `test_identity_mongo.py::test_identity_cycle_persists_and_rotates_against_mongodb` |
| OIDC RS256: JWKS e validação de token (HTTP) | `test_oidc_rs256.py::test_rs256_oidc_http_flow_exposes_jwks_and_validates_token` |
| AI Gateway com fake local (sucesso e falha) | `test_readiness_redis.py::test_redis_submit_worker_succeeds_with_fake_provider`, `::test_redis_submit_worker_marks_failed_without_real_ollama` |
| Schemas/status HTTP e RFC 7807 | cobertos nos testes de router unitários (`TestClient` + status codes 201/403/404/409) e no handler de erro da aplicação |

## 4. Cobertura §12.3 — E2E Playwright (10 fluxos críticos)

Specs em `frontend/tests/e2e/` com helper compartilhado
`helpers/mock-api.ts` (sessão semeada via `sessionStorage`, estado em memória,
overrides dinâmicos e captura de requisições). **12/12 passaram** (10 fluxos +
`login.spec.ts` + `overview.spec.ts` pré-existentes).

| Fluxo | Spec | Status |
|---|---|---|
| 1. Criar Product e Objective com dois KRs | `workspace/flow-01-product-objective.spec.ts` | ✅ |
| 2. Criar Opportunity e iniciar Discovery | `workspace/flow-02-opportunity-discovery.spec.ts` | ✅ |
| 3. Continuar Discovery manualmente sem IA | `workspace/flow-03-discovery-manual.spec.ts` | ✅ |
| 4. Criar Initiative com Business Plan vazio | `workspace/flow-04-initiative-empty-plan.spec.ts` | ✅ |
| 5. Preencher parcialmente 5W2H e salvar | `initiatives/flow-05-canvas-5w2h.spec.ts` | ✅ |
| 6. Executar Readiness e visualizar score/lacunas | `readiness/flow-06-readiness-result.spec.ts` | ✅ |
| 7. Aplicar proposta como `PRODUCT_MANAGER` | `readiness/flow-07-propose-approve.spec.ts` | ✅ |
| 8. Bloquear aplicação de proposta como `CONTRIBUTOR` | `readiness/flow-08-contributor-blocked.spec.ts` | ✅ |
| 9. Detectar conflito de versão | `initiatives/flow-09-version-conflict.spec.ts` | ✅ |
| 10. Consultar histórico na Initiative Detail | `initiatives/flow-10-detail-history.spec.ts` | ✅ |

Regras de negócio verificadas nos E2E: RN-001/RN-007 (nenhuma mutação por IA
sem decisão humana; fluxo 3 afirma ausência de chamadas de
provider/gateway/LLM; fluxo 8 bloqueia CONTRIBUTOR com 403 e a iniciativa não
muta), score ≠ confiança (fluxo 6), assessments imutáveis consultáveis no
histórico (fluxo 10), versionamento otimístico (fluxo 9).

## 5. Cobertura §12.4 — casos negativos obrigatórios

| Caso | Cobertura |
|---|---|
| Acesso a workspace diferente | Services de products/okrs/evidence/hypotheses/initiatives/business_plans (`*_outro_workspace`, `outside_principal_scope`) + integração `test_evidence_links_problem_and_opportunity_and_rejects_cross_scope_reference` |
| Product inexistente | **novo:** `products/test_service.py::test_product_get_rejects_nonexistent_product` (`f9d1fac`) |
| KR sem alvo ou prazo | `okrs/test_entities.py::test_key_result_rejects_missing_quantitative_fields`, `okrs/test_schemas.py::test_create_key_result_request_requires_metric_target_and_due_date` |
| Aprovação por perfil não autorizado | **novo:** `proposals/test_router.py::test_contributor_cannot_approve_proposal` e `::test_viewer_cannot_reject_proposal` (`f9d1fac`) + `test_auth.py::test_approval_policy_contains_only_allowed_roles` + E2E fluxo 8 |
| Proposta obsoleta | `proposals/test_service.py::test_approval_returns_conflict_when_initiative_version_is_obsolete` |
| Assessment de versão antiga | mesmo controle de `expected_initiative_version` (linha acima) + E2E fluxo 9 (conflito de transição com 409) |
| Timeout do provider | `ai_gateway/test_ollama.py::test_ollama_timeout_is_typed`, `ai_gateway/test_service.py::test_provider_timeout_is_typed_and_manual_content_is_preserved`, `readiness/test_async_service.py::test_provider_failure_marks_job_failed_without_creating_assessment`, integração `test_redis_submit_worker_marks_failed_without_real_ollama` |
| Falha de persistência | `proposals/test_service.py::test_approval_does_not_mutate_initiative_when_replace_fails` |
| Sessão expirada | **novo:** `test_auth.py::test_verifier_rejects_expired_token` (`f9d1fac`) — token com `exp` no passado → 401 |
| Formulário vazio e lista vazia | `business_plans/test_business_plan_domain.py::test_deve_rejeitar_rationale_em_branco_e_versao_obsoleta`, `okrs/test_entities.py::test_objective_rejects_empty_key_results`, `okrs/test_schemas.py::test_create_objective_request_requires_at_least_one_key_result`, `products/test_schemas.py::test_deve_rejeitar_request_de_criacao_invalido`, `shared/test_audit.py::test_audit_service_returns_empty_page_without_cursor` |

## 6. Observações não bloqueantes

- **Hydration warning (dev):** ao navegar para `/initiatives/[id]/canvas` em
  modo dev, o Next.js registra um aviso de hydration mismatch em
  `InitiativeCanvas`. Não afeta os testes (todos passam) nem o build de
  produção; registrado para correção futura.
- **Limitação do validador do kit:** `validate_specification.py` rejeita os
  IDs estáveis `REQ-MVP-###` herdados do PRD v0.1; a nota da specification
  "não renumerar" prevalece (decisão já registrada na etapa de specification).
- **Mock E2E fiel ao backend:** o mock de propostas reproduz o 403
  `{"detail": "Insufficient role"}` do `require_roles`; o frontend exibe a
  mensagem customizada de 403 da área de proposta
  ("A aprovação exige o papel ADMIN ou PRODUCT_MANAGER.").

## 7. Reprodução

```bash
# Infra (Mongo replica set rs0 + Redis)
docker compose -f docker/docker-compose.infra.yml up -d

# Backend unitário
cd backend && python -m pytest tests/unit tests/test_health.py -q

# Backend integração
cd backend && FLUXIUM_RUN_MONGO_INTEGRATION=1 FLUXIUM_RUN_REDIS_INTEGRATION=1 \
  python -m pytest tests/integration -q

# Frontend E2E (sobe dev server na porta 3100)
cd frontend && npm run test:e2e
```