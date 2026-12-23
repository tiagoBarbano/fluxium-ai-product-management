# Traceability — Cadastro de provedores de IA por tenant

> **Domínio:** `product-management` • **Feature:** `cadastro-provedores-ia`
>
> **Specification:** `docs/domains/product-management/cadastro-provedores-ia/specification.md`
> (aprovada em 2026-12-23 por `tiagoBarbano`; commits `d365831`/`5762695`;
> REQ-AI-001..014, AC-AI-001..015, RN-AI-001..007, NFR-AI-001/002, D1–D15,
> QO-001..005)
>
> **Implementation Plan:** `docs/domains/product-management/cadastro-provedores-ia/implementation-plan.md`
> (aprovado em 2026-12-23, commit `46d7303`; `planValidation` APTO na §9 —
> 42 âncoras conferidas, 0 achado bloqueante; alternativas A-1..A-10,
> riscos R-1..R-18, ordem de implementação §7 passos 1–11)
>
> **Analysis:** `docs/domains/product-management/cadastro-provedores-ia/analysis.md`
> (aprovada em 2026-12-23, commit `d4cf80c`)
>
> **Security assessment:** `docs/domains/product-management/cadastro-provedores-ia/security-assessment.md`
> (SEC-001..SEC-010; baseline `258d9a1`; veredito APTO com restrições
> incorporadas)
>
> **Runbook operacional:** `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`
> (seed §3 vinculado ao runbook F2 do pilar-1; rotação §4; janela de corte
> A-9 §5; walkthrough §7)
>
> **Run SDD:** `docs/plan/sdd-runs/cadastro-provedores-ia.json` (etapa
> `traceability` `in_progress`; `implementation` e `testing` `completed`)
>
> **Status:** rascunho (aguarda revisão humana; este documento não registra
> gate nem altera o run)
>
> **Fonte original:** `discovery-brief.md` (PDRF — Discovery Brief v0.3,
> decisão do PO `APPROVED_FOR_DELIVERY` em 2026-12-22, D1–D15 na §9.1).

---

## 1. Método de verificação

- Verificação **direta** de código e testes reais (não apenas declarativa):
  marcadores `SDD:` em `backend/app/features/ai_providers/`,
  `backend/app/features/ai_gateway/`, `backend/app/features/readiness/`,
  `backend/app/workers/readiness_worker.py`, `backend/scripts/`,
  `frontend/src/features/admin/`, `frontend/src/app/admin/`,
  `frontend/src/features/audit/` e specs E2E em `frontend/tests/e2e/`.
- **Suíte unit reexecutada nesta etapa (2026-12-23):**
  `uv run pytest tests/unit -q` → **446 passed** (zero falhas).
- **Integração opt-in (Mongo):** reexecutada sem `FLUXIUM_RUN_MONGO_INTEGRATION`
  → os 5 testes de `tests/integration/test_ai_providers_mongo.py` são
  **corretamente pulados** pelo gate opt-in (comportamento esperado). A
  execução opt-in verde está registrada na evidência da etapa `testing` do
  run: *"integração opt-in 19 passed/2 skipped (FLUXIUM_RUN_MONGO_INTEGRATION=1,
  directConnection=true)"* (2026-12-23).
- **E2E (Playwright):** não reexecutado nesta etapa (requer stack completa
  backend+frontend+Mongo em execução). A evidência registrada na etapa
  `testing` do run é: *"frontend Playwright 24 passed (18 specs, baseline 17
  preservado); tsc/lint/build limpos"* (2026-12-23). Os specs desta entrega
  existem e contêm marcadores `SDD:` (ver §3).
- **Reexecução pelo orquestrador pós-matriz (2026-12-23, antes do gate de
  `codeReview`):** integração opt-in reexecutada com
  `FLUXIUM_RUN_MONGO_INTEGRATION=1` + `directConnection=true` → **19
  passed/2 skipped**; Playwright reexecutado → **24 passed**. Ressalva 1 da
  §9 sanada com evidência fresca.
- **Correções do code review (etapa pré-gate `codeReview`, 2026-12-23):**
  achados **H-1** (verificação do IP resolvido incorporada ao caminho de
  conexão dos três adapters — §5 SEC-001(b)), **M-1** (modo tenant-scoped do
  endpoint de auditoria — AC-AI-014 integral, §2), **M-2** (fallback por linha
  para ciphertext corrompido na listagem — §3 REQ-AI-008) e **L-1**
  (`DuplicateKeyError` do Mongo → 409 tipado na criação/rename concorrente —
  §3 REQ-AI-002/003). Reexecuções nesta etapa: suíte unit **467 passed**
  (baseline 449 + 18 novos); integração opt-in **485 passed/2 skipped**
  (`FLUXIUM_RUN_MONGO_INTEGRATION=1`, `directConnection=true`); Playwright
  **24 passed**; `tsc`/lint/build limpos. Suítes imutáveis preservadas sem
  alteração (`test_ollama.py`, `test_service.py` do gateway,
  `test_readiness_worker.py`, `test_async_service.py`, `test_readiness_redis.py`).
- **Ressalva conhecida do kit (precedente pilar-1 §19):**
  `sdd/schemas/validate_run.py` e o validador de specification reconhecem
  apenas IDs `REQ-\d{3}`; os IDs desta entrega são `REQ-AI-\d{3}`/`AC-AI-\d{3}`
  e geram avisos de validação **aceitos como precedente** (mesma situação do
  run `pilar-1-fechar-piloto`). A verificação de IDs desta matriz é manual,
  feita por marcadores `SDD:` e conferência nominal dos testes.

Convenção de status: `verde (unit)` = reexecutado nesta etapa;
`verde (opt-in)` = evidência da etapa `testing` do run (Mongo indisponível
neste ambiente); `verde (E2E)` = evidência da etapa `testing` do run.

## 2. Critérios de aceite → testes reais (AC-AI-001..015)

| AC | Critério (resumo, specification §14) | Testes reais verificados | Tipo | Status |
|----|--------------------------------------|--------------------------|------|--------|
| AC-AI-001 | Listagem do próprio tenant, sem chave em texto claro; outros tenants não listados/acessíveis | `backend/tests/unit/features/ai_providers/test_service.py#test_list_returns_only_tenant_providers_with_masked_key`, `#test_list_respects_limit`; `test_router.py#test_list_limit_is_capped_at_200`; `backend/tests/integration/test_ai_providers_mongo.py#test_cross_tenant_isolation_against_mongodb` | unit + integração | verde (unit); verde (opt-in) |
| AC-AI-002 | Não-ADMIN rejeitado nas operações de gestão (API e UI) sem revelar dados | `test_router.py#test_non_admin_is_rejected_on_all_operations`, `#test_admin_can_use_all_operations`; `frontend/tests/e2e/admin/provider-management.spec.ts` → `"papel não ADMIN não acessa a aba de provedores de IA (AC-AI-002)"` | unit + E2E | verde (unit); verde (E2E) |
| AC-AI-003 | Criação com kind/base_url/modelo livre/api_key; kind inválido, nome duplicado e api_key ausente rejeitados; chave criptografada | `test_service.py#test_create_valid_provider_is_listed_encrypted_and_audited`, `#test_create_with_invalid_kind_is_rejected`, `#test_create_with_duplicate_name_is_rejected`, `#test_create_accepts_arbitrary_model_without_allowlist`, `#test_create_without_api_key_is_rejected_for_every_kind`; `test_validation.py#test_valid_kinds_are_accepted`, `#test_invalid_kind_is_rejected`; `test_router.py#test_service_errors_map_to_typed_statuses` | unit | verde (unit) |
| AC-AI-004 | Alteração concluída, auditada e válida para operações subsequentes | `test_service.py#test_update_is_audited_and_applies_to_subsequent_operations`; `test_router.py#test_cross_tenant_update_returns_opaque_404` | unit | verde (unit) |
| AC-AI-005 | Desativação torna indisponível sem exclusão física; histórico/auditoria preservados; seleção em uso segue RN-AI-004 | `test_service.py#test_deactivate_keeps_document_and_selection_but_blocks_resolution`, `#test_selecting_inactive_provider_is_rejected`; `test_router.py` (rota sem DELETE — só as 6 operações) | unit | verde (unit) |
| AC-AI-006 | Seleção de provedor ativo em uso, única por tenant, auditada; sem fallback automático | `test_service.py#test_concurrent_selections_keep_single_in_use_document`, `#test_provider_failure_does_not_fallback_to_another_provider`; `test_ai_providers_mongo.py#test_concurrent_selections_keep_single_document` | unit + integração | verde (unit); verde (opt-in) |
| AC-AI-007 | Cada kind resolve para o adapter do cadastro; contrato `AIProvider` mantido; provider/model propagados | `test_registry.py#test_build_provider_maps_each_kind_to_its_adapter`, `#test_build_provider_uses_registration_exclusively`, `#test_build_provider_unknown_kind_is_typed_error`, `#test_resolver_rebuilds_provider_from_current_registration`; `test_gateway_resolver.py#test_generate_resolves_provider_per_operation_by_tenant`, `#test_usage_is_propagated_but_excluded_from_serialization`, `#test_legacy_provider_path_still_works`; `test_anthropic.py#test_anthropic_posts_expected_payload_and_headers`; `test_openai_compatible.py#test_openai_compatible_posts_expected_payload_and_headers` | unit | verde (unit) |
| AC-AI-008 | api_key obrigatória para todos os kinds; placeholder Ollama aceito; criptografia em repouso com chave-mestra via env; rotação em runbook | `test_crypto.py#test_missing_master_secret_fails_closed`; `test_service.py#test_service_without_master_key_fails_closed`, `#test_create_cloud_provider_with_http_is_rejected`; `test_validation.py#test_missing_api_key_is_rejected_for_every_kind`, `#test_ollama_accepts_local_placeholder`, `#test_cloud_kinds_require_https`; `test_rotate_ai_keys_secret.py` (7 testes); runbook §4 (rotação executável) | unit + operacional | verde (unit); runbook presente |
| AC-AI-009 | Nenhuma resposta/log/erro contém chave em texto claro; exibição mascarada | `test_crypto.py#test_mask_uses_prefix_before_first_separator_capped_at_eight`, `#test_mask_never_returns_the_full_key`; `test_service.py#test_test_connection_failure_does_not_echo_key`; `test_anthropic.py#test_anthropic_error_does_not_echo_credentials`, `test_openai_compatible.py#test_openai_compatible_error_does_not_echo_credentials`; E2E `provider-management.spec.ts` (verificação explícita de ausência de chave nas respostas) | unit + E2E | verde (unit); verde (E2E) |
| AC-AI-010 | Teste de conexão informa sucesso/falha com motivo, sem alterar estado e sem vazar credencial | `test_service.py#test_test_connection_reports_reason_without_changing_state`; `test_anthropic.py#test_anthropic_test_connection`; `test_openai_compatible.py#test_openai_compatible_test_connection`; `test_ollama_extension.py#test_ollama_test_connection_reports_credential_free_reasons`; E2E (sucesso + indisponibilidade) | unit + E2E | verde (unit); verde (E2E) |
| AC-AI-011 | Uso registrado por provedor/modelo com tokens; custo só com preço na tabela; associável à operação | `backend/tests/unit/features/ai_providers/test_usage_recording.py#test_recorder_inserts_document_with_table_cost`, `#test_recorder_inserts_document_without_price_marks_cost_unavailable`, `#test_estimate_cost_without_price_returns_none`; `backend/tests/unit/features/ai_gateway/test_usage_recording.py#test_gateway_records_usage_with_request_correlation_id`, `#test_gateway_falls_back_to_request_context_correlation_id`, `#test_gateway_usage_failure_does_not_break_generation`; `test_ollama_extension.py#test_ollama_parses_token_usage`, `#test_ollama_usage_is_none_when_provider_omits_counts`; `test_ai_providers_mongo.py#test_usage_records_persisted_with_and_without_price` | unit + integração | verde (unit); verde (opt-in) |
| AC-AI-012 | Worker e router de readiness resolvem exclusivamente pelo cadastro; nenhuma env var como caminho de configuração | `backend/tests/unit/test_readiness_worker_migration.py#test_pending_job_is_processed_with_registry_resolution`, `#test_running_job_is_orphaned_and_not_requeued_automatically`, `#test_tenant_without_provider_fails_job_with_typed_visible_error`, `#test_deactivated_selected_provider_fails_job_typed`, `#test_build_service_uses_registry_resolver_not_static_ollama`, `#test_router_job_service_is_not_cached_and_uses_resolver`, `#test_consumers_have_no_ollama_env_or_provider_references` (grep de não regressão sobre worker/router/async_service/service) | unit | verde (unit) |
| AC-AI-013 | Bootstrap semeia Ollama local default; worker nunca fica sem configuração; atrelado ao runbook F2 | `backend/tests/unit/test_seed_default_provider.py#test_seed_creates_and_selects_default_provider` (criação+seleção+auditoria), `#test_seed_is_idempotent_when_a_selection_exists`, `#test_seed_does_not_overwrite_or_reactivate_inactive_default` (RN-AI-007), `#test_resolve_api_key_falls_back_to_placeholder`, `#test_resolve_api_key_reads_env_variables`, `#test_seed_script_does_not_touch_price_table` (H7/RN-AI-006); runbook §3 (vínculo F2, invocação, passo a passo) e §7 (walkthrough documentado) | unit + operacional | verde (unit); runbook presente |
| AC-AI-014 | Eventos de criação/alteração/seleção/desativação consultáveis no padrão F1 — **integral**: endpoint de auditoria com modo tenant-scoped quando `workspace_id` não é informado (eventos do tenant dos claims, incluindo `workspace_id=""`); autorização do modo workspace inalterada (M-1) | `test_service.py#test_management_operations_emit_audit_events`; `test_ai_providers_mongo.py#test_audit_events_persisted_without_credentials`; modo tenant-scoped (M-1): `backend/tests/unit/shared/test_audit.py#test_mongo_repository_tenant_mode_filters_tenant_only`, `#test_audit_service_tenant_mode_passes_none_workspace_and_same_pagination`, `#test_audit_events_tenant_mode_returns_tenant_events_including_empty_workspace`, `#test_audit_events_workspace_mode_authorization_unchanged`, `#test_audit_events_tenant_mode_never_leaks_other_tenants`; UI: `frontend/src/features/audit/components/audit-table.tsx` (filtro `ai_provider` consulta em modo tenant-scoped) + `frontend/tests/e2e/audit/audit-resource-filter.spec.ts` (eventos `workspace_id=""` + request sem `workspace_id`; SDD: REQ-AI-013, AC-AI-014) | unit + integração + E2E | verde (unit); verde (opt-in); verde (E2E) |
| AC-AI-015 | Aba "Provedores de IA" no `/admin` com gating ADMIN; listar/criar/escolher/testar/desativar; chave nunca chega ao frontend; tenant-scoped | E2E `provider-management.spec.ts#ADMIN gerencia provedores de IA: listar, criar, testar, escolher e desativar (REQ-AI-014, AC-AI-015)`; `frontend/src/app/admin/page.tsx` (gating + aba); `frontend/src/features/admin/components/provider-management.tsx` (aviso de escopo tenant — QO-002) | E2E | verde (E2E) |

Cobertura: **15/15 ACs** com pelo menos um teste real nominal. Nenhuma célula
da semente §19.1 da specification permanece `pendente`.

## 3. Requisitos funcionais → desenho → implementação → testes → evidência

| Req | Desenho (plano) | Implementação (arquivos principais) | Testes (nominais) | Evidência operacional |
|-----|----------------|--------------------------------------|-------------------|------------------------|
| REQ-AI-001 (listar, tenant-scoped) | §1.1 | `ai_providers/repository.py#find_by_tenant` (limite explícito, SEC-006); `router.py` GET `/api/v1/ai-providers`; `service.py` (masking) | `test_service.py#test_list_*`; `test_router.py#test_list_limit_is_capped_at_200`; mongo `#test_cross_tenant_isolation_against_mongodb` | runbook §6 (operação UI/API) |
| REQ-AI-002 (criar) | §1.1 | `validation.py` (kind, base_url/scheme, api_key, blocklist SSRF); `service.py#create`; `router.py` POST; `schemas/requests.py`; `service.py` (L-1: `DuplicateKeyError` do índice único `tenant_id+name` na criação concorrente → `AIProviderDuplicateNameError`/409 tipado) | `test_validation.py` (17 testes); `test_service.py#test_create_*`, `#test_create_duplicate_key_race_maps_to_typed_conflict` (L-1); `test_router.py#test_service_errors_map_to_typed_statuses` | runbook §6 |
| REQ-AI-003 (alterar) | §1.1 | `service.py#update` (parcial, RN-AI-003 reativação); `repository.py#update` tenant-scoped; `router.py` PATCH `/{id}`; `service.py` (L-1: rename concorrente → `DuplicateKeyError` mapeada para 409 tipado) | `test_service.py#test_update_*`, `#test_create_with_invalid_kind_is_rejected`, `#test_rename_duplicate_key_race_maps_to_typed_conflict` (L-1); `test_router.py#test_cross_tenant_update_returns_opaque_404` | runbook §6 |
| REQ-AI-004 (desativar) | §1.1 | `service.py#deactivate` (sem DELETE físico); `router.py` POST deactivate; RN-AI-007 (RN-AI-004 na seleção em uso) | `test_service.py#test_deactivate_keeps_document_and_selection_but_blocks_resolution`; seed `#test_seed_does_not_overwrite_or_reactivate_inactive_default` | runbook §6 |
| REQ-AI-005 (seleção em uso única) | §1.2 | `repository.py` upsert atômico em `ai_provider_selections` (A-4); `service.py#select`; `router.py` POST select; `errors.py` (sem seleção → tipado) | `test_service.py#test_concurrent_selections_keep_single_in_use_document`, `#test_selecting_inactive_provider_is_rejected`; mongo `#test_concurrent_selections_keep_single_document`; `test_registry.py#test_resolver_without_selection_fails_typed` | runbook §6 |
| REQ-AI-006 (adapters por kind) | §1.3 | `ai_providers/registry.py` (factory + `ProviderResolver` A-1); `ai_gateway/providers/{anthropic,openai_compatible,ollama,common}.py` (httpx puro, A-2); `ai_gateway/service.py` (resolver aditivo); `protocols.py` | `test_registry.py` (7); `test_anthropic.py` (6); `test_openai_compatible.py` (6); `test_ollama.py` (3, baseline preservado); `test_ollama_extension.py` (7); `test_gateway_resolver.py` (6) | — |
| REQ-AI-007 (criptografia da api_key) | §1.4 | `ai_providers/crypto.py` (Fernet, derivação SHA-256, fail-closed sem `FLUXIUM_AI_KEYS_SECRET` — D12); `settings.py#ai_keys_secret` (sem default); `scripts/rotate_ai_keys_secret.py` | `test_crypto.py` (6); `test_rotate_ai_keys_secret.py` (7); `test_service.py#test_service_without_master_key_fails_closed` | runbook §4 (rotação + verificação pós-rotação) |
| REQ-AI-008 (masking, sem eco) | §1.4 | `crypto.py#mask` (`prefixo***`, cap 8); `service.py` (masking na listagem/respostas; M-2: `#_masked_api_key` — ciphertext corrompido NÃO derruba a listagem com 500 all-or-nothing: fallback por linha com marcador explícito `unavailable` + log warning sem segredo); adapters com mensagens genéricas (SEC-004) | `test_crypto.py#test_mask_*`; `test_service.py#test_test_connection_failure_does_not_echo_key`, `#test_list_survives_corrupted_ciphertext_with_line_marker`, `#test_update_response_survives_corrupted_ciphertext_with_marker` (M-2); UI: `provider-management.tsx` exibe mensagem localizadas (`aiProviders.apiKeyUnavailable`) para o marcador; E2E `provider-management.spec.ts` | — |
| REQ-AI-009 (teste de conexão) | §1.5 | adapters `test_connection` (motivos credential-free); `service.py#test_connection` (não altera estado, timeout curto); `router.py` POST test-connection | `test_service.py#test_test_connection_*`; `test_anthropic.py`/`test_openai_compatible.py`/`test_ollama_extension.py` (casos ok/auth_failed/unavailable); E2E | runbook §6 |
| REQ-AI-010 (observabilidade de uso) | §1.6 | `domain/entities.py` (`ProviderUsage`, `AIUsageRecord` com `correlation_id`); `repository.py` (tabela `ai_model_prices` + gravador best-effort A-7); `ai_gateway/service.py#135` (`correlation_id=request.correlation_id or get_correlation_id()`); schemas requests/responses aditivos; `create_feature_indexes.py` | `test_usage_recording.py` (ai_providers 5 + ai_gateway 4); `test_ollama_extension.py#test_ollama_parses_token_usage`; adapters (parsing de tokens); mongo `#test_usage_records_persisted_with_and_without_price`; migration `#test_usage_recorded_with_job_correlation_id` | runbook §2.2 (env), §5 (corte) |
| REQ-AI-011 (migração total worker/router) | §1.7 | `workers/readiness_worker.py` (resolver injetado, D10/A-9); `readiness/router.py` (`lru_cache` removido, A-8/R-4); `readiness/async_service.py` (payload do job carrega tenant); gravação de uso best-effort nos dois caminhos | `test_readiness_worker_migration.py` (8; cenários QO-003 (1)–(3) + corte + grep de não regressão); `test_gateway_resolver.py` | runbook §5 (janela de corte com drain) |
| REQ-AI-012 (seed default) | §1.8 | `scripts/seed_default_provider.py` (idempotente; api_key só via env `FLUXIUM_AI_KEYS_*` — SEC-009; placeholder Ollama; não reativa provedor inativo; não cria linhas de preço); `create_feature_indexes.py` (índices das 4 coleções) | `test_seed_default_provider.py` (8); mongo `#test_feature_indexes_created_for_ai_collections_only` | runbook §3 (vínculo F2) + §7 (walkthrough) |
| REQ-AI-013 (auditoria) | §1.9 | `service.py` eventos `ai_provider.created/updated/selected/deactivated/tested` via `AuditService` (metadados sem segredo — SEC-005); M-1: `shared/audit/router.py#list_audit_events` aceita consulta **tenant-scoped** quando `workspace_id` não é informado (eventos do tenant dos claims, incluindo `workspace_id=""`; autorização do modo workspace inalterada); filtro `ai_provider` em `audit-table.tsx` (consulta em modo tenant-scoped) + i18n | `test_service.py#test_management_operations_emit_audit_events`; `test_audit.py` (modo tenant-scoped — ver AC-AI-014 §2); mongo `#test_audit_events_persisted_without_credentials`; E2E `audit-resource-filter.spec.ts` | runbook §6 |
| REQ-AI-014 (UI /admin) | §1.9 | `frontend/src/app/admin/page.tsx` (aba + gating); `lib/authorization.ts` (D5); `features/admin/components/provider-management.tsx` + `services/provider-service.ts`; i18n `aiProviders.*` (pt/en); aviso de escopo tenant (QO-002) | E2E `provider-management.spec.ts` (2 testes); `tsc`/lint/build limpos (evidência etapa `testing`) | — |

Endpoints (plano §1.10): 6 rotas em `/api/v1/ai-providers` (GET; POST criar;
PATCH `/{id}`; POST deactivate; POST select; POST test-connection), todas
`require_roles(ADMIN)` — verificadas em `router.py` e em
`test_router.py#test_admin_can_use_all_operations`.

## 4. Regras de negócio e NFRs

| ID | Regra | Implementação | Testes | Status |
|----|-------|---------------|--------|--------|
| RN-AI-001 | Sem fallback/retry automático entre provedores (D7) | `ai_gateway/errors.py:15` (falha tipada sem transição); `registry.py:63`; `service.py` (falha do provedor em uso termina a operação) | `test_service.py#test_provider_failure_does_not_fallback_to_another_provider`; `test_gateway_resolver.py#test_generate_without_tenant_id_fails_typed` | verde (unit) |
| RN-AI-002 | Placeholder `local-not-required` aceito como api_key do Ollama (D6/A-10) | `validation.py` (placeholder reconhecido); `providers/ollama.py:11` (Bearer só com chave real); seed usa placeholder sem env explícita | `test_validation.py#test_ollama_accepts_local_placeholder`; `test_ollama_extension.py#test_ollama_does_not_send_placeholder_as_credential`, `#test_ollama_sends_bearer_header_only_with_real_key`; seed `#test_resolve_api_key_falls_back_to_placeholder` | verde (unit) |
| RN-AI-003 | Reativação via alteração de situação (sem novo registro) | `service.py:120` (update permite reativar) | `test_service.py#test_update_is_audited_and_applies_to_subsequent_operations` (campo situação) | verde (unit) |
| RN-AI-004 | Tenant sem seleção de provedor → falha tipada, sem revelar dados | `errors.py:15`; `registry.py:63`; router 404 opaco cross-tenant | `test_registry.py#test_resolver_without_selection_fails_typed`, `#test_resolver_with_inactive_provider_fails_typed`; `test_router.py#test_cross_tenant_update_returns_opaque_404`; migration cenário (3) | verde (unit) |
| RN-AI-005 | Mesmo prompt estruturado para todos os adapters | `providers/common.py:9` (prompt compartilhado ollama/anthropic/openai_compatible) | `test_anthropic.py`/`test_openai_compatible.py`/`test_ollama.py` (payload esperado comum) | verde (unit) |
| RN-AI-006 | Tokens sempre medidos; custo estimado SOMENTE com preço na tabela (H7/QO-001) | `repository.py:165` (`estimate_cost` retorna None sem preço); `entities.py:32`; comportamento RN-002 da `mvp` (não inventar dados) | `test_usage_recording.py#test_estimate_cost_without_price_returns_none`, `#test_recorder_inserts_document_without_price_marks_cost_unavailable`; `test_ollama_extension.py#test_ollama_usage_is_none_when_provider_omits_counts` | verde (unit) |
| RN-AI-007 | Desativação não exclui fisicamente (histórico/auditoria preservados) | `service.py#deactivate` (update `active=false`); seed não reativa nem duplica | `test_service.py#test_deactivate_keeps_document_and_selection_but_blocks_resolution`; seed `#test_seed_does_not_overwrite_or_reactivate_inactive_default`; mongo (documento preservado) | verde (unit); verde (opt-in) |
| NFR-AI-001 | Segredo em repouso criptografado; chave-mestra via env `FLUXIUM_AI_KEYS_SECRET`, fora do banco e do compose versionado (D12) | `crypto.py` (fail-closed); `settings.py#ai_keys_secret` (sem default); compose `docker/docker-compose.infra.yml:43,81` (`${FLUXIUM_AI_KEYS_SECRET:-}` — interpolação, sem valor versionado) | `test_crypto.py#test_missing_master_secret_fails_closed`; `test_rotate_ai_keys_secret.py` (envs only); verificação de compose (grep: sem segredo hardcoded) | verde (unit) + evidência de config |
| NFR-AI-002 | Chave nunca em texto claro em respostas/logs/UI/frontend | masking (`crypto.py#mask`); adapters sem eco (SEC-004); UI exibe só valor mascarado (`provider-management.tsx:234`) | `test_crypto.py#test_mask_never_returns_the_full_key`; testes de eco dos adapters; E2E `provider-management.spec.ts` (respostas sem campo de chave) | verde (unit); verde (E2E) |

## 5. Achados de segurança (security-assessment.md, SEC-001..010)

| ID | Restrição do assessment | Implementação verificada | Teste/evidência |
|----|-------------------------|--------------------------|-----------------|
| SEC-001 | SSRF: canonicalização de IP, blocklist expandida, verificação do IP resolvido na conexão — **incorporada ao caminho de conexão dos três adapters (H-1)** | `validation.py` (blocklist metadata/link-local; IPs alternativos; resolução DNS); `providers/common.py#ensure_connection_endpoint_safe` — os adapters aguardam `assert_resolved_endpoint_safe` antes dos POSTs de `generate`/`test_connection` no caminho de produção (client próprio; motivo genérico ao chamador, diagnóstico só em log — SEC-004); `service.py` (revalidação defensiva no test-connection) | `test_validation.py#test_metadata_and_link_local_addresses_are_blocked`, `#test_alternative_ip_encodings_do_not_bypass_blocklist`, `#test_resolved_metadata_ip_is_blocked_at_connection_time`, `#test_unresolvable_host_is_typed_error_at_connection_time`, `#test_private_networks_remain_allowed`; H-1: `test_connection_endpoint_guard.py#test_connection_blocked_when_dns_resolves_to_metadata_ip` (3 adapters), `#test_test_connection_blocked_when_dns_resolves_to_metadata_ip`, `#test_dns_failure_fails_closed`, `#test_ollama_connects_to_legitimate_private_ip`, `#test_ollama_test_connection_passes_for_legitimate_private_ip`, `#test_injected_client_bypasses_production_guard`; suíte imutável `test_ollama.py` preservada sem alteração |
| SEC-002 | `https` obrigatório para kinds de nuvem; `http` só para `ollama` | `validation.py` (regra de scheme por kind) | `test_validation.py#test_cloud_kinds_require_https`, `#test_https_is_accepted_for_every_kind`, `#test_ollama_accepts_internal_http`; `test_service.py#test_create_cloud_provider_with_http_is_rejected` |
| SEC-003 | Rotação da chave-mestra com procedimento obrigatório (blast radius A-3) | `scripts/rotate_ai_keys_secret.py` (OLD→NEW atômico, sem escrita parcial, sem eco); runbook §4 (quando/procedimento/verificação/revogação/gatilho HKDF) | `test_rotate_ai_keys_secret.py` (7); runbook §4.3 |
| SEC-004 | Exceções httpx não vazam headers/payload com a chave | `providers/anthropic.py:58`, `openai_compatible.py:55`, `ollama.py:70` (mensagens genéricas); baseline `errors.py` preservado | `test_anthropic.py#test_anthropic_error_does_not_echo_credentials`; `test_openai_compatible.py#test_openai_compatible_error_does_not_echo_credentials`; `test_service.py#test_test_connection_failure_does_not_echo_key` |
| SEC-005 | Evento de auditoria para test-connection; metadados sem segredo; actor = subject | `service.py:254` (metadados kind/model apenas); evento `tested` emitido | `test_service.py#test_management_operations_emit_audit_events`; mongo `#test_audit_events_persisted_without_credentials` |
| SEC-006 | Listagem com limite/paginação explícito | `service.py:43` + `repository.py:71` (limite cap 200) | `test_router.py#test_list_limit_is_capped_at_200`; `test_service.py#test_list_respects_limit` |
| SEC-007 | Concorrência na seleção (R-16): upsert atômico + teste dedicado | `repository.py:109` (upsert único por tenant, A-4) | `test_service.py#test_concurrent_selections_keep_single_in_use_document`; mongo `#test_concurrent_selections_keep_single_document` |
| SEC-008 | Isolamento cross-tenant com 404 opaco | `repository.py:80` (lookup sempre tenant-scoped); `service.py:215` | `test_router.py#test_cross_tenant_update_returns_opaque_404`; `test_service.py#test_cross_tenant_operations_return_opaque_not_found`; mongo `#test_cross_tenant_isolation_against_mongodb` |
| SEC-009 | Segredos só via env nos scripts; compose só interpola; runbook da janela de corte | `seed_default_provider.py:50`, `rotate_ai_keys_secret.py:35` (apenas envs; parser sem argv de segredo); compose `${FLUXIUM_AI_KEYS_SECRET:-}`; runbook §5 | `test_seed_default_provider.py#...env apenas`; `test_rotate_ai_keys_secret.py#...parser sem argumentos de segredo`; verificação de compose |
| SEC-010 | Observabilidade de uso sem nova superfície de leitura e sem credencial nos registros | `ai_usage_records` sem endpoint de leitura (rotas = 6 de gestão apenas); `entities.py:45` (documento por operação, sem credencial); RN-AI-006 explícito | Verificação de rotas (`router.py`); `test_usage_recording.py`; mongo `#test_usage_records_persisted_with_and_without_price` |

Todos os 10 achados possuem implementação + teste/evidência nominal. O
assessment também registrou uma observação de infra fora do escopo
(redis com senha fraca versionada; mongo sem auth na URI — amplifica impacto
do SEC-001), mantida como hardening futuro (security-assessment §baseline).

## 6. Decisões do PO (D1–D15) — evidência breve

| D | Decisão (brief §9.1 / specification §16) | Evidência |
|---|-------------------------------------------|-----------|
| D1 | Cadastro por tenant (não global) | `tenant_id` em todas as operações (`repository.py`, `service.py`); isolamento mongo `#test_cross_tenant_isolation_against_mongodb` |
| D2 | Adapters Ollama + Anthropic + OpenAI-compatible na 1ª entrega | `providers/{ollama,anthropic,openai_compatible}.py` + `registry.py`; testes nominais (§3 REQ-AI-006) |
| D3 | Novo run SDD `cadastro-provedores-ia` (processo) | Run JSON (etapas de `specification` a `traceability`); brief §9.1 |
| D4 | "Copilot" = padrão OpenAI (`openai_compatible`); sem integração GitHub Copilot | `providers/openai_compatible.py` (chat completions padrão); sem código/serviço Copilot no repositório |
| D5 | Somente ADMIN do tenant | `router.py:26` (`require_roles(ADMIN)` nas 6 rotas); `authorization.ts:24`; E2E não-ADMIN |
| D6 | api_key obrigatória para todos os kinds, incluindo Ollama | `test_validation.py#test_missing_api_key_is_rejected_for_every_kind`; RN-AI-002 (placeholder) |
| D7 | Sem fallback/retry; seleção única | `test_service.py#test_provider_failure_does_not_fallback_to_another_provider`; RN-AI-001 |
| D8 | Modelo livre (sem allowlist) | `test_service.py#test_create_accepts_arbitrary_model_without_allowlist`; `validation.py` não valida modelo contra lista |
| D9 | Observabilidade de uso no escopo (tokens/custo) | `ai_usage_records` + gravador; AC-AI-011 (§2); custo condicional via RN-AI-006 (QO-001 resolvido — ver §8) |
| D10 | Migração total; env vars deixam de ser o caminho | `test_readiness_worker_migration.py` (cortes worker/router + grep de não regressão); `settings.ollama_*` com papel residual apenas em adapter parametrizado e seed (D14) |
| D11 | Granularidade por tenant, não workspace | Aba tenant-scoped com aviso de escopo (`provider-management.tsx:124`, `page.tsx:40`; QO-002 confirmado pelo PO) |
| D12 | Chave-mestra env `FLUXIUM_AI_KEYS_SECRET` no piloto; security antes do código; rotação em runbook | `crypto.py` fail-closed; `security-assessment.md` (passo 1, commit `95273bc`, anterior ao código `9f77e09`); runbook §4 |
| D13 | Teste de conexão na 1ª entrega (Should) | Endpoint + UI + testes (AC-AI-009/010, §2) |
| D14 | Seed automático no bootstrap, atrelado ao runbook F2 | `seed_default_provider.py`; runbook §3.1 (vínculo sem duplicação de processo) |
| D15 | Solução A (cadastro tenant-scoped) aprovada; B/C/D descartadas | Brief §6/§9.3 (`APPROVED_FOR_DELIVERY`); specification §2; este run |

## 7. Verificação do passo 11 do plano (fechamento)

Passo 11 (plano §7): *"suíte completa verde; verificação de
observabilidade (CorrelationId associado ao uso — NFR-MVP-007/REQ-AI-010);
matriz de rastreabilidade preenchida"*.

- **Correlação de uso — verificada diretamente no código:**
  - `backend/app/features/ai_gateway/service.py:135`: o registro de uso recebe
    `correlation_id=request.correlation_id or get_correlation_id() or ""`
    (campo do comando com fallback para o contexto da requisição);
  - `backend/app/features/ai_gateway/schemas/requests.py:17`: campo
    `correlation_id` aditivo em `AIGenerationRequest` (SDD: REQ-AI-010,
    NFR-MVP-007);
  - `backend/app/features/ai_providers/domain/entities.py:45-55`:
    `AIUsageRecord.correlation_id` associa o registro à operação;
    `repository.py:196-207` persiste o campo;
  - Caminho assíncrono: o plano citava `ai_gateway/async_service.py`, que não
    existe — o consumidor assíncrono real é
    `backend/app/features/readiness/async_service.py:119` (SDD: REQ-AI-010,
    NFR-MVP-007 — associa o registro de uso ao job) e
    `backend/app/workers/readiness_worker.py:137` (registro best-effort).
    A equivalência é registrada aqui como divergência textual do plano, sem
    impacto na rastreabilidade;
  - Testes: `test_gateway_records_usage_with_request_correlation_id`,
    `test_gateway_falls_back_to_request_context_correlation_id`
    (`ai_gateway/test_usage_recording.py`);
    `test_readiness_worker_migration.py#test_pending_job_is_processed_with_registry_resolution`
    (linha 181: uso registrado com correlation_id do job).
- **Suítes:** unit 446 passed (reexecutado nesta etapa); integração opt-in e
  E2E verdes conforme evidência da etapa `testing` do run (ver §1 e §10).
- **Matriz:** este documento (seções §2–§9).

## 8. Questões em aberto (QO-001..005) — estado final

| QO | Estado final |
|----|--------------|
| QO-001 (política da tabela de preços / escopo tokens vs custo) | **Resolvida pelo PO na conversa de 2026-12-23**: piloto mede **tokens + custo condicional** (custo estimado somente quando houver preço na tabela — RN-AI-006 implementado e testado). Premissa H7 permanece acompanhada. Nota: a resolução está registrada na conversa e refletida no código/runbook; a tabela §18 da specification e §8 do plano ainda mostram `aberta` (pendência documental menor). |
| QO-002 (comportamento tenant-scoped da aba com aviso) | **Resolvida pelo PO na conversa de 2026-12-23**: tenant-scoped **com aviso de escopo na UI** — implementado (`provider-management.tsx:124` e `page.tsx:40`, marcadores QO-002) e coberto pelo E2E. Mesma nota documental de QO-001. |
| QO-003 (janela de manutenção para o corte A-9) | **Resolvida pelo PO na conversa de 2026-12-23**: estratégia de **drain sem data fixa** — documentada no runbook §5 ("Janela de corte D10 — drain sem data fixa; QO-003") com procedura, checkpoints e rollback (§5.2–§5.3); cenários de transição cobertos por `test_readiness_worker_migration.py`. Mesma nota documental. |
| QO-004 (egress HTTPS do Docker local para Anthropic/OpenAI) | **Continua em aberto** — pré-condição para **ativar** adapters cloud no piloto; não bloqueia código nem o Ollama default (responsabilidade: Operação/PO). Registro no runbook §2.2. |
| QO-005 (cenário/empresa concreta que valida H1) | **Continua em aberto** — acompanhamento do PO, sem implicação técnica. |

## 9. Lacunas e pendências explícitas

1. **Integração opt-in (Mongo) não reexecutada nesta etapa** — não há Mongo
   com `FLUXIUM_RUN_MONGO_INTEGRATION=1` neste ambiente; os 5 testes de
   `test_ai_providers_mongo.py` pulam corretamente pelo gate. Evidência de
   execução verde: etapa `testing` do run (2026-12-23, 19 passed/2 skipped).
   Risco baixo; reexecução recomendada antes do gate de `codeReview` se o
   ambiente permitir.
2. **E2E não reexecutado nesta etapa** — requer stack completa; evidência
   registrada na etapa `testing` do run (24 passed/18 specs, baseline 17
   preservado, tsc/lint/build limpos). Nenhum artefato de relatório Playwright
   é versionado (`frontend/test-results` vazio) — a evidência fica no run JSON.
3. **Notas documentais das QO-001/002/003** — as resoluções do PO (conversa
   2026-12-23) estão refletidas em código e runbook, mas as tabelas
   specification §18 e plano §8 ainda listam as questões como `aberta`.
   Sugestão: registrar a confirmação no histórico da specification na próxima
   manutenção (não bloqueia esta etapa).
4. **Ressalva do validador de IDs** — `REQ-AI-\d{3}`/`AC-AI-\d{3}` geram
   avisos em `validate_run.py`/validador de specification (reconhece apenas
   `REQ-\d{3}`); aceitos como precedente do run `pilar-1-fechar-piloto`.
5. **Observação de infra herdada (fora do escopo)** — senha fraca do redis
   versionada e mongo sem autenticação na URI (security-assessment, baseline)
   ampliam o impacto do SEC-001; registrada como hardening futuro.
6. **Divergência textual do plano** — o passo 11 citava
   `ai_gateway/async_service.py`; o consumidor assíncrono real é
   `readiness/async_service.py` (ver §7). Sem impacto funcional.

Nenhuma lacuna bloqueante: todos os ACs, REQs, RNs, NFRs, SECs e decisões
possuem implementação e verificação nominal.

## 10. Veredito

**Rastreabilidade COMPLETA**, com as ressalvas não bloqueantes listadas na §9
(execução opt-in/E2E registradas na evidência do run em vez de reexecutadas
nesta etapa; notas documentais das QO-001/002/003; ressalva do validador de
IDs como precedente).

- 15/15 ACs → testes reais nominais (§2);
- 14/14 REQs → desenho (§1.x) → implementação → testes → evidência (§3);
- 7/7 RNs + 2/2 NFRs (§4);
- 10/10 SECs (§5);
- 15/15 decisões D1–D15 (§6);
- QO-001/002/003 resolvidas e refletidas em código/runbook; QO-004/005 em
  acompanhamento (§8);
- passo 11 verificado, incluindo a correlação CorrelationId → `ai_usage_records`
  (§7).

## 11. Evidências

- Reexecução unit (2026-12-23, nesta etapa): `uv run pytest tests/unit -q`
  → **446 passed**; integração sem opt-in → 1 passed/20 skipped (gate mongo
  funcionando; os 5 testes de AI são pulados por design).
- Run `cadastro-provedores-ia`, etapa `testing` (completed, 2026-12-23):
  unit 446 passed; integração opt-in 19 passed/2 skipped
  (`FLUXIUM_RUN_MONGO_INTEGRATION=1`, `directConnection=true`); Playwright 24
  passed (18 specs); tsc/lint/build limpos; walkthrough do runbook §7.
- Commits da entrega: `95273bc` (security), `9f77e09` (passos 2–4), `042d3b2`
  (passos 5–7), `f78c4fb` (passos 9–10), `bf71fd5` (passo 8 ops/runbook),
  `841f8ae`/`a40f986` (gates run).
- Testes por arquivo (contagem verificada): ai_providers unit 60
  (crypto 6, registry 7, router 6, service 19, usage 5, validation 17);
  ai_gateway 37 (anthropic 6, gateway_resolver 6, ollama_extension 7,
  ollama 3, openai_compatible 6, service 5, usage 4); migration 8; seed 8;
  rotate 7; mongo integração 5; E2E `provider-management.spec.ts` (2) +
  `audit-resource-filter.spec.ts`.

## 12. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-23 | Criação da matriz de rastreabilidade (Etapa 6) com verificação direta de código/testes; suíte unit reexecutada (446 passed); evidências de integração opt-in e E2E oriundas da etapa `testing` do run; nenhuma alteração em código, run JSON ou gates | Agente SDD (traceability) |