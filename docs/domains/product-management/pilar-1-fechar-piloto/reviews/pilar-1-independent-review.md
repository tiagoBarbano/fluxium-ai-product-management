# Independent Review — `pilar-1-fechar-piloto`

> **Domínio:** `product-management` • **Feature:** `pilar-1-fechar-piloto`
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json` (etapa `codeReview` in_progress)
> **Entradas recebidas:** specification aprovada, security-assessment, plano de
> implementação, traceability, análise, runbook, plano de medição, diff
> (`git diff 5cfd120..HEAD`), código e testes — lidos diretamente nas fontes.
>
> Revisão independente da etapa `codeReview`, conduzida em sessão isolada, sem o
> histórico da conversa de implementação. Nenhum código de produção foi
> alterado e nenhum commit foi criado durante esta revisão (árvore git limpa ao
> final). Este relatório **não aprova o PR nem registra gate** — a aprovação é
> decisão humana registrada no run.

---

## 0. Limitações do Contexto

- **Evidências reexecutadas nesta revisão:**
  - Suíte completa backend: `cd backend && uv run python -m pytest tests -q` →
    **245 passed, 15 skipped** (260 coletados). Confere exatamente com o
    número registrado no run (`backend unit 245 passed/15 skipped`).
  - E2E Playwright: `npx playwright test` → **21 passed** (suíte completa,
    incluindo os 9 specs novos: admin ×2, proposals ×4, okrs ×1,
    initiatives ×1, audit ×1). Confere com a alegação.
  - Frontend: `npm run lint` (eslint) e `npm run build` → **verdes**. Confere.
  - Integração opt-in sem `FLUXIUM_MONGO_URI`/flag → **1 passed, 15 skipped**,
    comportamento de skip documentado correto.
- **Suíte de integração Mongo não reexecutada** nesta revisão: o replica set
  local não está acessível a partir desta sessão (`ServerSelectionTimeoutError`
  em `mongodb://localhost:27017/?replicaSet=rs0`). A verificação limitou-se à
  leitura integral dos 3 testes de integração
  (`tests/integration/test_identity_members_mongo.py`) e ao mapeamento na
  traceability. A alegação "14 passed/2 skipped com directConnection" **não foi
  confirmada por reexecução**. Confiança: média-alta (specs íntegros e
  coerentes com o comportamento unitário já reexecutado).
- **Smoke k6 (§7 do measurement-plan):** números de P95 e a execução de 2026-12-22
  não foram reproduzidos (k6 não é dependência do repositório; a execução
  produtiva está bloqueada por QO-002 de todo modo). O documento registra o
  smoke explicitamente como **não evidência de NFR-MVP-003** — correto conforme
  decisão Q7.
- As conclusões do implementador (traceability, testing-evidence, plano) foram
  tratadas como **alegações a verificar**; cada uma abaixo foi confirmada ou
  refutada contra as fontes.
- O diff total da entrega é de 45 arquivos (+7505/−25, incluindo docs); o
  escopo de código/testes (`6e872db..HEAD`, backend+frontend) é de 35 arquivos
  (+3127/−25). A alegação "38 arquivos, +3728/−30" aproxima o escopo, mas os
  números exatos diferem — sem impacto na avaliação.

## 1. Diagnóstico Geral

A entrega cobre o escopo aprovado da specification
(`REQ-P1-001..012`, `AC-P1-001..013`, `RN-P1-001`) e implementa dois itens que
eram achados da revisão do MVP: a auto-transição `CONVERTED` (SUGGESTION #6 do
precedente `mvp-independent-review.md`) e o filtro `proposal` na auditoria
(SUGGESTION #7).

Verificações independentes dos pontos críticos:

- **F1 — Gestão de membros (REQ-P1-001..004, AC-P1-001..006):**
  - `GET /identity/users?workspace_id=&limit=` e `PATCH /identity/users/{id}`
    restritos a `ADMIN` via `require_roles`
    (`backend/app/shared/auth/identity_router.py:59,62-89`); 403/404/422
    mapeados sem vazamento de dados (`identity_router.py:70-72,86-89`;
    teste `test_list_members_rejects_foreign_workspace_without_data_leak`).
  - Isolamento: listagem exige `workspace_id ∈ principal.workspace_ids`
    (`identity_service.py:103-104`); atualização exige sobreposição de
    workspace (`identity_service.py:122-125`); todas as consultas de
    repositório tenant-scoped (`identity_repository.py:110-113,170-193`).
  - Reativação rejeitada com 422 (R-14): validator em
    `identity_schemas.py:41-48`; testes unitários e de rota
    (`test_identity_members.py:319-330,590-598`).
  - Desativação sem exclusão física: documento preservado com `updated_by`;
    login bloqueado (`find_user` filtra `active`, `identity_repository.py:112`);
    refresh fail-closed (`identity_service.py:359-360`). Testes:
    `test_deactivated_member_loses_access_without_physical_deletion`,
    integração `test_deactivated_member_blocked_at_login_and_refresh`.
  - UI: rota `/admin` com gate `canManageMembers` (ADMIN)
    (`frontend/src/app/admin/page.tsx`, `lib/authorization.ts:21-23`), item de
    nav gated (`app-shell.tsx`), listagem/criação/alteração/desativação com
    feedback e estados de erro (`features/admin/components/member-management.tsx`);
    i18n pt/en completo.
- **F2 — Seed do primeiro ADMIN (REQ-P1-006, AC-P1-007):**
  `backend/scripts/seed_first_admin.py` reutiliza `IdentityService.create_user`
  (scrypt, validações, auditoria — ator `system:seed-first-admin`,
  `:47`); cria workspace via `WorkspaceRepository` tenant-scoped quando
  inexistente (`:107-122`); idempotente (409 interno → mensagem + exit 1,
  `:141-148`); senha mínima validada antes de qualquer escrita (`:164-170`).
  Runbook documenta bootstrap, recuperação de lockout (Opção A/B), propagação
  de desativação e rotação de senha.
- **F3 — Badge de pendências (REQ-P1-007, AC-P1-008):** store
  `useSyncExternalStore` com polling 60 s + revalidação em focus + re-fetch
  imediato pós-decisão (`pending-proposals-store.ts:20,60-72,108-111`); gating
  por papel decisor (`canApprove`, RN-001) em shell e tela
  (`app-shell.tsx:37-43,76-77`; `pending-proposals.tsx:29-35,162-165`);
  saturação documentada em 100 (`PENDING_LIMIT`, R-13 — o endpoint existente
  satura; nenhuma infraestrutura nova foi criada, conforme plano §1.4);
  `start()` reseta a contagem a cada início (evita contagem defasada entre
  sessões, `:64-67`); sem fetch ocioso para papéis não decisores
  (`emptyPendingSubscribe`). E2E com 4 testes incluindo isolamento por
  workspace (mock com dois workspaces).
- **F4 — Progresso dos KR (REQ-P1-012, AC-P1-013 — ativado por QO-004):**
  deriva client-side sem endpoint novo (`okr-management.tsx:66-83,255-295`):
  `current_value` nulo → 0%; `target` ≤ 0 ou não numérico → "não disponível"
  (sem barra); cap de 100% na exibição; `role="progressbar"` com aria.
  Sem histórico/timeline (D2 fora do escopo, respeitado).
- **F5 — Business Plan na Detail (REQ-P1-008, AC-P1-009):** o painel já
  renderizava rationale + os 7 campos 5W2H (incluindo `how_much` —
  `initiative-detail.tsx:34-41`) + versão + link Canvas desde o MVP; a entrega
  alterou título/comentários/marcadores (`:302-312`). O desvio relatado
  ("F5 já renderizava conteúdo") é **confirmado** e o AC continua satisfeito
  (E2E `detail-business-plan.spec.ts` verifica conteúdo e Canvas editável).
- **F6 — Medição NFR-MVP-003 (REQ-P1-009, AC-P1-010):** script k6 com 5
  cenários, thresholds `http_req_duration{scenario:<nome>}: p(95)<500` +
  `http_req_failed < 1%` (`nfr-mvp-003.js:273-281`), setup cria usuário de
  medição via o próprio endpoint F1, execução **sempre produtiva** (Q7);
  parametrização `FLUXIUM_K6_VUS`/`FLUXIUM_K6_DURATION`. A "armadilha `K6_*`"
  é real e corretamente documentada: o k6 v0.54.0 interpreta `K6_<opção>`
  como override das próprias options e quebra com `options.scenarios`
  (`nfr-mvp-003.js:40-44`; `README.md:79-85`; measurement-plan §3.2) — o
  prefixo `FLUXIUM_K6_*` é a mitigação correta. Plano de medição completo
  (cenários, dados residuais, relatório, comunicação sem suavização);
  **execução produtiva bloqueada por QO-002** e registrada como `parcial`
  (lacuna L-2) — não suavizado.
- **REQ-P1-010 — auto-CONVERTED (AC-P1-011, RN-P1-001):** transição executada
  **antes** do insert da Initiative, somente quando a Opportunity está
  `QUALIFIED`; `replace` otimista sobre o documento existente preserva
  histórico (RN-007: `created_at`/`created_by` intactos); conflito concorrente
  levanta `InitiativeConflictError` → **409** e **nenhuma Initiative é criada**
  (`features/initiatives/service.py:73-95`; `router.py:56-59`); evento
  `opportunity.converted` auditado com versões antes/depois; caminho manual de
  mudança de estado preservado. 8 testes unitários cobrem QUALIFIED, os outros
  4 estados (parametrizado), conflito, auditoria, mapeamento HTTP e não
  regressão do manual. Resolve a SUGGESTION #6 da revisão do MVP.
- **REQ-P1-011 — filtro `proposal` na auditoria (AC-P1-012):** opção adicionada
  ao filtro (`audit-table.tsx:8-11`) com i18n; backend já aceitava `resource`
  livre com índice composto (`shared/audit/router.py:25`;
  `repository.py:53-54`) — alegação verificada; mock E2E ajustado para igualdade
  exata como o backend (`mock-api.ts:748-751`). Resolve a SUGGESTION #7 do MVP.
- **Erros sem vazamento:** todas as superfícies novas retornam 403 genérico
  (`"Workspace access denied"`), 404 genérico, 409 com instrução de retry;
  nenhuma resposta ecoa identificadores de workspace alheio (teste dedicado).
- **Marcadores `SDD:`** presentes e corretos nos arquivos alterados
  (REQ/AC/SEC correspondentes verificados por amostragem em backend, frontend,
  testes e scripts); nenhum marcador referencia requisito inexistente.

**Total: nenhum BLOCKER; nenhum achado REQUIRED; 3 RISK e 4 sugestões/observações
(seções 2 e 3).**

## 2. Problemas Críticos

> Bloqueadores. Nenhum problema de severidade crítica/BLOCKER foi identificado.

| # | Problema | Evidência | Severidade |
|---|----------|-----------|------------|
| — | Nenhum (sem BLOCKER nesta revisão) | — | — |

## 3. Melhorias Recomendadas

| # | Achado | Classificação | Evidência |
|---|--------|---------------|-----------|
| 1 | **NFR-MVP-003 permanece não verificada (F6).** O plano de medição está pronto e o script validado por smoke local, mas a execução produtiva está **bloqueada por QO-002** (responsável/ambiente produtivo a definir pelo PO) e o relatório com P95 por cenário não foi entregue. O status `parcial` da traceability está correto e não suavizado; porém, a aprovação do gate `codeReview` **não pode** ser lida como verificação da NFR. Mantém-se como risco aberto até a execução produtiva. | **RISK** | `measurement-plan-nfr-mvp-003.md` §1/§5/§7; `traceability.md` §1.4 (AC-P1-010 `parcial`, L-2); `nfr-mvp-003.js:12-14` |
| 2 | **AC-P1-007 coberto apenas por evidência documental.** O walkthrough do runbook (§9, 9 passos, 2026-12-22, ambiente limpo com database dedicado e limpeza posterior) está registrado e é coerente com o script e com a UI, conforme plano §9.7. Não há teste automatizado; a lacuna L-1 está registrada. Aceitável como evidência, mas o runbook passa a depender de manutenção manual para continuar "executável" — qualquer alteração no seed/F1 exige re-walkthrough. | **RISK** | `runbook-bootstrap.md` §9; `traceability.md` §4/§5 (L-1) |
| 3 | **`create_feature_indexes.py` não cobre o repositório `workspaces` (L-6).** `MongoWorkspaceRepository.ensure_indexes` existe (`features/workspaces/repository.py:21`) mas nenhum script o invoca — nem `create_feature_indexes.py` (lista sem workspaces), nem `create_identity_indexes.py`. **Pré-existente** (o repositório e seu `ensure_indexes` já existiam em `5cfd120`; o diff da entrega só acrescenta `find_by_id`). Mesma classe do achado #5 da revisão do MVP (adiado por recomendação). Impacto baixo (coleção pequena, busca por `id`), mas os índices da coleção `workspaces` nunca são criados em nenhum caminho de deploy. | **RISK** | `backend/scripts/create_feature_indexes.py:20-33` (lista sem `MongoWorkspaceRepository`); `features/workspaces/repository.py:13,21-26`; `git diff 5cfd120..HEAD -- backend/app/features/workspaces/repository.py` |
| 4 | **Lint de backend não configurado/limpo (DoD "Qualidade do Código"; standard `python-coding-standards.md` exige `ruff` e `mypy` limpos).** Não há `[tool.ruff]` nem configuração mypy no repositório, e o mypy **nem está instalado** no ambiente do projeto (`uv run mypy` → "Failed to spawn: mypy" — verificado nesta revisão); `ruff check` com defaults reporta 238 erros no código (maioria pré-existente: B008 em `Depends(...)`, I001 no estilo de imports relativos). Nos arquivos tocados pela entrega há 12 achados menores, **todos pré-existentes ou de estilo em testes novos**: F401 `get_current_principal` (`identity_router.py:26` — já unused em `5cfd120`), F401 `jwt`/`UTC`/`datetime`/`UserRole` (`identity_service.py:4,8,13` — verificado: já unused no base), F401/F841/RUF059/SIM103 em testes novos. A alegação "lint verde" do run é explicitamente do **frontend** (eslint+build, reexecutados e verdes) — não é enganosa, mas o item de DoD de backend fica sem atendimento. Não há regressão introduzida por esta entrega; recomenda-se: (a) configurar ruff (ex.: `flake8-bugbear.extend-immutable-calls = ["Depends"]`), (b) limpar os imports mortos tocados, (c) decidir mypy. | **SUGGESTION** | `backend/pyproject.toml` (sem `[tool.ruff]`/`[tool.mypy]`); saída de `uv run ruff check` nesta revisão; verificação no base via `git show 5cfd120:backend/app/shared/auth/identity_service.py` (0 usos de `jwt.`/`UserRole.`) |
| 5 | **Chave i18n órfã.** `"initiative.planSummaryTitle"` permaneceu em pt/en após o título do painel F5 ter sido trocado para `planExpandedTitle` — código morto de dicionário. | **SUGGESTION** | `frontend/src/lib/i18n.ts` (chave ainda presente; único consumidor era `initiative-detail.tsx`, agora usa `planExpandedTitle`) |
| 6 | **UI de membros opera com papel único.** O `<select>` de papel exibe `member.roles[0]` e qualquer alteração substitui o conjunto por um único papel (`member-management.tsx`, `changeRole`), enquanto o backend aceita e persiste conjuntos (`CreateUserRequest.roles: set[UserRole]`, `MemberResponse.roles: set[UserRole]`). Usuários com múltiplos papéis não são representáveis na UI. Nenhum AC exige múltiplos papéis na UI; registrar como limitação conhecida ou confirmar com o PO. | **SUGGESTION** | `frontend/src/features/admin/components/member-management.tsx` (`member.roles[0] ?? ""`); `backend/app/shared/auth/identity_schemas.py:12` |
| 7 | **Hydration mismatch na página de canvas (pré-existente).** Durante os E2E, o dev server registra "Hydration failed" em `initiative-canvas.tsx:197` (`canvas.loading`). O arquivo não foi alterado nesta entrega e o aviso já era conhecido na revisão do MVP (testing-evidence §6). Não bloqueante; candidato a correção própria. | **INFO** | saída de `npx playwright test tests/e2e/initiatives` nesta revisão; `mvp-independent-review.md` §4 (frontend) |

## 4. Verificação das Security Constraints (SEC-003/004/005/007/008)

| SEC | Exigência (security-assessment) | Verificação no código | Status |
|-----|--------------------------------|----------------------|--------|
| SEC-003 | Senha do seed nunca via argv; só env/prompt; sem log | `seed_first_admin.py:56-76` (argparse sem argumento de senha), `:79-88` (`resolve_password`: env `FLUXIUM_SEED_ADMIN_PASSWORD` → `getpass` com confirmação), `:164-170` (mínimo 12 antes de escrever), saída sem credencial; idempotência `:141-148` | **implementado** |
| SEC-004 | Listagem com limite (ou limite aceito registrado) | `identity_router.py:66` (`limit: int = Query(default=50, ge=1, le=200)`), aplicado no repositório com sort determinístico (`identity_repository.py:176-181`); testes de bounds 0/201/−5 → 422 (`test_identity_members.py:568-578`) e de limit efetivo (`:210-217`) | **implementado** |
| SEC-005 | Sobreposição de workspace com semântica user-global documentada | `identity_service.py:122-125` (exige interseção; papel é do usuário); comportamento testado nos dois sentidos (`test_identity_members.py:346-383`); documentação no runbook §4 e plano §1.2 | **implementado** |
| SEC-007 | Eventos de auditoria sem material de credencial; actor = subject | `_record_identity_audit` (`identity_service.py:164-184`: `actor=principal.subject`, metadata só com username/roles/situação); testes asserem ausência de chaves `password/secret/hash` e de "password" no metadata serializado (`test_identity_members.py:27,240-258,275-297,389-424`) | **implementado** |
| SEC-008 | Refresh fail-closed (401), tenant-scoped pelo `tenant_id` do documento de refresh, claims do documento atual, estrutura idêntica, single-use mantido, método no Protocol | `consume_refresh_token` marca `used_at` **antes** da reconsulta (single-use preservado mesmo em falha; `identity_repository.py:147-167`, no Protocol `:34-40`); `_reconsult_user` (`identity_service.py:348-361`): lookup `find_member_by_id(user_id, refresh_document["tenant_id"])` — tenant-scoped pelo documento de refresh (não pelo realm do request); usuário ausente/inativo → `PermissionError` (mapeado 401 no router, `identity_router.py:174-177`) sem revelar motivo; claims emitidos do documento atual (`:330-337`); `find_member_by_id` no Protocol (`identity_repository.py:51-53`); testes: usuário ausente, tenant trocado, claims do documento atual (`test_identity_members.py:430-472`), desativado no refresh (`:389-424`) | **implementado** |

Complementos de segurança verificados:

- **Isolamento tenant/workspace:** todas as novas consultas filtram por
  `tenant_id` (`identity_repository.py:110-113,170-193`;
  `workspaces/repository.py:31-33`); autorização por papel via `require_roles`;
  403 sem eco de dados de workspace alheio (teste dedicado).
- **Escalada de privilégio:** a superfície de atualização aceita apenas
  `roles`/`active` (validator rejeita outros campos por construção do Pydantic e
  rejeita `active=True` e corpo vazio); não há rota de auto-atribuição de papel;
  ADMIN não pode desativar o último admin por código — controle **operacional**
  documentado no runbook §5 (R-10: guard seria regra nova não aprovada —
  decisão registrada, não omissão).
- **NFR-MVP-005:** credenciais trafegam apenas para `/identity/*`; senha do
  formulário de criação não é persistida no cliente além do input; seed roda
  server-side.
- **Observabilidade:** eventos `identity.user.created/roles_updated/deactivated`
  e `opportunity.converted` com actor, versões e metadados sem credencial;
  auditoria injetada no service de identidade via `get_identity_service`
  (`identity_router.py:48-56`) — antes, o service de identidade nem recebia
  `AuditService`; a entrega corrigiu isso (NFR-MVP-002).

## 5. Testes

- **Unitários (reexecutados):** 245 passed, 15 skipped na suíte completa
  (`pytest tests`); 242 no diretório `tests/unit` isoladamente. Cobertura dos
  ACs verificada item a item contra a matriz da traceability (§1.4) — todas as
  11 linhas automatizadas conferem (nomes de teste citados existem e asserem o
  comportamento do AC, com amostragem direta em
  `tests/unit/shared/test_identity_members.py` e
  `tests/unit/features/initiatives/test_auto_convert.py`).
- **Qualidade das asserções:** boa — fakes tenant-scoped alinhados ao Protocol,
  asserções de isolamento (dois workspaces), de auditoria (before/after,
  ausência de credenciais), de saturação do badge (URL `status=PENDING&limit=100`
  no E2E), de conflito otimista (versão passada ao `replace` assertada) e de
  não-regressão (caminho manual de status, `test_service.py` atualizado para
  devolver entidade real do domínio).
- **Integração (não reexecutada — limitação da seção 0):** 3 testes opt-in com
  skipiff documentado (`FLUXIUM_RUN_MONGO_INTEGRATION=1`), database dedicado por
  teste com drop no teardown, cobrindo lifecycle persistido, bloqueio de
  desativado em login+refresh (SEC-008 contra Mongo real) e criação do índice
  `(tenant_id, workspace_ids)` com asserção da key exata.
- **E2E (reexecutados):** 21 passed. Os 9 testes novos cobrem: F1 (lista/cria/
  altera/desativa; gate ADMIN), F3 (badge ADMIN/PRODUCT_MANAGER, ausente a
  CONTRIBUTOR sem fetch ocioso, revalidação pós-decisão, isolamento por
  workspace), F4 (nulo→0%, alvo zero→indisponível, cap 100%), F5 (BP expandido
  + Canvas editável), auditoria (filtro `proposal`).
- **Skips justificados:** integração com reason explícito; AC-P1-007/AC-P1-010
  documentados como evidência documental conforme plano §9.7, com lacunas L-1/L-2
  registradas na traceability §5 — não há skip silencioso.
- **Lacunas de teste identificadas nesta revisão:** (a) polling de 60 s do store
  não é exercitado por nenhum teste (E2E cobre fetch/gating/revalidação, não o
  intervalo); (b) sem teste de UI para usuário com múltiplos papéis (achado #6);
  (c) integração não reexecutada nesta sessão. Nenhuma é bloqueante.

## 6. Verificação contra os Standards

| Standard/Seção | Evidência | Resultado | Pendência |
|----------------|-----------|-----------|-----------|
| `backend/python-api-guidelines.md` | Prefixo `/api/v1`; recursos substantivos; 200/201/401/403/404/409/422 consistentes (`identity_router.py:62-89`, `initiatives/router.py:56-59`); validação via Pydantic/FastAPI | atende | — |
| `backend/python-coding-standards.md` | Type hints, layering router→service→repository→domain respeitado, erros tipados (`IdentityConflictError`, `InitiativeConflictError`), Protocol para repositório | parcial | `ruff`/`mypy` não limpos (achado #4 — pré-existente, sem regressão da entrega) |
| `testing/python-pytest.md` | Estrutura unit/integration, fakes alinhados a Protocol, marker `integration` com skipiff documentado; 245 reexecutados e verdes | atende | Integração não reexecutada nesta revisão (seção 0) |
| `testing/playwright-e2e.md` | Specs novos por comportamento observável (papel, badge, contagem, filtro), mock-api fiel (filtro de resource por igualdade exata como o backend) | atende | Polling do store não coberto (seção 5) |
| `frontend/nextjs-typescript.md` | Estrutura feature-first (`features/admin`, `features/proposals/services`), `useSyncExternalStore` para store global, tipagem forte (`types/api.ts:37-45`), sem segredos no cliente, i18n pt/en | atende | Chave i18n órfã (achado #5) |
| `database/python-nosql-mongodb.md` | Consultas tenant-scoped com filtros indexáveis; índice `(tenant_id, workspace_ids)` criado por `ensure_indexes` e verificado por teste de integração; TTL de refresh tokens mantido | parcial | L-6: índices de `workspaces` nunca criados por script (achado #3, pré-existente) |
| `quality/code-review.md` / `quality/definition-of-done.md` | Este relatório segue a classificação do agente de revisão; DoD verificado por evidência (seção 7) | atende | Achados RISK das seções 1/3 devem ter tratamento registrado (QO-002, L-1, L-6, ruff) |
| `architecture/project-structure.md` | Stack Python/FastAPI + Next.js aprovada na specification; princípios (camadas, fail fast, imutabilidade) respeitados | nao aplicavel (stack Java) | — |

## 7. Definition of Done (verificação por evidência)

- ✅ Implementação concluída: 12 requisitos com código/teste/doc; REQ-P1-012
  condicional ativado por decisão humana registrada (QO-004).
- ✅ Regras de negócio validadas: RN-P1-001 (auto-CONVERTED só de QUALIFIED)
  testada parametrizada; RN-001 (gating de decisão) no badge; RN-007 (histórico
  preservado) assertado no auto-convert.
- ✅ Código compilando: build frontend verde; backend importa e roda (suítes).
- ✅ Testes passando: 245+15 (reexecutado); E2E 21 (reexecutado).
- ✅ Cobertura adequada: 11/13 ACs automatizados; 2 documentais com justificativa
  no plano §9.7 e lacunas registradas.
- ✅ Sem bugs conhecidos não aceitos: achados desta revisão classificados;
  nenhum bug funcional encontrado no código novo.
- ✅ Sem credenciais hardcoded: segredos só em `settings`/env; teste usa
  constantes de teste explícitas.
- ⚠️ Performance: NFR-MVP-003 **não verificada** (F6 bloqueada por QO-002 —
  risco #1, registrado, não suavizado).
- ✅ Segurança revisada: security-assessment SEC-001..010 com plano; SEC-003/
  004/005/007/008 implementados e verificados no código (seção 4).
- ✅ Observabilidade: eventos de auditoria novos com actor/versões; trace/correlation
  mantidos.
- ✅ Documentação atualizada: runbook, plano de medição, traceability, análise.
- ⚠️ Padrões da pasta `docs/`: ruff/mypy pendentes (pré-existente, achado #4);
  L-6 pré-existente (achado #3).

**Critérios de bloqueio do DoD:** nenhum disparado (sem erros de compilação,
sem testes falhando, sem vulnerabilidade identificada no código novo, sem logs
com dados sensíveis, sem alterações não documentadas).

## 8. Conclusão e Veredito

A entrega **Fecha o piloto** está substancialmente conforme à specification
aprovada: F1 (gestão de membros com isolamento e auditoria), F2 (seed +
runbook), F3 (badge com gating e revalidação), F4 (progresso de KR), F5 (BP
expandido), F6 (plano de medição pronto; execução produtiva bloqueada por
decisão humana pendente — QO-002) e REQ-P1-010/011/012. As cinco security
constraints verificadas (SEC-003/004/005/007/008) estão implementadas de fato
no código, com testes dedicados. As alegações de evidência do implementador
foram reexecutadas ou verificadas contra as fontes: 245+15 backend, 21 E2E,
lint/build frontend verdes — tudo confere. Os desvios relatados
(F5 já renderizava conteúdo; AC-P1-007/010 como evidência documental; armadilha
`K6_*`; L-6) foram confirmados como descritos.

**Veredito: APTO para a decisão humana do gate `codeReview.approved`**, sem
BLOCKER e sem achado REQUIRED. Condições e registros que acompanham a aprovação
(não bloqueiam o gate, mas devem constar do run):

1. **RISK #1 (QO-002/F6):** a aprovação do gate não verifica NFR-MVP-003; a
   medição produtiva e o relatório ao PO permanecem pendentes e bloqueados por
   decisão do PO.
2. **RISK #2 (L-1):** AC-P1-007 depende de re-walkthrough sempre que seed/F1
   mudarem; registrar como dívida de manutenção.
3. **RISK #3 (L-6):** índices da coleção `workspaces` fora de todos os scripts
   de deploy (pré-existente) — abrir item de correção junto dos índices (mesma
   classe do achado #5 do MVP, já adiado uma vez).
4. **SUGGESTION #4:** configurar `ruff` (com `extend-immutable-calls` para
   `Depends`), limpar os imports mortos em `identity_service.py`/`identity_router.py`
   e decidir sobre `mypy`, para que o item "ruff e mypy limpos" do DoD de backend
   seja verificável nas próximas entregas.
5. **SUGGESTION #5/#6:** remover a chave i18n órfã e documentar (ou submeter ao
   PO) a limitação de papel único na UI de membros.

A aprovação do gate é **decisão humana**, registrada em
`docs/plan/sdd-runs/pilar-1-fechar-piloto.json`; este relatório é evidência da
etapa e não a substitui.