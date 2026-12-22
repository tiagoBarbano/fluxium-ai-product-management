# Traceability — Pilar 1 — Fechar o piloto

> **Domínio:** `product-management` • **Feature:** `pilar-1-fechar-piloto`
>
> **Specification:** `docs/domains/product-management/pilar-1-fechar-piloto/specification.md`
> (aprovada em 2026-12-22 por `tiagoBarbano`; clarificação RN-P1-001 na seção 20 do histórico)
>
> **Implementation Plan:** `docs/domains/product-management/pilar-1-fechar-piloto/implementation-plan.md`
> (aprovado em 2026-12-22; validação independente na §9 — veredito APTO)
>
> **Analysis:** `docs/domains/product-management/pilar-1-fechar-piloto/analysis.md`
>
> **Security assessment:** `docs/domains/product-management/pilar-1-fechar-piloto/security-assessment.md`
> (SEC-001..SEC-010)
>
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json` (etapa
> `traceability` `in_progress`)
>
> **Status:** rascunho
>
> **Fontes originais:**
>
> - `discovery-brief.md` (PDRF — Discovery Brief v0.2, 2026-12-22,
>   `APPROVED_FOR_DELIVERY`);
> - `sources/demanda-pdrf-pilar-1.md` (demanda recebida em 2026-12-22 —
>   confirmada presente em `sources/`);
> - baseline `mvp`: `docs/domains/product-management/mvp/specification.md`
>   (NFR-MVP-001..010, RN-001..007), `mvp/implementation-plan.md` (§15.2/§18.5)
>   e `mvp/reviews/mvp-independent-review.md` (achados #5..#7).
>
> `traceability.completed` no run exige matriz atualizada e checklist
> preenchido, ou justificativas para itens não aplicáveis. Este documento não
> registra gate nem aprovação.
>
> **Observação do kit** (precedente `mvp/traceability.md` §1): o validador
> `sdd/scripts/check_traceability.py` reconhece apenas IDs `REQ-\d{3}`; os IDs
> desta entrega são `REQ-P1-\d{3}`/`AC-P1-\d{3}`, portanto a cobertura de
> marcadores `SDD:` foi verificada manualmente por grep em `backend/` e
> `frontend/` (código, testes, scripts e k6), com resultado consolidado nas
> seções abaixo.

---

## 1. Matriz Requisito → Critério → Implementação → Testes

> Coluna Código derivada dos marcadores `SDD:` verificados por grep nos
> commits `6e872db..HEAD` (7 commits de entrega: `b81c564`, `e720e0b`,
> `61e165e`, `b7311fc`, `afba43f`, `432eadf`, `fc715e8`).

### 1.1 Requisitos funcionais

| Requisito | Critério | Código (backend) | Código (frontend) | Testes | Evidência de execução | Status |
|---|---|---|---|---|---|---|
| REQ-P1-001 Listagem de membros | AC-P1-001, AC-P1-002 | `shared/auth/identity_router.py:62` (GET restrito a ADMIN); `identity_service.py:96`; `identity_repository.py:42,77,169` (listagem tenant-scoped com limite — SEC-004); `identity_port.py:24`; `identity_schemas.py:25` | `features/admin/components/member-management.tsx`, `features/admin/services/member-service.ts`, `app/admin/page.tsx`, `lib/authorization.ts`, `lib/i18n.ts`, `types/api.ts`, `app/globals.css` | `backend/tests/unit/shared/test_identity_members.py` (`test_list_members_returns_only_members_of_authorized_workspace`, `test_list_members_includes_deactivated_members_with_status`, `test_list_members_denies_workspace_outside_principal`, `test_list_members_applies_limit`, `test_admin_lists_members_via_api`, `test_list_members_rejects_foreign_workspace_without_data_leak`, `test_list_members_limit_bounds`, `test_list_members_requires_workspace_id`, `test_non_admin_roles_cannot_list_members`); `tests/integration/test_identity_members_mongo.py::test_member_lifecycle_persists_and_updates_against_mongodb`, `::test_member_list_index_created_against_mongodb`; E2E `admin/member-management.spec.ts` | Unit/integracao/E2E verdes (run `testing`, 2026-12-22; revalidação unitária local: 242 passed) | `concluido` |
| REQ-P1-002 Criação de usuário com papel | AC-P1-002, AC-P1-003 | `POST /identity/users` existente reutilizado (`identity_router.py:52-64`, sem alteração de contrato); auditoria aditiva `identity_service.py:56,86` (SEC-007 — sem material de credencial) | UI Admin `member-management.tsx`, `member-service.ts`; gating `lib/authorization.ts:19` | `test_identity_members.py` (`test_created_user_appears_in_listing_with_role_and_workspace`, `test_create_user_emits_audit_event_per_workspace_without_credentials`, `test_create_user_with_unknown_role_is_rejected`, `test_non_admin_roles_cannot_list_members/update_member`); E2E `member-management.spec.ts` | idem | `concluido` |
| REQ-P1-003 Alteração de papel (auditada, vale nas operações subsequentes) | AC-P1-002, AC-P1-004 | `PATCH /identity/users/{id}` (`identity_router.py:77`); `identity_service.py:112,136`; `identity_repository.py:51,55,183,187` (atualização parcial tenant-scoped); propagação por reconsulta no refresh `identity_service.py:325` (plano §2.4, SEC-008) | `member-management.tsx`, `member-service.ts` | `test_identity_members.py` (`test_update_member_roles_persists_and_is_audited`, `test_update_member_roles_apply_on_next_refresh`, `test_update_member_denied_without_shared_workspace`, `test_update_member_allowed_with_overlapping_workspace` — SEC-005, `test_update_member_rejects_reactivation_and_empty_body`, `test_update_member_maps_not_found_and_access_denied`, `test_update_member_returns_member_via_api`, `test_non_admin_roles_cannot_update_member`); integração `test_identity_members_mongo.py`; E2E `member-management.spec.ts` | idem | `concluido` |
| REQ-P1-004 Desativação (sem exclusão física; acesso perdido; histórico preservado) | AC-P1-002, AC-P1-005 | `PATCH` com `active` aceitando apenas `false` (`identity_schemas.py:36` — R-14); `identity_service.py:112`; `identity_repository.py:187`; reativação rejeitada (422) | `member-management.tsx` | `test_identity_members.py` (`test_update_member_reactivation_is_rejected`, `test_deactivated_member_loses_access_without_physical_deletion`, `test_update_member_rejects_reactivation_and_empty_body`); integração `test_identity_members_mongo.py::test_deactivated_member_blocked_at_login_and_refresh` (SEC-008); E2E `member-management.spec.ts` | idem | `concluido` |
| REQ-P1-005 Extensão aditiva da superfície de identidade (claims inalterados) | AC-P1-001, AC-P1-006 | `identity_service.py:325` (estrutura de claims idêntica; fonte = documento atual no refresh); nenhum endpoint novo além dos aprovados (plano §1.10) | — (superfície de identidade não alterada no frontend) | `test_identity_members.py::test_refresh_emits_claims_from_current_document` (AC-P1-006); suíte de identidade existente `tests/unit/test_identity_service.py` (não regressão de emissão/refresh); E2E `login.spec.ts` (baseline) | idem | `concluido` |
| REQ-P1-006 Runbook de bootstrap do primeiro acesso | AC-P1-007 | `backend/scripts/seed_first_admin.py` (SDD: REQ-P1-006, AC-P1-007; SEC-003 — senha só via env/prompt; auditoria NFR-MVP-002); `features/workspaces/repository.py:13,31` (checagem/criação tenant-scoped no seed) | — | Sem teste automatizado — evidência **documental**: `runbook-bootstrap.md` §9 (walkthrough executado em 2026-12-22 em ambiente limpo: seed, idempotência, senha fraca rejeitada, login, onboard via F1, recuperação de lockout, limpeza — 9 passos OK) | Walkthrough registrado (runbook §9); não há teste automatizado — ver lacuna L-1 | `concluido` (evidência documental) |
| REQ-P1-007 Notificação in-app de propostas `PENDING` | AC-P1-008 | Reuso do endpoint existente `GET /proposals?status=PENDING` (nenhuma infraestrutura nova — plano §1.4) | `features/proposals/services/pending-proposals-store.ts` (polling 60 s + focus + revalidação pós-decisão), `features/proposals/components/pending-proposals.tsx` (contagem no cabeçalho, gating `canApprove`), `components/app-shell.tsx:9,37,76` (badge no item "05", gating papéis decisores — RN-001 derivada), `lib/i18n.ts:228,598`, `app/globals.css:40` | E2E `proposals/pending-badge.spec.ts` (4 testes: atualização após aprovar/rejeitar — ADMIN; visível a PRODUCT_MANAGER; ausente para CONTRIBUTOR — RN-001; isolamento por workspace — NFR-MVP-001) | E2E verdes (run `testing`: 21 passed na suíte completa) | `concluido` |
| REQ-P1-008 Business Plan em visão expandida na Detail | AC-P1-009 | Backend existente (REQ-MVP-012 — conteúdo versionado e auditável, sem alteração) | `features/initiatives/components/initiative-detail.tsx:1,302` (visão expandida + 5W2H; Canvas mantido), `lib/i18n.ts:506,601` | E2E `initiatives/detail-business-plan.spec.ts` (BP expandido com rationale + 5W2H + versão; Canvas permanece editável) | E2E verde | `concluido` |
| REQ-P1-009 Medição de NFR-MVP-003 (plano + execução produtiva) | AC-P1-010 | `backend/load/k6/nfr-mvp-003.js` (SDD: REQ-P1-009, AC-P1-010; 5 cenários; thresholds P95 ≤ 500 ms; execução sempre produtiva — Q7); índices: `backend/scripts/create_feature_indexes.py` + `create_identity_indexes.py` (pré-requisito, achado #5) | — | Sem teste automatizado — evidência **documental**: `measurement-plan-nfr-mvp-003.md` (plano elaborado; smoke local do script na §7 — **não** valida a NFR); relatório produtivo pendente | **Execução bloqueada por QO-002** (responsável/ambiente produtivo a definir); ver lacuna L-2 | `parcial` (plano pronto; execução bloqueada) |
| REQ-P1-010 Transição automática Opportunity → `CONVERTED` (somente de `QUALIFIED`) | AC-P1-011 | `features/initiatives/service.py:73,114,256` (auto-CONVERTED apenas de `QUALIFIED`; evento `opportunity.converted` auditado — NFR-MVP-002); `features/initiatives/router.py:57` (conflito otimista → 409) | — (nenhuma mudança de UI exigida) | `backend/tests/unit/features/initiatives/test_auto_convert.py` (8 testes: `test_opportunity_qualified_auto_converts_to_converted`, `test_auto_conversion_records_opportunity_converted_audit_event`, `test_auto_conversion_without_audit_service_still_converts`, `test_opportunity_in_other_status_keeps_current_state`, `test_optimistic_conflict_aborts_initiative_creation`, `test_create_initiative_router_maps_conflict_to_409`, `test_create_initiative_router_returns_created_initiative`, `test_manual_status_update_remains_available`); `test_service.py:45` (não regressão) | Unit verdes | `concluido` |
| REQ-P1-011 Filtro `proposal` na tela de auditoria | AC-P1-012 | Backend já aceita `resource` livre (verificado — plano §1.8; índice composto existente cobre) | `features/audit/components/audit-table.tsx:8`; `lib/i18n.ts:214,596` | E2E `audit/audit-resource-filter.spec.ts` (filtro inclui `proposal` e exibe apenas eventos de propostas) | E2E verde | `concluido` |
| REQ-P1-012 Progresso dos Key Results (**condicional — ativado**) | AC-P1-013 | — (deriva client-side; sem histórico — D2 fora) | `features/okrs/components/okr-management.tsx:66,256` (barra current/target; cap 100%), `lib/i18n.ts:199,603`, `app/globals.css:43` | E2E `okrs/kr-progress.spec.ts` (current/target; nulo → 0%; alvo zero → não disponível; cap 100%) | E2E verde; ativação por confirmação do PO (QO-004 RESOLVIDA — ver §4) | `concluido` |

### 1.2 Regras de negócio

| Regra | Código | Testes | Status |
|---|---|---|---|
| **RN-P1-001** (clarificada 2026-12-22): auto-`CONVERTED` **somente** quando a Opportunity está `QUALIFIED`; demais estados mantidos; histórico preservado (RN-007); atualização manual preservada | `features/initiatives/service.py:73` (SDD: REQ-P1-010, RN-P1-001, AC-P1-011); máquina de estados do domínio inalterada | `test_auto_convert.py::test_opportunity_in_other_status_keeps_current_state` (NEW/DISCOVERY etc. mantêm estado), `::test_opportunity_qualified_auto_converts_to_converted` (histórico via `replace` otimista — RN-007), `::test_manual_status_update_remains_available` | `concluido` |
| RN-001..007 (`mvp`) | Permanecem válidas; nenhuma reescrita nesta entrega (specification §8). RN-007 aplicada explicitamente em REQ-P1-010 acima | Baseline `mvp` + `test_auto_convert.py` | `concluido` (herdado) |

### 1.3 Requisitos não funcionais (herdados — nenhum NFR novo)

| NFR | Cobertura nesta entrega | Testes/Evidência | Status |
|---|---|---|---|
| NFR-MVP-001 Isolamento por workspace | Todas as operações do F1 (tenant-scoped + `workspace_ids` do principal; 403 sem revelar dados) e a contagem `PENDING` do F3 | `test_identity_members.py` (isolamento cross-workspace: `test_list_members_denies_workspace_outside_principal`, `test_update_member_denied_without_shared_workspace`, `test_list_members_rejects_foreign_workspace_without_data_leak`); E2E `pending-badge.spec.ts` (isolamento por workspace); integração `test_identity_members_mongo.py` | `concluido` |
| NFR-MVP-002 Alterações auditáveis | Criação (`identity.user.created`), alteração de papel (`roles_updated`) e desativação (`deactivated`) auditadas; transição automática auditada (`opportunity.converted`); SEC-007 (sem material de credencial; ator = subject) | `test_identity_members.py::test_create_user_emits_audit_event_per_workspace_without_credentials`, `::test_update_member_roles_persists_and_is_audited`; `test_auto_convert.py::test_auto_conversion_records_opportunity_converted_audit_event`; walkthrough runbook §9 passo 7 (eventos conferidos no banco) | `concluido` |
| NFR-MVP-003 Latência P95 ≤ 500 ms sem IA | Plano de medição pronto (`measurement-plan-nfr-mvp-003.md`, script k6 `backend/load/k6/nfr-mvp-003.js`); meta permanece como alvo de validação (Q7) | Smoke local do script documentado (§7) — **não** é evidência da NFR; **execução produtiva bloqueada por QO-002** | `pendente` (bloqueado por QO-002 — ver lacuna L-2) |
| NFR-MVP-005 Segredos fora do frontend | Criação de usuários sem qualquer material de credencial no frontend/contrato (SEC-007); seed com senha apenas via env/prompt, nunca argv (SEC-003) | `test_identity_members.py::test_create_user_emits_audit_event_per_workspace_without_credentials`; `seed_first_admin.py` (SEC-003); E2E `flow-03` baseline (nenhuma chamada de provider do frontend). Observação: não há marcador `SDD:` explícito com o ID `NFR-MVP-005` em código/teste — cobertura demonstrada pelos marcadores SEC-003/SEC-007 (ver lacuna L-4) | `concluido` |
| NFR-MVP-007 CorrelationId/TraceId | Aplicável às novas operações via `shared/observability/request_context.py` existente (inalterado) | Baseline `mvp` (`shared/test_jobs.py`, integração Mongo) | `concluido` (herdado) |
| NFR-MVP-010 Testes cobrindo regras, erros, isolamento e fluxos críticos | F1 entregue com testes de autorização/isolamento no padrão do backend (`require_roles`, tenant-scoped) | `test_identity_members.py` (30+ casos, incluindo autorização por papel, erros 403/404/422 e isolamento); integração Mongo opt-in; E2E novos (5 specs) | `concluido` |

### 1.4 Critérios de aceite → testes (visão por AC)

| Critério | Teste(s) | Tipo de evidência | Status |
|---|---|---|---|
| AC-P1-001 | `test_identity_members.py` (listagem/isolamento/limite) + integração Mongo + E2E `member-management.spec.ts` | automatizado | `concluido` |
| AC-P1-002 | `test_identity_members.py` (`test_non_admin_roles_cannot_*`, 403 sem vazamento) + E2E `member-management.spec.ts` ("papel não ADMIN não acessa a gestão de membros") | automatizado | `concluido` |
| AC-P1-003 | `test_identity_members.py` (criação aparece na listagem; papel inexistente/duplicidade rejeitados — 422/409) | automatizado | `concluido` |
| AC-P1-004 | `test_identity_members.py` (auditoria + `test_update_member_roles_apply_on_next_refresh`) | automatizado | `concluido` |
| AC-P1-005 | `test_identity_members.py` + integração `test_deactivated_member_blocked_at_login_and_refresh` (sem DELETE/exclusão física) | automatizado | `concluido` |
| AC-P1-006 | `test_identity_members.py::test_refresh_emits_claims_from_current_document` + não regressão (`test_identity_service.py`, E2E login baseline) | automatizado | `concluido` |
| AC-P1-007 | **Sem teste automatizado** — walkthrough executado e registrado (`runbook-bootstrap.md` §9, 9 passos OK em 2026-12-22) | documental (conforme plano §9.7) | `concluido` (documental) — ver lacuna L-1 |
| AC-P1-008 | E2E `pending-badge.spec.ts` (4 testes, incluindo isolamento por workspace e revalidação pós-decisão) | automatizado | `concluido` |
| AC-P1-009 | E2E `detail-business-plan.spec.ts` | automatizado | `concluido` |
| AC-P1-010 | **Sem teste automatizado** — plano de medição documentado (`measurement-plan-nfr-mvp-003.md`); relatório P95 ao PO **pendente** (execução produtiva bloqueada por QO-002) | documental (conforme plano §9.7) | `parcial` — ver lacuna L-2 |
| AC-P1-011 | `test_auto_convert.py` (8 casos: QUALIFIED → CONVERTED, outros estados mantidos, conflito 409, auditoria, manual preservado) | automatizado | `concluido` |
| AC-P1-012 | E2E `audit-resource-filter.spec.ts` | automatizado | `concluido` |
| AC-P1-013 | E2E `kr-progress.spec.ts` (REQ-P1-012 ativado — QO-004 confirmado) | automatizado | `concluido` |

**Conclusão de cobertura:** os 13 ACs têm ao menos um teste ou evidência
correspondente. 11 dos 13 (AC-P1-001..006, 008, 009, 011..013) são cobertos
por testes automatizados executados e verdes; AC-P1-007 e AC-P1-010 são
cobertos por evidência **documental** conforme o mapeamento do plano
(§9.7) — registrados explicitamente como lacunas de teste automatizado em §5
(L-1 e L-2), sendo AC-P1-010 **incompleto** até a execução produtiva.

---

## 2. Questões em aberto (specification §18)

| Questão | Status atual | Impacto na rastreabilidade |
|---|---|---|
| **QO-001** — Piloto: datas, equipe e medição das metas (≥5 oportunidades, ≥3 Discovery) | `aberta` (PO `tiagoBarbano`) | Não bloqueia o desenvolvimento; bloqueia a **medição das metas do piloto** (não bloqueia F6 — QO-002). Registrado em §5 (L-5). |
| **QO-002** — Medição de NFR-MVP-003: responsável e ambiente produtivo | `aberta` (PO) | **Bloqueia a execução de F6** (REQ-P1-009/AC-P1-010): plano pronto, scripts validados (smoke local), relatório ao PO pendente. Registrado em §5 (L-2). |
| **QO-003** — Convites por e-mail e SSO no F1 | `aberta`, **fora do escopo atual** (specification §3.2) | Sem trabalho nem teste nesta entrega; portão de decisão futuro. Nenhum marcador `SDD:` correspondente esperado. |
| **QO-004** — Uso de OKRs no piloto (condição de REQ-P1-012) | **RESOLVIDA** — PO confirmou uso de OKRs em 2026-12-22 | REQ-P1-012 **ativado** (commit `432eadf`); AC-P1-013 coberto por E2E `kr-progress.spec.ts`. A condição "não confirmado → registrar não aplicação" não se aplica. |

---

## 3. Checklist da Entrega

> Itens não aplicáveis ou adiados exigem justificativa registrada (seção 4).

- [x] Escopo implementado conforme specification aprovada — etapa
  `implementation` concluída no run (commits `6e872db..432eadf`, passos 1–12
  do plano; F4 ativado por QO-004 confirmado; F6 plano pronto com execução
  bloqueada por QO-002 registrada como bloqueio, não como omissão).
- [x] Critérios de aceite cobertos por testes — 11/13 ACs com testes
  automatizados executados e verdes (§1.4); AC-P1-007/AC-P1-010 com evidência
  documental conforme plano §9.7 e lacunas registradas em §5 (não suavizado).
- [x] Standards aplicáveis verificados — lint e build do frontend verdes;
  suítes backend e integração verdes (evidências no run `testing`,
  2026-12-22); autorização via `require_roles`, RFC 7807, fronteiras
  router → service → domain → repository mantidas (plano §1.1).
- [x] Segurança, observabilidade e operação consideradas — security
  assessment SEC-001..010 com plano de tratamento (§10 do relatório):
  SEC-003/004/005/007/008 incorporados na implementação (com testes);
  SEC-001/SEC-002/SEC-006 materializados no runbook (controles operacionais,
  não código — ver §5 L-3); SEC-009 existente, não introduzida por F1;
  SEC-010 no runbook. CorrelationId/TraceId herdados (NFR-MVP-007).
- [x] Documentação atualizada — specification §19 (matriz critério →
  requisito) reconciliada nesta matriz; plano §9 (validação); runbook e plano
  de medição no diretório da feature; este `traceability.md`.
- [ ] Revisão independente pré-PR realizada em contexto novo — **pendente**
  (Etapa 7 do lifecycle); não executada nesta entrega até o momento.

## 4. Justificativas de Não Aplicabilidade / Adiamento

| Item | Justificativa |
|---|---|
| AC-P1-007 sem teste automatizado | O plano (§9.7) mapeia AC-P1-007 como evidência **documental** (walkthrough do runbook), pois o critério verifica a executabilidade do runbook ponta a ponta (seed + onboard sem passos fora do documento), não uma superfície de código. O walkthrough foi executado em 2026-12-22 e registrado em `runbook-bootstrap.md` §9 (9 passos OK). Lacuna registrada em §5 (L-1) por não haver teste automatizado. |
| AC-P1-010 sem teste automatizado | Idem plano §9.7: evidência documental (plano de medição + relatório P95 ao PO). A execução produtiva está **bloqueada por QO-002** (decisão do PO Q7: medição sempre no ambiente produtivo; smoke local não substitui). Lacuna registrada em §5 (L-2); o item permanece `pendente` até a execução. |
| REQ-P1-012 condicional | Condição resolvida: QO-004 confirmado pelo PO em 2026-12-22 → requisito **ativado** (commit `432eadf`) e coberto por teste. O caminho "não confirmado → registrar não aplicação" não se aplica. |
| QO-003 (convites/SSO) | Fora do escopo aprovado (specification §3.2); nenhuma implementação/teste esperado nesta entrega. |
| F7 busca/filtros, e-mail (F3-C2), first-run/auto-registro (F2-B2/B3), reativação de membro, histórico de KR (F4-D2) | Fora do escopo aprovado (specification §3.2; plano §9.3 — exclusões explícitas verificadas). |

## 5. Lacunas e Pendências Explícitas

- **L-1 — AC-P1-007 sem teste automatizado.** Coberto apenas por evidência
  documental (walkthrough `runbook-bootstrap.md` §9, 2026-12-22). Se o
  checklist da entrega exigir teste automatizado para todo AC, esta é uma
  lacuna; a justificativa de não aplicabilidade está em §4.
- **L-2 — F6 execução produtiva pendente (REQ-P1-009 / AC-P1-010 /
  NFR-MVP-003).** Plano de medição pronto (`measurement-plan-nfr-mvp-003.md`)
  e script k6 validado por smoke local (§7 — não é evidência da NFR), mas a
  **execução no ambiente produtivo está bloqueada por QO-002** (responsável e
  ambiente a definir pelo PO). O relatório com P95 por cenário entregue ao PO
  permanece pendente; a validação da meta P95 ≤ 500 ms não foi realizada. Se
  os resultados forem desfavoráveis, comunicar ao PO sem suavização
  (REQ-P1-009(f)).
- **L-3 — SEC-001, SEC-002 e SEC-006 tratados apenas operacionalmente
  (runbook), não por código/teste.** SEC-001 (janela residual de propagação de
  desativação/papel — pior caso 86400 s com `refresh_ttl=0`), SEC-002 (ausência
  de rotação de senha na API — lacuna existente) e SEC-006 (sem guard de código
  para auto-desativação/último ADMIN — alinhado a R-10) estão materializados em
  `runbook-bootstrap.md` (§6, §7, §5/§5.1) como controles operacionais com
  decisão futura do PO. Não há teste automatizado para esses itens; risco
  aceito e registrado no security assessment (§10).
- **L-4 — Marcadores `SDD:` ausentes para IDs NFR-MVP-001/005/010.** A
  cobertura desses NFRs é demonstrada por testes marcados com
  `REQ-P1-###`/`SEC-###` (isolamento e credenciais — §1.3), mas nenhum
  marcador cita explicitamente o ID do NFR. Observação de marcadores, não de
  cobertura funcional; registrada para não suavizar a verificação manual.
- **L-5 — Metas do piloto não mensuráveis (QO-001).** Sem data/equipe do
  piloto definidas, as metas `mvp` §18.1.7 (≥5 oportunidades, ≥3 Discovery)
  não podem ser medidas; isso não é requisito funcional desta entrega, mas
  permanece aberto no run.
- **L-6 — Observação pré-existente: `create_feature_indexes.py` não cobre
  `workspaces`.** O script de índices de feature (herdado do `mvp`, inalterado
  nesta entrega — plano §1.16) não inclui `MongoWorkspaceRepository`; o índice
  único `uq_workspaces_tenant_name` (`features/workspaces/repository.py:21`)
  não é criado por nenhum dos scripts de índices (`create_feature_indexes.py`
  nem `create_identity_indexes.py`). Não é regressão desta entrega (os
  marcadores `SDD:` do repositório de workspaces referem-se ao uso pelo seed,
  REQ-P1-006), mas a lacuna de índices pré-existente (relacionada ao achado #5
  da revisão `mvp`) permanece e deve ser avaliada antes do piloto escalar.
- **L-7 — Revisão independente pré-PR pendente** (Etapa 7) — ver checklist §3.

## 6. Evidências

- **Commits da entrega** (`git log 6e872db..HEAD`): `b81c564` (F1 backend),
  `e720e0b` (F1 integração Mongo + UI Admin), `61e165e` (micro-ajustes #6/#7 —
  REQ-P1-010/011), `b7311fc` (F3 + F5), `afba43f` (F2 runbook + F6 plano de
  medição), `432eadf` (F4 ativado — QO-004 confirmado), `fc715e8` (registro de
  implementation/testing completed no run). Diff total: 38 arquivos, +3728/-30.
- **Testes executados** (evidência do run `testing`, 2026-12-22): backend
  unit 245 passed/15 skipped; integração Mongo opt-in 14 passed/2 skipped
  (`FLUXIUM_MONGO_URI` directConnection); frontend E2E Playwright 21 passed
  (suíte completa); lint e build do frontend verdes; smoke k6 documentado em
  `measurement-plan-nfr-mvp-003.md` §7. **Revalidação local nesta etapa**
  (2026-12-22): `uv run pytest tests/unit -q` → 242 passed (verde);
  `tests/integration` sem `FLUXIUM_MONGO_URI` → 1 passed/15 skipped (opt-in
  esperado). Diferença de contagem unitária (242 vs 245 do registro do run)
  registrada como observação; ambas as execuções verdes.
- **Marcadores `SDD:`** verificados por grep em `backend/app`,
  `backend/scripts`, `backend/load/k6`, `backend/tests`, `frontend/src` e
  `frontend/tests`: `REQ-P1-001..012`, `AC-P1-001..013` (exceto 007/010 —
  documentais), `RN-P1-001`, `NFR-MVP-002/003`, `SEC-003/004/005/007/008`
  presentes; IDs inexistentes na specification não encontrados.
- **Artefatos da entrega:** `runbook-bootstrap.md` (walkthrough §9),
  `measurement-plan-nfr-mvp-003.md` (plano + smoke §7), `security-assessment.md`
  (SEC-001..010 + plano de tratamento §10), `backend/scripts/seed_first_admin.py`,
  `backend/load/k6/nfr-mvp-003.js`.
- **Fontes originais:** `discovery-brief.md` (feature) e
  `sources/demanda-pdrf-pilar-1.md` (confirmado presente em `sources/`).

## 7. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | Criação da matriz de rastreabilidade (Etapa 6): REQ-P1-001..012, RN-P1-001 (clarificada), AC-P1-001..013 e NFRs relevantes mapeados a código/testes/evidência; QO-001..004 com status atual (QO-004 RESOLVIDA — F4 ativado); lacunas L-1..L-7 registradas; nenhum gate registrado | sdd-validation (agente) via sessão orquestradora |