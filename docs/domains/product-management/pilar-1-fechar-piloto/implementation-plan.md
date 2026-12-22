# Implementation Plan — Pilar 1 — Fechar o piloto

> **Domínio:** `product-management` • **Feature:** `pilar-1-fechar-piloto`
>
> **Specification:** `docs/domains/product-management/pilar-1-fechar-piloto/specification.md`
> (gate `specification` aprovado em 2026-12-22 por `tiagoBarbano`)
>
> **Analysis:** `docs/domains/product-management/pilar-1-fechar-piloto/analysis.md`
> (gate `analysis` aprovado em 2026-12-22 por `tiagoBarbano`)
>
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json`
>
> **Status:** rascunho
>
> O plano deriva da Specification aprovada e usa a Analysis como mapa de
> impactos. Não copia nem cria requisitos; as decisões funcionais aprovadas
> permanecem na Specification. Este documento decide apenas questões técnicas
> (arquitetura, alternativas, riscos e ordem de implementação). A implementação
> só começa quando `implementationPlan` e `planValidation` estiverem
> `approved` no run.

---

## 1. Arquitetura Proposta

### 1.1 Visão geral

A entrega não introduz serviço, banco ou integração nova. Tudo é construído
sobre a baseline do run `mvp`:

- **Backend FastAPI** (`backend/app/`): extensão **aditiva** da superfície de
  identidade (F1), mudança de comportamento na criação de Initiative
  (micro-ajuste #6, REQ-P1-010) e injeção de auditoria nas operações de
  identidade (NFR-MVP-002). Nenhum novo módulo de feature.
- **Frontend Next.js** (`frontend/src/`): nova área de administração (F1),
  badge de pendências no shell e na tela de propostas (F3), visão expandida do
  Business Plan na Initiative Detail (F5), filtro `proposal` na auditoria
  (micro-ajuste #7) e — condicional a QO-004 — barra de progresso dos KRs (F4).
- **Operação**: runbook de bootstrap com script de seed do primeiro `ADMIN`
  (F2), plano de medição de NFR-MVP-003 com cenários k6 (F6) e criação
  prévia dos índices de banco (achado #5 da revisão independente `mvp`).
- **Documentação**: plano e relatório de medição de F6 e runbook de F2 vivem
  no diretório da feature (`docs/domains/product-management/pilar-1-fechar-piloto/`).

Fronteiras mantidas (sem alteração): router → service → domain → repository
por feature (`sdd/standards/backend/python-api-guidelines.md`); autorização
via `require_roles` (`backend/app/shared/auth/authorization.py`); isolamento
tenant-scoped por `tenant_id` + `workspace_ids` do principal; RFC 7807 nos
erros (`backend/app/shared/errors.py`).

### 1.2 F1 — Gestão de usuários/membros (REQ-P1-001..REQ-P1-005)

**Decisão de modelo:** reaproveitar o campo `active` já persistido no
documento de usuário (`backend/app/shared/auth/identity_service.py:59-68`,
campo persistido em `active: True`) como situação do membro (`ATIVO`/
`DESATIVADO` da specification §11), acrescendo os campos aditivos
`updated_at`/`updated_by` no documento quando houver alteração de papel ou
desativação. **Não** criar coleção/modelo explícito de "membro": membros são
usuários do tenant cujo `workspace_ids` cobre o workspace; um modelo separado
duplicaria fonte de verdade e criaria sincronização com `identity_users`.

**Refinamento verificado sobre a analysis §3.1:** o bloqueio de login de
usuário desativado **já existe** — `MongoIdentityRepository.find_user` filtra
`{"username": ..., "tenant_id": ..., "active": True}`
(`backend/app/shared/auth/identity_repository.py:88-91`, presente desde o
commit `7a35f74`), portanto `issue_user_token`
(`identity_service.py:170-190`) não encontra usuário inativo e falha com
401. A lacuna real é o caminho de **refresh**: `refresh_user_oidc_token`
(`identity_service.py:201-231`) reemite tokens a partir do **snapshot**
gravado no documento de refresh token (`roles`/`workspace_ids` no momento da
emissão, `identity_service.py:243-255`) sem reconsultar o documento do
usuário — usuário desativado continua renovando acesso até o refresh expirar
e alteração de papel não retroage. O plano trata isso na seção 2 (alternativa
"reconsulta do documento no refresh").

**Operações (todas restritas a `ADMIN` via `admin_dependency =
require_roles(UserRole.ADMIN)`, `identity_router.py:50`):**

1. `GET /identity/users?workspace_id=X` — lista membros do workspace `X`
   (REQ-P1-001). `403` se `X ∉ principal.workspace_ids` (mesmo padrão de
   `_validate_workspaces`, `identity_service.py:287-290`, que mapeia
   `PermissionError` → 403 sem revelar dados, conforme AC-MVP-001). Retorna
   usuários com `workspace_ids` contendo `X`, ativos e inativos, com papel e
   situação (AC-P1-001).
2. `PATCH /identity/users/{user_id}` — atualização parcial de `roles` e/ou
   `active` (REQ-P1-003 e REQ-P1-004), auditada (NFR-MVP-002). Regras:
   - `roles` deve ser subconjunto de `UserRole` (enum Pydantic → `422` para
     papel inexistente); lista vazia é rejeitada (`422`) — membro não fica sem
     papel.
   - `active` aceita **apenas `false`** (desativação, REQ-P1-004); `true` é
     rejeitado com `422` — reativação está fora do escopo aprovado
     (specification §3.1/§11: transição `ATIVO -> DESATIVADO`; reativar
     exigiria nova decisão).
   - Ao menos um campo no corpo (`422` caso vazio).
   - Usuário inexistente → `404`; usuário sem workspace em comum com o
     principal → `403` (isolamento).
   - Sem exclusão física: apenas `active: false` + `updated_at`/`updated_by`
     (consistente com `mvp` §18.1.5 e retenção de cinco anos; AC-P1-005).
3. `POST /identity/users` — **existente**, reutilizado sem alteração de
   contrato para criação com papel (REQ-P1-002; já restrito a ADMIN e com
   `409` para duplicidade, `identity_router.py:52-64`). Passa a ser exposto
   pela UI Admin e a emitir evento de auditoria (hoje `create_user` não audita
   — verificado: `identity_service.py` não referencia `AuditService`).

**Propagação de papel/desativação (RESTRIÇÃO técnica tratada):** o access
token é JWT stateless (NFR-MVP-006) e permanece válido até expirar — limite
inerente que será documentado. Para que a alteração "passe a valer para as
operações subsequentes" (REQ-P1-003) e a desativação "perca o acesso"
(REQ-P1-004) no momento do refresh, o refresh passa a **reconsultar o
documento do usuário** por `subject` (`user:<id>`) antes de emitir: se o
usuário não existe ou está `active: false`, `PermissionError` → `401`
(fail-closed, sem revelar motivo); caso contrário, os claims `roles` e
`workspace_ids` são emitidos a partir do documento **atual** (não do snapshot).
A estrutura dos claims permanece idêntica (REQ-P1-005 satisfeito): apenas a
fonte dos valores passa a ser autoritativa no momento do refresh. Justificativa
da escolha completa na seção 2.

**Auditoria (NFR-MVP-002; specification §10):** `IdentityService` recebe
`audit: AuditService | None = None` (parâmetro opcional aditivo, mesmo padrão
de `InitiativeService.__init__`, `backend/app/features/initiatives/service.py:34-54`);
o router injeta `AuditService(MongoAuditRepository(database["audit_events"]))`
em `get_identity_service()` (`identity_router.py:40-47`). Eventos novos:
`identity.user.created`, `identity.user.roles_updated`,
`identity.user.deactivated`, com `resource="identity_user"`,
`resource_id=<user_id>`, versões `before/after` e um evento por workspace
afetado (workspace do usuário ∩ workspace do principal na atualização;
`request.workspace_ids` na criação) para que a trilha apareça em cada
workspace (isolamento NFR-MVP-001).

**CorrelationId/TraceId (NFR-MVP-007):** já propagado pelo middleware de
request context (`backend/app/main.py:41`,
`backend/app/shared/observability/request_context.py`) e capturado pelo
`AuditService` (`shared/audit/service.py:36-54`) — sem trabalho adicional.

### 1.3 F2 — Bootstrap do primeiro acesso (REQ-P1-006)

- **Runbook**: `docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md`
  (entrega versionada junto ao run; ver justificativa de localização na seção 2).
- **Seed do primeiro `ADMIN`**: novo script operacional
  `backend/scripts/seed_first_admin.py` que reutiliza `IdentityService.create_user`
  (hash de senha via `hashlib.scrypt`, validações existentes —
  `identity_service.py:59-68`) em vez de inserir documentos diretamente no
  banco. O script monta um principal sintético `ADMIN` (somente para satisfying
  `_validate_workspaces`), aceita `--username`, `--password`, `--workspace-id`
  e cria o documento de Workspace via `WorkspaceRepository`
  (`backend/app/features/workspaces/repository.py`) quando o workspace ainda
  não existe — cobrindo o caso "workspace a ser criado" da specification §5.
  O script roda server-side; credenciais não trafegam pela API nem pelo
  frontend (NFR-MVP-005).
- **Onboard dos demais membros**: exclusivamente pela UI Admin (F1) — passo do
  runbook, sem código novo.
- **Pré-requisitos operacionais documentados no runbook**: criação dos índices
  (`backend/scripts/create_feature_indexes.py` e `create_identity_indexes.py`,
  incluindo o novo índice de membros da seção 1.16) antes do uso do piloto e
  da medição de F6; garantia operacional de manter ao menos um `ADMIN` ativo
  antes de desativar membros (ver risco R-10 na seção 3 — guard de código não
  foi aprovado como requisito).
- First-run/auto-registro (F2-B2/B3) permanecem fora (specification §3.2).

### 1.4 F3 — Notificação in-app de decisões pendentes (REQ-P1-007)

**Decisão:** contador via **polling do endpoint existente**, sem infraestrutura
nova e sem endpoint novo (a specification §6 exige "Reutiliza a API existente
de propostas; nenhuma infraestrutura nova de notificação é criada").

- **Dado**: `GET /proposals?status=PENDING&limit=100`
  (`backend/app/features/proposals/router.py:50-69`), já consumido pelo
  overview (`frontend/src/features/overview/components/overview-dashboard.tsx:47`
  via `listPendingProposals`,
  `frontend/src/features/readiness/services/readiness-service.ts:24`).
  Contagem = `items.length`. **Limite documentado**: o endpoint tem `limit`
  máximo 100 (`proposals/router.py:55`); com mais de 100 propostas `PENDING`
  o badge satura em 100. Para o volume do piloto (meta de ≥3 Discovery) é
  aceitável; um endpoint de contagem dedicado foi considerado e descartado na
  seção 2.
- **Mecanismo de compartilhamento**: novo store cliente
  `frontend/src/features/proposals/services/pending-proposals-store.ts`
  seguindo o padrão `useSyncExternalStore` já usado no shell para a sidebar
  (`frontend/src/components/app-shell.tsx:14-22`): fetch no mount, polling de
  **60 s**, revalidação em `window focus` e função `refreshPendingCount()`
  exposta para re-fetch imediato após aprovar/rejeitar
  (`frontend/src/features/proposals/components/pending-proposals.tsx` já
  re-fetcha a lista após decisão — o store é notificado no mesmo ponto).
- **Exibição (AC-P1-008 exige shell E tela de propostas)**:
  - Shell: badge no item de nav "05" → `/proposals`
    (`frontend/src/components/app-shell.tsx:60`), renderizado apenas quando
    `canApprove(session.roles)` (`frontend/src/lib/authorization.ts:3,13-15` —
    ADMIN/PRODUCT_MANAGER, DERIVED de RN-001 e specification §12).
  - Tela de propostas: contagem no cabeçalho de
    `frontend/src/features/proposals/components/pending-proposals.tsx`.
- **Gating**: restrição de apresentação por papel no cliente; a garantia
  efetiva é a API (leitura aberta a todos os papéis autenticados —
  `proposals/router.py:19,20`), limite aceito e registrado na analysis §4.
  Nenhum vazamento entre workspaces: o endpoint já filtra por
  `principal.workspace_ids` via `list_filtered`
  (`backend/app/features/proposals/service.py:99-129`) — NFR-MVP-001.
- **Frequência 60 s**: consulta leve (índice de propostas por status existe,
  `backend/app/features/proposals/repository.py:18` `list_by_status`), sem
  estado de conexão; latência de atualização aceitável para o piloto.
  SSE/WebSocket descartados na seção 2.

### 1.5 F5 — Business Plan na Initiative Detail (REQ-P1-008)

- **Somente frontend**: o backend já expõe `GET
  /initiatives/{initiative_id}/business-plan` com auditoria
  (`backend/app/features/business_plans/router.py:34-76`, eventos
  `business_plan.created/updated` — correção do achado #2 da revisão `mvp`).
- A Initiative Detail já carrega o plano (`plan` em
  `frontend/src/features/initiatives/components/initiative-detail.tsx`) e
  exibe um painel-resumo (linhas 302-328: rationale, contagem de campos 5W2H
  preenchidos, versão, registro por chave e link para o Canvas). A visão
  expandida **estende este painel**: renderiza o conteúdo integral do
  Business Plan — rationale e cada campo 5W2H com seu texto
  (`what/why/where/when/who/how/how_much`, incluindo recursos e valores do
  `how_much`; chaves já definidas em `initiative-detail.tsx:34-42`) — mantendo
  versão, link e fluxo de edição no Canvas (`/initiatives/[initiativeId]/canvas`,
  `initiative-canvas.tsx`) inalterados. Conteúdo permanece versionado e
  auditável (REQ-MVP-012 — sem alteração de backend).
- Chaves i18n novas em `frontend/src/lib/i18n.ts` (pt-BR/en-US).

### 1.6 F6 — Medição de NFR-MVP-003 (REQ-P1-009)

- **Instrumento**: cenários **k6** versionados no repositório
  (`backend/load/k6/nfr-mvp-003.js` + `backend/load/k6/README.md`), executados
  **sempre no ambiente produtivo** (decisão PO Q7). Não há ferramenta de carga
  no repositório (analysis §3.7) e o backend não expõe métricas
  (grep `prometheus|/metrics` vazio) — ver seção 2 para a comparação com
  Prometheus e logs.
- **Cenários (5, representativos conforme brief F-1)** — todos sobre endpoints
  existentes:
  1. `GET /api/v1/products` (listagem — `backend/app/features/products/router.py:37`);
  2. `GET /api/v1/products/{product_id}/initiatives` (leitura do overview —
     `backend/app/features/initiatives/router.py:72`);
  3. `POST /api/v1/opportunities` + `PATCH /api/v1/opportunities/{id}`
     (CRUD de oportunidade — `backend/app/features/opportunities/router.py:34,77`);
  4. `GET /api/v1/proposals?status=PENDING` (listagem de pendências —
     `backend/app/features/proposals/router.py:50`);
  5. `GET /api/v1/audit-events` (trilha de auditoria —
     `backend/app/shared/audit/router.py:21`).
- **Autenticação dos cenários**: usuário dedicado de medição criado via F1
  (`POST /identity/users`) e token obtido via `POST
  /identity/users/token`; o README documenta o setup sem suavizar resultados.
- **Pré-requisito (achado #5 da revisão `mvp`)**: índices de banco criados
  antes da medição — execução dos scripts existentes
  (`backend/scripts/create_feature_indexes.py`,
  `backend/scripts/create_identity_indexes.py` + novo índice da seção 1.16).
  Mantém-se o modelo "scripts no deploy" (a revisão já tratou como risco
  aceito; `backend/app/main.py` continua sem hook de lifespan — ver seção 2).
- **Artefatos**:
  - `docs/domains/product-management/pilar-1-fechar-piloto/measurement-plan-nfr-mvp-003.md`
    — plano (ambiente, cenários, carga, critério P95 ≤ 500 ms, pré-requisitos);
  - `docs/domains/product-management/pilar-1-fechar-piloto/measurement-report-nfr-mvp-003.md`
    — relatório entregue ao PO com P95 por cenário; resultados desfavoráveis
    são comunicados **sem suavização**, podendo indicar "NFR não atingível no
    ambiente atual" (REQ-P1-009(f); ressalva do Reviewer, brief §8).
- **Bloqueio de execução**: QO-002 (responsável e definição do ambiente
  produtivo) — o plano de medição pode ser elaborado agora; a execução não.

### 1.7 Micro-ajuste #6 — Transição automática de Opportunity (REQ-P1-010, RN-P1-001)

- Ponto de mudança: `InitiativeService.create`
  (`backend/app/features/initiatives/service.py:56-99`). Após
  `_validate_opportunity` (que valida workspace mas **não** estado —
  `initiatives/service.py:240-245`), se `opportunity.status is
  OpportunityStatus.QUALIFIED`:
  1. `opportunity.transition_to(OpportunityStatus.CONVERTED)` — a máquina de
     estados do domínio (`backend/app/features/opportunities/domain/entities.py:69-77`)
     já permite somente `QUALIFIED -> CONVERTED`; a validação permanece
     inalterada (RN-P1-001: única origem permitida);
  2. `opportunity.touch()` (incrementa `version`, `entities.py:36-37`) e
     `await self._opportunities.replace(tenant_id, opportunity,
     expected_version)` — concorrência otimista já existente
     (`backend/app/features/opportunities/repository.py:52-57`);
  3. se `replace` retornar `False` (modificação concorrente), abortar a
     criação da Initiative com conflito mapeado para `409` (novo
     `InitiativeConflictError` + mapeamento no router
     `backend/app/features/initiatives/router.py:50-56`, que hoje mapeia
     `InitiativeReferenceError`→404 e `InitiativeAccessError`→403) — a
     Initiative **não** é criada; o usuário tenta novamente;
  4. registrar evento de auditoria `opportunity.converted`
     (`resource="opportunity"`, `before_version`/`after_version`,
     `metadata={"auto": true, "initiative_id": ...}`) via `self._audit` já
     injetado — NFR-MVP-002. (A transição manual hoje não audita — verificado
     em `backend/app/features/opportunities/service.py:91-94`; a transição
     automática é alteração do sistema e entra auditada.)
- **Ordenação**: transição executada **antes** do insert da Initiative
  (`initiatives/service.py:90`), minimizando a janela de estado
  inconsistente; falha do insert após transição é risco residual de baixa
  probabilidade registrado na seção 3 (mesma classe de ordering best-effort já
  presente na criação de Initiative — validate → insert → audit não
  transacional).
- Estados diferentes de `QUALIFIED` (`NEW`, `DISCOVERY`, `REJECTED`,
  `CONVERTED`): **nenhuma transição automática**; estado atual mantido
  (decisão PO 2026-12-22, specification §15.2). Atualização manual permanece
  (`opportunities/service.py:91-94`) — mudança é aditiva.
- Histórico da Opportunity preservado (RN-007): a transição usa o documento
  existente com `replace` otimista; nenhum campo é apagado.
- **Verificação de testes existentes**: os testes unitários de Initiative
  (`backend/tests/unit/features/initiatives/test_service.py`) asserem apenas
  estado de Initiative (linhas 106, 218-258) — nenhum teste existente asser
  estado de Opportunity após criação de Initiative (verificado por busca em
  `backend/tests/`); os testes da máquina de estados
  (`backend/tests/unit/features/opportunities/test_domain.py:23-25,42-47`)
  permanecem válidos. Cobertura nova será adicionada (seção 6).

### 1.8 Micro-ajuste #7 — Filtro `proposal` na auditoria (REQ-P1-011)

- **Praticamente só frontend** (confirma interpretation §8 da analysis): o
  backend já aceita `resource` como string livre
  (`backend/app/shared/audit/router.py:25`), grava `resource="proposal"` nos
  eventos de decisão (`backend/app/features/proposals/service.py:250-252`) e o
  índice composto já cobre `resource` (`backend/app/shared/audit/repository.py:25-26,53`).
- Mudança: adicionar a opção `proposal` ao select de recursos em
  `frontend/src/features/audit/components/audit-table.tsx:11` (hoje apenas
  "todos", `readiness_assessment` e `initiative`) + chave i18n. Os eventos de
  usuários (F1, `resource="identity_user"`) permanecem visíveis via "todos os
  recursos" — novo filtro para `identity_user` **não** foi aprovado e não será
  criado.

### 1.9 F4 — Progresso dos Key Results (REQ-P1-012, condicional a QO-004)

- **Somente se QO-004 confirmar o uso de OKRs no piloto.** Sem confirmação, o
  requisito não é ativado e a não aplicação é registrada na rastreabilidade
  (specification §6/§14).
- **Origem dos dados**: deriva **client-side** — `KeyResultResponse` já expõe
  `target: Decimal` e `current_value: Decimal | None`
  (`backend/app/features/okrs/schemas/responses.py:7-15`); endpoint de
  agregação dedicado descartado (seção 2).
- **UI**: barra de progresso por KR na tela de OKR
  (`frontend/src/features/okrs/components/okr-management.tsx`, bloco
  `okr-key-results`, linhas ~234-246, que hoje exibe apenas `target`).
  Cálculo: `current_value / target`; `current_value` nulo → 0%; `target` zero
  ou não numérico → sem barra ("não disponível"); percentual limitado a 100%
  na exibição. Sem histórico/timeline (D2 fora do escopo).
- Restrição de processo: consulta a `node_modules/next/dist/docs/` antes de
  escrever UI (`frontend/AGENTS.md` — breaking changes nesta versão do
  Next.js).

### 1.10 Endpoints

| Endpoint | Método | Autorização | Status | Requisito |
|----------|--------|-------------|--------|-----------|
| `/api/v1/identity/users?workspace_id=X` | GET | `ADMIN` (`admin_dependency`) | **novo** | REQ-P1-001 |
| `/api/v1/identity/users/{user_id}` | PATCH | `ADMIN` (`admin_dependency`) | **novo** | REQ-P1-003, REQ-P1-004 |
| `/api/v1/identity/users` | POST | `ADMIN` | existente (sem alteração de contrato) | REQ-P1-002 |
| `/api/v1/proposals?status=PENDING` | GET | papéis autenticados (existente) | existente (reutilizado) | REQ-P1-007 |
| `/api/v1/initiatives/{id}/business-plan` | GET | existente | existente (reutilizado) | REQ-P1-008 |
| `/api/v1/audit-events?resource=proposal` | GET | existente | existente (reutilizado) | REQ-P1-011 |

Nenhum outro endpoint novo. F4 não cria endpoint; F6 é operacional (k6).
Contratos existentes não são alterados (REQ-P1-005; guidelines de API
versionamento — `sdd/standards/backend/python-api-guidelines.md`).

### 1.11 DTOs (`backend/app/shared/auth/identity_schemas.py`)

- **Novo** `MemberResponse`: `id`, `username`, `roles: set[UserRole]`,
  `workspace_ids: set[str]`, `active: bool`, `created_at`, `updated_at | None`
  (situação e datas exigidas por REQ-P1-001/specification §10).
- **Novo** `UpdateMemberRequest`: `roles: set[UserRole] | None = None`,
  `active: bool | None = None`; validador de modelo garante (a) ao menos um
  campo presente e (b) `active` apenas `false` (reativação fora do escopo).
- `UserResponse`, `CreateUserRequest` e demais schemas permanecem inalterados
  (extensão aditiva; AC-P1-006).

### 1.12 Entidades e modelo de dados

- **Nenhuma nova entidade de domínio.** `Opportunity`/`OpportunityStatus`
  inalterados (a máquina de estados já cobre `QUALIFIED -> CONVERTED`).
- Documento de usuário (`identity_users`): campos aditivos `updated_at`
  (`datetime`) e `updated_by` (`str`, subject do admin) gravados em alteração
  de papel/desativação; `active` já existe (`identity_service.py:67`).
- Documento de refresh token: sem alteração de schema (campo `revoked_at` já
  existe; a escolha da seção 2 dispensa revogação explícita).
- Proposta, Business Plan, Key Result e auditoria: sem alteração de modelo.

### 1.13 Serviços

- **`IdentityService`** (`backend/app/shared/auth/identity_service.py`):
  - novo `list_members(workspace_id, principal)` — valida workspace do
    principal (`PermissionError` → 403), delega ao repositório;
  - novo `update_member(user_id, request, principal)` — busca usuário por id
    (tenant-scoped), valida sobreposição de workspaces, aplica `roles`/`active`
    + `updated_at`/`updated_by`, grava via repositório e registra auditoria
    (`identity.user.roles_updated` / `identity.user.deactivated`);
  - `create_user`: passa a registrar `identity.user.created` (hoje não audita);
  - `refresh_user_oidc_token`: reconsulta o documento do usuário por
    `subject` após consumir o refresh token; fail-closed (401) se ausente ou
    inativo; emite `roles`/`workspace_ids` do documento atual;
  - construtor ganha `audit: AuditService | None = None` (aditivo).
- **`InitiativeService`** (`backend/app/features/initiatives/service.py`):
  `create` ganha o bloco de transição automática (seção 1.7) + novo
  `InitiativeConflictError`.
- Demais serviços inalterados.

### 1.14 Repositórios (`backend/app/shared/auth/identity_repository.py`)

Métodos novos no `Protocol IdentityRepository` e em
`MongoIdentityRepository` (todos tenant-scoped):

- `list_members_by_workspace(tenant_id, workspace_id) -> list[dict]` —
  `{"tenant_id": ..., "workspace_ids": workspace_id}` (inclui inativos);
- `find_member_by_id(user_id, tenant_id) -> dict | None`;
- `update_member(user_id, tenant_id, updates: dict) -> bool` —
  `$set` de `roles`/`active`/`updated_at`/`updated_by` com filtro por
  `id`+`tenant_id` (retorna se houve modificação).

`find_user` **não** muda (já filtra `active: True` — base do bloqueio de
login). Repositórios de feature inalterados (`OpportunityRepository.replace`
já existe e é reutilizado pela transição automática).

### 1.15 Integrações e eventos

- **Integrações**: nenhuma nova (specification §13). Superfície de identidade
  estendida aditivamente; AI Provider (Ollama) e OIDC internos inalterados;
  módulo legacy SMTP (`backend/app/shared/auth/auth.py`) permanece não
  montado (E6) e não é importado.
- **Eventos de auditoria novos** (collection `audit_events`, schema
  inalterado — `backend/app/shared/audit/models.py`):

| Ação | Recurso | Emissão |
|------|---------|---------|
| `identity.user.created` | `identity_user` | `IdentityService.create_user` |
| `identity.user.roles_updated` | `identity_user` | `IdentityService.update_member` |
| `identity.user.deactivated` | `identity_user` | `IdentityService.update_member` |
| `opportunity.converted` (`metadata.auto=true`) | `opportunity` | `InitiativeService.create` (auto-CONVERTED) |

Eventos existentes (`initiative.created`, `proposal.approved/rejected`,
`business_plan.created/updated`, etc.) permanecem. Nenhum evento novo em
filas/broker (não há infra de eventos; auditoria é o canal — consistente com
a baseline).

### 1.16 Alterações de banco de dados

- **Sem novas collections e sem migração** (MongoDB schemaless; campos novos
  são aditivos e optionais — documentos existentes continuam válidos).
- **Novo índice** em `identity_users`: `(tenant_id ASCENDING, workspace_ids
  ASCENDING)`, multikey, não único — suporta a listagem de membros
  (REQ-P1-001). Adicionar em `MongoIdentityRepository.ensure_indexes`
  (`identity_repository.py:53-81`) **e** em
  `backend/scripts/create_identity_indexes.py` (mesmo padrão dos índices
  existentes).
- **Índices de feature**: inalterados; `backend/scripts/create_feature_indexes.py`
  já cobre os 12 repositórios + auditoria.
- **F6 (achado #5)**: criação dos índices permanece como pré-requisito
  operacional via scripts no deploy (decisão na seção 2); o runbook de F2 e o
  plano de medição de F6 documentam a execução antes do piloto/medição.
- **Auditoria**: índice composto
  `(tenant_id, workspace_id, resource, resource_id)` já existe
  (`backend/app/shared/audit/repository.py:53`) — cobre os novos eventos sem
  mudança.

## 2. Alternativas Técnicas Consideradas

> Resolve as alternativas levantadas na analysis §6. Trade-offs de
> complexidade, custo, desempenho, escalabilidade e operação; a decisão
> escolhida é técnica e não promove preferência a requisito de produto
> (`sdd/core/lifecycle.md`, Etapa 2).

### 2.1 F3 — atualização da contagem de pendências

| Alternativa | Trade-offs | Decisão |
|-------------|------------|---------|
| **Polling do endpoint existente** (`GET /proposals?status=PENDING`, 60 s + focus + pós-decisão) | Zero infra nova; reutiliza caminho de dados já testado; latência de atualização ≤ 60 s; carga desprezível (consulta indexada); limite: contagem satura em 100 | **Escolhida** |
| SSE/WebSocket | Atualização em tempo real, sem polling; porém exige endpoint novo no backend, estado de conexão, reconexão e infraestrutura de notificação — a specification §6 veda ("nenhuma infraestrutura nova de notificação é criada"); custo/operação desproporcionais ao piloto | Descartada |
| Endpoint dedicado de contagem (`GET /proposals/pending-count`) | Contagem exata sem saturação em 100; porém contrato novo não autorizado (specification exige reutilizar a API existente) e desnecessário para o volume do piloto | Descartada |

**Justificativa**: a restrição aprovada (REQ-P1-007) determina reutilizar a
API existente; dentro desse limite, polling é a opção de menor complexidade e
operação, com latência aceitável para decisões de piloto.

### 2.2 F3 — ponto de exibição e compartilhamento do dado

| Alternativa | Trade-offs | Decisão |
|-------------|------------|---------|
| **Badge no shell + contagem na tela de propostas, via store cliente compartilhado** (`useSyncExternalStore`, padrão já usado na sidebar em `app-shell.tsx:14-22`) | Atende AC-P1-008 (shell **e** tela); um único fetch por sessão; revalidação pós-decisão imediata; sem store global novo (padrão local do projeto) | **Escolhida** |
| Apenas na tela de propostas | Menos código; porém não atende AC-P1-008 ("no shell da aplicação e na tela de propostas") | Descartada |
| Fetch independente em cada componente (como o overview já faz) | Simples; porém duplica requests e não dá revalidação coordenada pós-decisão | Descartada |

### 2.3 F1 — modelagem da situação do membro

| Alternativa | Trade-offs | Decisão |
|-------------|------------|---------|
| **Reaproveitar campo `active` persistido + campos aditivos `updated_at`/`updated_by`** | Já existe e já é filtrado no login (`identity_repository.py:88-91`); extensão mínima; consistente com arquivamento-only (`mvp` §18.1.5); sem nova fonte de verdade | **Escolhida** |
| Modelo/coleção explícito de "membro" (membership) | Situação/histórico mais ricos; porém duplica dados de usuário, exige sincronização com `identity_users` e cria superfície nova sem ganho para o piloto | Descartada |

**Bloqueio de acesso** (sub-decisão): bloqueio **na emissão** já existe via
filtro `active` em `find_user` (login falha para desativado); verificação
**por request** (checar `active` a cada requisição) foi descartada — exigiria
lookup de banco por request, contrariando a API stateless (NFR-MVP-006) e
adicionando latência/custo sem necessidade, pois o refresh reconsultado (2.4)
já encerra o acesso no ciclo de token mais curto.

### 2.4 F1 — propagação de alteração de papel/desativação

| Alternativa | Trade-offs | Decisão |
|-------------|------------|---------|
| **Reconsulta do documento de usuário no refresh** (fonte autoritativa de `roles`/`workspace_ids`/`active`; fail-closed 401 se ausente/inativo) | Papel novo e desativação valem no próximo refresh; sem revogação em massa; structure de claims inalterada (REQ-P1-005); código pequeno; limite residual documentado: access token já emitido segue válido até expirar (TTL padrão 7200 s, `settings.py` `identity_access_token_ttl_seconds`) | **Escolhida** |
| Revogação de refresh tokens na alteração de papel/desativação | Encerra renovação imediatamente; porém força re-login (UX), não afeta access tokens já emitidos de qualquer forma e exige método de revogação novo; redundante com a reconsulta para desativação | Descartada |
| Aceitar o limite do TTL e documentar apenas | Zero código; porém desativação não perda o acesso até o refresh token expirar (contraria REQ-P1-004/AC-P1-005) e papel novo não vale (contraria REQ-P1-003) | Descartada |

**Tratamento do limite (RESTRIÇÃO registrada na analysis §4)**: o limite
inerente (JWT stateless, NFR-MVP-006 — access token válido até expirar) é
**documentado** no runbook/relatório e Accepted com o TTL padrão de 7200 s; a
reconsulta no refresh garante que nem papel nem desativação "vazem" além do
próprio ciclo de renovação. A decisão respeita REQ-P1-005: a **estrutura** dos
claims não muda; apenas a fonte dos valores passa a ser o documento atual no
momento do refresh — que é precisamente o mecanismo exigido por REQ-P1-003
("passa a valer para as operações subsequentes").

### 2.5 F4 — origem do progresso dos KRs

| Alternativa | Trade-offs | Decisão |
|-------------|------------|---------|
| **Deriva client-side** a partir de `target`/`current_value` já na resposta (`okrs/schemas/responses.py:7-15`) | Zero backend novo; dado já exposto e tipado (`Decimal`); consistência garantida pelo contrato existente; cálculo trivial | **Escolhida** |
| Endpoint dedicado de agregação (percentual por KR) | Centraliza cálculo; porém superfície nova sem necessidade (dados já chegam completos), round-trip extra e acoplamento de contrato para apresentação | Descartada |

### 2.6 F6 — instrumento de medição de P95

| Alternativa | Trade-offs | Decisão |
|-------------|------------|---------|
| **k6 com cenários versionados** (`backend/load/k6/`) | Padrão de mercado; cenários reprodutíveis e documentados; P95 por cenário direto na saída; zero alteração de backend; funciona contra ambiente produtivo sem instrumentação | **Escolhida** |
| Instrumentar backend com Prometheus + usar compose existente (`docker/docker-compose.infra.yml:148-204`) | Métricas contínuas pós-piloto; porém exige instrumentação nova (hoje inexistente — analysis §3.7), target novo em `docker/prometheus.yml` (hoje sem alvo Fluxium), dashboards e operação — muito peso para uma medição pontual; reavaliar para monitoria contínua pós-piloto | Descartada (para este entrega) |
| Medição via logs/CorrelationId (alternativa F-2 do brief) | Menor custo; porém backend não garante log de duração por request (rigor baixo, análise manual) — insuficiente como evidência de P95 | Descartada |

**Índices (sub-decisão)**: manter **scripts no deploy**
(`create_feature_indexes.py`, `create_identity_indexes.py`) em vez de hook de
startup no `backend/app/main.py` (hoje sem lifespan): a revisão independente
`mvp` (achado #5) já tratou a criação no deploy como risco aceito; hook de
startup acoplaria boot a falha/latência de índice e mudaria comportamento de
infra sem necessidade. A execução vira passo explícito do runbook (F2) e do
plano de medição (F6).

### 2.7 F2 — localização e formato do runbook

| Alternativa | Trade-offs | Decisão |
|-------------|------------|---------|
| **Diretório da feature** (`docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md`) | Artefato da entrega, versionado junto ao run e rastreável na traceability; conteúdo executável (script de seed + passos UI) | **Escolhida** |
| `docs/workspace/` (documentação compartilhada) | Melhor descoberta operacional futura; porém mistura artefato de entrega com contexto compartilhado e escapa do rastreio do run | Descartada (link de descoberta pode ser adicionado depois, fora deste escopo) |

## 3. Riscos Técnicos, Modos de Falha e Limites

> Inclui os 9 riscos da analysis §5 (atualizados com as decisões deste plano),
> a avaliação de segurança recomendada pelo Reviewer (brief §8) e riscos
> adicionais identificados no planejamento. Severidade herdada da analysis.

| # | Risco | Mitigação/Controle | Responsável |
|---|-------|--------------------|-------------|
| R-01 | **Conflito RN-P1-001 × máquina de estados** (analysis §5, alta) — auto-`CONVERTED` só é válido de `QUALIFIED`; Initiative pode nascer de Opportunity em `NEW`/`DISCOVERY` | **Resolvido por decisão do PO (2026-12-22)**: transição automática somente de `QUALIFIED` (RN-P1-001); demais estados mantidos. Implementação usa `transition_to` do domínio (valida transição) + concorrência otimista (`replace` + `expected_version`) → `409` em conflito, sem criar Initiative | sdd-implementation + sdd-review |
| R-02 | **Escalação de privilégio / atribuição indevida de papel** na superfície administrativa de F1 (analysis §5, media) | Extensão aditiva sem alterar claims (REQ-P1-005, PO Q3); operações restritas a `ADMIN` (`require_roles`); auditoria de criação/papel/desativação (NFR-MVP-002); testes de autorização/isolamento (NFR-MVP-010); **avaliação `sdd-security` antes de implementar F1** (recomendação Reviewer brief §8 — passo 1 da ordem de implementação, bloqueante para o código de F1) | sdd-security (avaliação) + sdd-implementation |
| R-03 | **Alteração de papel não retroage a tokens emitidos** (analysis §5, media) — access token stateless válido até expirar; refresh com snapshot | **Decisão 2.4**: reconsulta do documento no refresh (papel/desativação valem no próximo refresh); limite residual documentado (TTL access 7200 s, NFR-MVP-006) no runbook/relatório; testes cobrem emissão pós-refresh com papel novo | sdd-implementation + documentação (runbook) |
| R-04 | **F6 sem ambiente produtivo definido não pode ser executada como evidência** (analysis §5, media) | Planejamento não bloqueado (plano de medição elaborado nesta entrega); execução bloqueada por **QO-002** (responsável + ambiente produtivo); relatório documenta ambiente obrigatoriamente | Product Owner (`tiagoBarbano`) |
| R-05 | **Backend sem instrumentação de métricas** — P95 via Prometheus exigiria instrumentação nova (analysis §5, baixa/media) | **Decisão 2.6**: k6 com cenários versionados (zero alteração de backend); Prometheus/monitoria contínua reavaliada pós-piloto | sdd-implementation |
| R-06 | **F4 condicional sem confirmação** (QO-004): construir visualização não usada (analysis §5, baixa) | Ativação somente mediante confirmação do PO; sem confirmação, requisito não ativado e não aplicação registrada na rastreabilidade (specification §6/§14) | Product Owner (`tiagoBarbano`) |
| R-07 | **Ruído de notificação** (F3) (analysis §5, baixa) | Contagem limitada a propostas `PENDING` não resolvidas; badge restrito por apresentação a ADMIN/PRODUCT_MANAGER (`canApprove`); polling 60 s + revalidação pós-decisão (sem spam) | sdd-implementation |
| R-08 | **Regressão nos fluxos de autenticação/identidade pela extensão aditiva** (analysis §5, baixa) | Não regressão verificada pelos testes existentes (`backend/tests/unit/test_identity_router.py`, `test_identity_service.py`, `test_auth.py`, `tests/integration/test_identity_mongo.py`, `test_oidc_rs256.py`) como base de AC-P1-006; suíte completa roda antes de qualquer merge de F1 | sdd-implementation + sdd-review |
| R-09 | **Piloto sem data/equipe (QO-001)**: metas do piloto não mensuráveis mesmo com entrega pronta (analysis §5, baixa) | Não bloqueia desenvolvimento; medição das metas depende da execução do piloto; registrada como questão em aberto da specification §18 | Product Owner (`tiagoBarbano`) |
| R-10 | **Bloqueio operacional: admin desativar a si mesmo ou o último `ADMIN` ativo** (risco identificado no planejamento — não é requisito aprovado) | **Sem guard de código** (nova regra de negócio exigiria decisão do PO); mitigação operacional no runbook de F2: manter ao menos um `ADMIN` ativo antes de desativar. Candidato a controle futuro a submeter ao PO | Product Owner + runbook (F2) |
| R-11 | **Ordenação da transição automática**: se o insert da Initiative falhar após a Opportunity convertida, fica Opportunity `CONVERTED` sem Initiative (janela residual) | Transição executada antes do insert (minimiza janela); falha de insert é erro de banco raro; recuperação manual disponível (transição manual de Opportunity existente); registrado como limite best-effort coerente com o ordering já não-transacional da criação de Initiative | sdd-implementation + sdd-review |
| R-12 | **Fail-closed do refresh**: reconsulta que falha por indisponibilidade de banco derruba refresh legítimo | Falha de lookup → `401` (mesmo erro de refresh inválido, sem revelar motivo); usuário pode re-autenticar (login não depende do caminho de refresh); comportamento consistente com fail-closed de segurança | sdd-implementation |
| R-13 | **Badge satura em 100** (`limit` máximo de `GET /proposals`) | Limite documentado (seção 1.4); volume do piloto muito inferior; endpoint de contagem dedicado descartado na 2.1 | sdd-implementation + documentação |
| R-14 | **Reativação de membro fora do escopo**: `PATCH` aceitando `active: true` criaria operação não aprovada | Validação rejeita `active: true` (`422`); reativação exige nova decisão (specification §11 prevê apenas `ATIVO -> DESATIVADO`) | sdd-implementation |
| R-15 | **Breaking changes de Next.js nesta versão** (`frontend/AGENTS.md`) — APIs/convenções podem divergir do treinamento dos agentes | Restrição de processo: consultar `node_modules/next/dist/docs/` antes de escrever qualquer UI desta entrega; verificar deprecation notices | sdd-nextjs-developer |
| R-16 | **Segurança de F1/F2 além de papéis** (superfície administrativa ampliada, seed de credenciais) | Avaliação `sdd-security` antes da implementação de F1 (R-02) cobre também o script de seed (NFR-MVP-005: credenciais não chegam ao frontend; script roda server-side); achados `blocking` seguem política de `sdd/docs/security-process.md` (decisão de bloqueio é humana) | sdd-security + Product Owner |

**Limites conhecidos aceitos**: (i) access token stateless válido até expirar
(R-03); (ii) contagem de pendências saturada em 100 (R-13); (iii) ordering
best-effort da transição automática (R-11); (iv) leitura de propostas aberta a
todos os papéis autenticados (existente, não alterado — gating do badge é de
apresentação, analysis §4); (v) F6 depende de ambiente produtivo ainda
indefinido (R-04/QO-002).

## 4. Componentes Envolvidos

- `backend/app/shared/auth/` (identity) — superfície administrativa de membros:
  listagem, atualização de papel/situação, auditoria, reconsulta no refresh.
- `backend/app/features/initiatives/` — criação de Initiative com transição
  automática da Opportunity `QUALIFIED -> CONVERTED` (RN-P1-001).
- `backend/app/features/proposals/` — reutilizado sem alteração (fonte da
  contagem de pendências e dos eventos `resource="proposal"`).
- `backend/app/features/okrs/` — reutilizado sem alteração (dados de KR para
  deriva client-side, condicional).
- `backend/app/shared/audit/` — reutilizado sem alteração de schema (novos
  eventos; índice existente cobre os novos recursos).
- `backend/scripts/` — `seed_first_admin.py` (novo), `create_identity_indexes.py`
  (novo índice), `create_feature_indexes.py` (inalterado, pré-requisito F6).
- `backend/load/k6/` — cenários de medição NFR-MVP-003 (novos).
- `frontend/src/features/admin/` (novo) — UI de gestão de membros (F1).
- `frontend/src/app/admin/` (novo) — rota da área administrativa.
- `frontend/src/components/app-shell.tsx` — badge de pendências no nav + item
  de navegação Admin (gating por papel).
- `frontend/src/features/proposals/` — store de contagem + exibição na tela de
  propostas (F3).
- `frontend/src/features/initiatives/components/initiative-detail.tsx` —
  visão expandida do Business Plan (F5).
- `frontend/src/features/audit/components/audit-table.tsx` — filtro `proposal`
  (micro-ajuste #7).
- `frontend/src/features/okrs/components/okr-management.tsx` — barra de
  progresso dos KRs (F4, condicional).
- `frontend/src/lib/` — `authorization.ts` (gate de gestão de membros),
  `i18n.ts` (chaves novas pt-BR/en-US).
- Documentação: runbook (F2), plano e relatório de medição (F6) no diretório
  da feature.

## 5. Arquivos e Classes Afetados

### 5.1 Novos

**Backend**

- `backend/scripts/seed_first_admin.py` — script operacional de seed do
  primeiro `ADMIN` (reutiliza `IdentityService.create_user`; cria Workspace
  quando necessário) — REQ-P1-006.
- `backend/load/k6/nfr-mvp-003.js` + `backend/load/k6/README.md` — cenários de
  medição P95 (5 cenários, seção 1.6) — REQ-P1-009.
- `backend/tests/unit/shared/test_identity_members.py` — testes unitários de
  listagem/atualização/autorização/isolamento/auditoria de membros.
- `backend/tests/unit/features/initiatives/test_auto_convert.py` (ou extensão
  de `test_service.py`) — transição automática `QUALIFIED -> CONVERTED`,
  estados mantidos, conflito otimista `409`, evento de auditoria.
- `backend/tests/integration/test_identity_members_mongo.py` — integração
  (opt-in `FLUXIUM_RUN_MONGO_INTEGRATION=1`): persistência de membros,
  reconsulta no refresh, bloqueio de desativado, índices.
- `frontend/src/features/admin/components/member-management.tsx` — lista,
  criação, alteração de papel e desativação de membros (F1).
- `frontend/src/features/admin/services/member-service.ts` — chamadas
  `apiFetch` para os endpoints de identidade (F1).
- `frontend/src/app/admin/page.tsx` — rota da área administrativa (F1).
- `frontend/src/features/proposals/services/pending-proposals-store.ts` —
  store cliente da contagem de pendências (F3).
- `frontend/tests/e2e/admin/member-management.spec.ts` — E2E F1 (padrão
  mock-api).
- `frontend/tests/e2e/proposals/pending-badge.spec.ts` — E2E F3.

**Documentação**

- `docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md`
  — runbook de bootstrap (F2) — REQ-P1-006/AC-P1-007.
- `docs/domains/product-management/pilar-1-fechar-piloto/measurement-plan-nfr-mvp-003.md`
  — plano de medição (F6) — REQ-P1-009/AC-P1-010.
- `docs/domains/product-management/pilar-1-fechar-piloto/measurement-report-nfr-mvp-003.md`
  — relatório de medição entregue ao PO (F6) — AC-P1-010.

### 5.2 Alterados

**Backend**

- `backend/app/shared/auth/identity_schemas.py` — novos `MemberResponse` e
  `UpdateMemberRequest` (seção 1.11); schemas existentes inalterados.
- `backend/app/shared/auth/identity_repository.py` — `Protocol` e
  `MongoIdentityRepository` com `list_members_by_workspace`,
  `find_member_by_id`, `update_member`; novo índice
  `(tenant_id, workspace_ids)` em `ensure_indexes`.
- `backend/app/shared/auth/identity_service.py` — `list_members`,
  `update_member`, auditoria em `create_user`, reconsulta do documento no
  `refresh_user_oidc_token` (fail-closed), parâmetro `audit` opcional.
- `backend/app/shared/auth/identity_router.py` — rotas `GET /users` e
  `PATCH /users/{user_id}` (`admin_dependency`); injeção de `AuditService` em
  `get_identity_service()`; mapeamento de erros (403/404/409/422).
- `backend/app/features/initiatives/service.py` — bloco de transição
  automática em `create` (seção 1.7) + `InitiativeConflictError`.
- `backend/app/features/initiatives/router.py` — mapeamento de
  `InitiativeConflictError` → 409.
- `backend/scripts/create_identity_indexes.py` — novo índice de membros.

**Frontend**

- `frontend/src/components/app-shell.tsx` — badge de pendências no item "05"
  (gating `canApprove`) + item de nav "Admin" (gating ADMIN) + integração com
  o store de contagem.
- `frontend/src/lib/authorization.ts` — `MANAGE_ROLES = ["ADMIN"]` e
  `canManageMembers()` (mesmo padrão de `WRITE_ROLES`/`canWrite`).
- `frontend/src/lib/i18n.ts` — chaves novas (admin/membros, badge de
  pendências, BP expandido, filtro `proposal`, progresso de KR) em pt-BR e
  en-US.
- `frontend/src/features/proposals/components/pending-proposals.tsx` —
  contagem no cabeçalho + notificação do store após decisão.
- `frontend/src/features/initiatives/components/initiative-detail.tsx` —
  painel do Business Plan em visão expandida (seção 1.5); Canvas mantido.
- `frontend/src/features/audit/components/audit-table.tsx` — opção `proposal`
  no filtro de recursos (linha 11).
- `frontend/src/features/okrs/components/okr-management.tsx` — barra de
  progresso por KR (**somente se QO-004 confirmado**).
- `frontend/src/types/api.ts` — tipos novos (`Member`, `UpdateMemberRequest`)
  e ajuste do tipo de KR se necessário (deriva client-side não exige mudança
  de contrato).

**Não alterados** (verificação de escopo): `backend/app/main.py` (sem hook de
lifespan), repositórios de feature, schemas de propostas/OKRs/Business Plan,
`backend/app/shared/auth/auth.py` (legacy, permanece não montado),
`docker/prometheus.yml`, specs/run `mvp`.

## 6. Testes Previstos

> Padrões estabelecidos da baseline: unitários com `TestClient` + fakes
> (`backend/tests/unit/test_identity_router.py`); integração MongoDB **opt-in**
> via `FLUXIUM_RUN_MONGO_INTEGRATION=1` (`backend/tests/integration/test_identity_mongo.py:19-20`,
> mesmo gate de `test_proposal_transaction_mongo.py`); E2E Playwright com
> mock de API (`frontend/tests/e2e/`, helpers em `frontend/tests/e2e/helpers/mock-api.ts`).
> Todo código/teste novo carrega marcadores `SDD: REQ-P1-###`/`SDD: AC-P1-###`
> (mesmo padrão dos marcadores `SDD:` da baseline). Vinculação final critério
> → teste na etapa `traceability` do run.

| Critério | Teste | Tipo |
|----------|-------|------|
| AC-P1-001 (listagem isolada por workspace) | `test_identity_members.py`: listagem retorna apenas membros do workspace do principal; `workspace_id` alheio → 403 sem revelar dados; integração: persistência e isolamento em MongoDB real | unitário + integração |
| AC-P1-002 (não-ADMIN rejeitado) | `test_identity_members.py`: cada papel não-ADMIN (`PRODUCT_MANAGER`, `CONTRIBUTOR`, `VIEWER`) → 403 nas operações de F1 (padrão `require_roles`); E2E: UI Admin invisível/inacessível para não-ADMIN | unitário + e2e |
| AC-P1-003 (criação com papel válido; inválido/duplicidade rejeitados) | reutiliza cobertura de `create_user` (`test_identity_router.py`, `test_identity_service.py`) + novos: papel inexistente → 422; duplicidade → 409 (já coberto); usuário criado aparece na listagem com papel/workspace corretos; E2E formulário de criação | unitário + e2e |
| AC-P1-004 (alteração de papel auditada e aplicada) | unitário: `PATCH` de papel grava `updated_at`/`updated_by`, emite `identity.user.roles_updated`, refresh subsequente emite token com papel novo (fake repo); integração: ciclo refresh com papel alterado; E2E: alteração de papel na UI | unitário + integração + e2e |
| AC-P1-005 (desativação: perda de acesso, sem exclusão) | unitário: `active: false` persistido, sem DELETE; login bloqueado (filtro `find_user`); refresh fail-closed 401; dados/histórico preservados; integração: usuário desativado não renova; E2E: desativação na UI | unitário + integração + e2e |
| AC-P1-006 (extensão aditiva, não regressão) | suíte existente de identidade passa sem alteração: `test_identity_router.py`, `test_identity_service.py`, `test_auth.py`, `tests/integration/test_identity_mongo.py`, `test_oidc_rs256.py`; contrato de emissão/refresh inalterado (estrutura de claims) | unitário + integração |
| AC-P1-007 (runbook executável) | walkthrough manual do runbook em ambiente limpo: seed do primeiro `ADMIN` via `seed_first_admin.py`, onboard dos demais via UI F1, índices criados; evidência = relatório do walkthrough no runbook/relatório de entrega | operacional (evidência documental) |
| AC-P1-008 (badge de pendências) | unitário do store (fetch, polling, revalidação pós-decisão, gating por papel); E2E: badge no shell e na tela de propostas para ADMIN/PRODUCT_MANAGER, contagem atualizada após aprovar/rejeitar, ausente para papéis não decisores, sem vazamento entre workspaces (mock com dois workspaces) | unitário + e2e |
| AC-P1-009 (BP expandido na Detail) | E2E/componente: Detail renderiza rationale + campos 5W2H presentes, versão, link Canvas; Canvas permanece editável; conteúdo consistente com `GET /business-plan` (mock) | e2e |
| AC-P1-010 (plano + relatório de medição) | evidência operacional: plano documentado (índices, 5 cenários, ambiente produtivo) + relatório com P95 por cenário entregue ao PO; smoke local do script k6 (não substitui a medição produtiva — decisão Q7) | operacional (evidência documental) |
| AC-P1-011 (auto-CONVERTED apenas de QUALIFIED) | unitário (`test_auto_convert.py`): Opportunity `QUALIFIED` + criação de Initiative → `CONVERTED`, histórico preservado (RN-007), evento `opportunity.converted` auditado; `NEW`/`DISCOVERY`/`REJECTED`/`CONVERTED` → estado mantido; conflito otimista → 409 sem criar Initiative; transição manual continua disponível; integração: persistência do estado + auditoria | unitário + integração |
| AC-P1-012 (filtro `proposal` na auditoria) | unitário/componente: select de recursos inclui `proposal`; filtragem envia `resource=proposal` ao backend; eventos `proposal.approved/rejected` exibidos (mock); backend já suporta (verificado — sem teste backend novo) | unitário (frontend) |
| AC-P1-013 (progresso de KR — condicional) | **Somente se QO-004 confirmado**: componente do KR com barra `current/target` (`current_value` nulo → 0%; `target` inválido → sem barra; cap 100%); caso contrário, não aplicação registrada na rastreabilidade | unitário (frontend), condicional |

**Cobertura de não regressão transversal**: a suíte unitária existente do
backend e os E2E da baseline (`flow-01`..`flow-10`, `overview.spec.ts`,
`login.spec.ts`) devem permanecer verdes ao final de cada passo da ordem de
implementação (seção 7).

## 7. Ordem de Implementação

> Passos ordenados com critério de verificação por passo. Cada passo de UI
> começa com a consulta a `node_modules/next/dist/docs/` (R-15). Nenhum passo
> cria requisitos nem altera a Specification; marcadores `SDD:` em todo código
> novo. A implementação global só inicia após `implementationPlan.approved` e
> `planValidation.approved` no run.

1. **Avaliação de segurança independente (`sdd-security`) sobre F1/F2** —
   superfície administrativa, escalação de privilégio, seed de credenciais,
   extensão aditiva de identidade (R-02/R-16; recomendação Reviewer brief §8).
   *Verifica com*: relatório de avaliação sem achado `blocking` não tratado;
   **bloqueante** para os passos 2–4 (código de F1).
2. **F1 backend** — schemas (`MemberResponse`, `UpdateMemberRequest`),
   repositório (3 métodos + índice), service (`list_members`, `update_member`,
   auditoria em `create_user`, reconsulta no refresh), rotas `GET`/`PATCH`
   com `admin_dependency`. *Verifica com*: `test_identity_members.py` verde
   (AC-P1-001..005) + suíte de identidade existente verde (AC-P1-006).
3. **F1 integração MongoDB** — `test_identity_members_mongo.py` com
   `FLUXIUM_RUN_MONGO_INTEGRATION=1`. *Verifica com*: integração verde
   (persistência, refresh reconsultado, desativado bloqueado, índice criado).
4. **F1 frontend** — `features/admin/`, rota `/admin`, item de nav com gating
   `canManageMembers`, i18n. *Verifica com*: `member-management.spec.ts` verde
   (AC-P1-001..003 na UI) + build/lint do frontend sem erro.
5. **Micro-ajuste #6 backend** — bloco de transição automática em
   `InitiativeService.create` + `InitiativeConflictError` + mapeamento 409 no
   router + evento `opportunity.converted`. *Verifica com*:
   `test_auto_convert.py` verde (AC-P1-011) + testes de Initiative/Opportunity
   existentes verdes (R-01).
6. **Micro-ajuste #7 frontend** — opção `proposal` no filtro de auditoria +
   i18n. *Verifica com*: teste de componente do filtro verde (AC-P1-012).
7. **F3 frontend** — store de contagem, badge no shell (gating `canApprove`),
   contagem na tela de propostas, revalidação pós-decisão. *Verifica com*:
   `pending-badge.spec.ts` verde (AC-P1-008) + E2E baseline verdes.
8. **F5 frontend** — visão expandida do Business Plan na Detail + i18n.
   *Verifica com*: E2E da Detail verde (AC-P1-009); Canvas inalterado.
9. **F2 runbook + seed** — `seed_first_admin.py` + `runbook-bootstrap.md`.
   *Verifica com*: walkthrough do runbook em ambiente limpo documentado
   (AC-P1-007); script reutiliza `IdentityService` (sem inserção direta de
   documentos).
10. **F6 medição** — `backend/load/k6/` + `measurement-plan-nfr-mvp-003.md`.
    *Verifica com*: smoke local do k6 (script executável) + plano documentado
    (índices, 5 cenários, ambiente produtivo); **execução no ambiente
    produtivo e relatório** bloqueados por QO-002 (passo pós-QO-002, fora da
    janela de implementação deste run se o responsável ainda não estiver
    definido).
11. **F4 (condicional)** — barra de progresso de KR **somente se QO-004
    confirmado**; caso contrário, registrar a não aplicação na rastreabilidade
    (AC-P1-013). *Verifica com*: componente verde (se ativo) ou registro de
    não aplicação (se inativo).
12. **Fechamento** — suíte completa verde (unit + integração opt-in + E2E),
    `planValidation` (Etapa 3) e `traceability` pelo orquestrador/validador.
    *Verifica com*: validação do plano contra Specification e Analysis
    (`sdd/core/lifecycle.md`, Etapa 3) e matriz de rastreabilidade preenchida.

## 8. Decisões Pendentes

> Questões herdadas da Specification §18 — nenhuma bloqueia a aprovação deste
> plano; afetam execução/ativação. Devem estar resolvidas (ou explicitamente
> aceitas como bloqueio) antes da execução dos passos dependentes.

| Questão | Responsável | Status |
|---------|-------------|--------|
| **QO-001** — Piloto: data de início/fim, equipe e medição das metas (≥5 oportunidades, ≥3 Discovery) | Product Owner (`tiagoBarbano`) | `aberta` — não bloqueia desenvolvimento; bloqueia medição das metas do piloto |
| **QO-002** — Medição de NFR-MVP-003 no ambiente produtivo: responsável e definição do ambiente | Product Owner (`tiagoBarbano`) | `aberta` — bloqueia **execução** de F6 (passo 10); plano de medição elaborado sem bloqueio |
| **QO-003** — Concretização de convites por e-mail e SSO no F1 (sem SMTP ativo — E6; decisão de segurança) | Product Owner, com avaliação de segurança | `aberta` — permanece fora do escopo (specification §3.2); não bloqueia o F1 atual |
| **QO-004** — Confirmação do uso de OKRs no piloto (condição de ativação de REQ-P1-012) | Product Owner (`tiagoBarbano`) | `aberta` — bloqueia ativação de F4 (passo 11); sem confirmação, não aplicação registrada na rastreabilidade |
| **Aprovação deste plano** — gate `implementationPlan` do run | Responsável técnico (humano) | `aguardando pedido de aprovação humana` — este documento é rascunho; nenhuma aprovação foi registrada |

**Restrições que persistem nesta entrega** (não são decisões pendentes, são
limites aprovados): extensão aditiva da identidade autorizada pelo PO (Q3,
`mvp` §18.1.6) sem alteração de claims existentes (REQ-P1-005); `RN-001..007`
permanecem válidas; `NFR-MVP-001..010` permanecem válidos (aplicam-se
especialmente NFR-MVP-001 isolamento, NFR-MVP-002 auditoria, NFR-MVP-003 alvo
de validação, NFR-MVP-005 segredos fora do frontend, NFR-MVP-007
CorrelationId, NFR-MVP-010 testes de autorização/isolamento); limite de
propagação de papéis via tokens tratado na seção 2.4 (reconsulta no refresh +
limite de TTL documentado); F7, e-mail e first-run/auto-registro fora do
escopo (specification §3.2).

---

## Registro de governança desta etapa

- Este plano **não registra gates nem aprovações** e **não altera** o run
  `pilar-1-fechar-piloto` (a vinculação do artefato `implementationPlan` e a
  transição de etapa cabem ao orquestrador).
- A Specification e a Analysis são os artefatos normativos vinculados; este
  plano não as duplica nem as substitui e não cria requisitos.
- Ao concluir, a etapa `implementationPlan` **aguarda pedido de aprovação
  humana** (`control.py request pilar-1-fechar-piloto implementationPlan`,
  acionado pelo orquestrador); somente uma confirmação humana permite marcar
  `approved`. A aprovação do plano não substitui a aprovação da validação
  (`planValidation`) nem autoriza implementar (`sdd/core/lifecycle.md`,
  Etapa 2).

## Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | Criação do rascunho do plano técnico a partir da Specification aprovada (`REQ-P1-001..012`, `AC-P1-001..013`, `RN-P1-001`, `QO-001..004`) e da Analysis aprovada (mapa de impactos, 9 riscos, alternativas §6); decisões técnicas: reuso do campo `active` + reconsulta no refresh (propagação de papel/desativação), polling do endpoint existente para F3, deriva client-side para F4, k6 para F6 com scripts de índice no deploy; avaliação `sdd-security` posicionada como passo bloqueante pré-F1; nenhum gate criado | sdd-implementation (agente) via sessão orquestradora |