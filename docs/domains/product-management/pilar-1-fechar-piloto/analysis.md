# Analysis — Pilar 1 — Fechar o piloto

> **Domínio:** `product-management` • **Feature:** `pilar-1-fechar-piloto`
>
> **Specification:** `docs/domains/product-management/pilar-1-fechar-piloto/specification.md`
> (gate `specification` aprovado em 2026-12-22 por `tiagoBarbano`)
>
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json`
>
> **Status:** rascunho
>
> A Analysis mapeia a specification aprovada contra o sistema existente.
> Não duplica, não altera e não cria requisitos. Fatos observados (com
> evidência verificável em código/testes/documentação) estão separados das
> interpretações (seção 8). Nenhuma arquitetura é escolhida nesta etapa;
> alternativas relevantes ficam para a etapa `implementationPlan`.

---

## 1. Referência à Specification

Critérios e requisitos aprovados mapeados por esta análise:

- **Requisitos:** `REQ-P1-001..REQ-P1-012`, `RN-P1-001` (specification §6, §8).
- **Critérios de aceite:** `AC-P1-001..AC-P1-013` (specification §14).
- **NFRs referenciados (herdados, sem novos):** `NFR-MVP-001` (isolamento),
  `NFR-MVP-002` (auditoria), `NFR-MVP-003` (P95 ≤ 500 ms, alvo de validação),
  `NFR-MVP-005` (segredos fora do frontend), `NFR-MVP-007` (CorrelationId),
  `NFR-MVP-010` (testes de autorização/isolamento).
- **RN herdadas:** `RN-001` (aprovação humana de propostas — base do F3),
  `RN-007` (conversão não apaga histórico — base do REQ-P1-010).
- **Questões em aberto:** `QO-001..QO-004` (specification §18) — ver seção 7.
- **Baseline:** specification `mvp` (§18.1.6 contrato de identidade, §18.1.5
  arquivamento), implementation-plan `mvp` (§15 item 2 e §18.5 — pendência
  Business Plan Canvas vs Detail, resolvida pelo PO a favor da visão expandida)
  e revisão independente `mvp` (achados #5, #6, #7).

## 2. Mapa de Impactos

> Critério aprovado -> áreas, componentes, contratos e integrações afetados.
> Tipos: `novo`, `alterado`, `operacional`, `documental`.

| Critério | Área/Componente afetado | Tipo de impacto |
|----------|-------------------------|-----------------|
| AC-P1-001 | Backend: superfície de identidade (`backend/app/shared/auth/identity_router.py`, `identity_service.py`, `identity_schemas.py`, `identity_repository.py`) — nova operação de listagem de membros; Frontend: nova área de administração (não existe feature/route admin — `frontend/src/features/`, `frontend/src/app/`) | novo (extensão aditiva da superfície de identidade) |
| AC-P1-002 | Backend: autorização das novas operações (`require_roles`, padrão de `backend/app/shared/auth/authorization.py`); Frontend: gating de UI por papel (`frontend/src/lib/authorization.ts`) | novo (restrição ADMIN) |
| AC-P1-003 | Backend: criação de usuário (`identity_service.create_user`, já existente e restrita a ADMIN) + validações de papel duplicado; Frontend: formulário de criação | alterado (exposição via UI Admin; rejeições de papel inválido/duplicidade) |
| AC-P1-004 | Backend: alteração de papel (nova operação) + auditoria (`AuditService`, padrão de `backend/app/features/initiatives/service.py:90-98`); efeito em tokens emitidos (restrição — ver seção 4) | novo + alterado |
| AC-P1-005 | Backend: desativação (nova operação sobre campo `active` já persistido em `identity_service.py:67`; cheque de `active` na emissão de token — hoje ausente); dados/histórico preservados (sem DELETE — padrão `mvp` §18.1.5) | alterado |
| AC-P1-006 | Backend: contrato de identidade (`mvp` §18.1.6): claims `roles`, `workspace_ids`, fallback `FLUXIUM_DEFAULT_WORKSPACE_ID` (`settings.py:26`, `identity_service.py:281-285`) devem permanecer inalterados; fluxos de emissão/refresh (`identity_router.py:110-141`) sem alteração de contrato | novo (aditivo) + verificação de não regressão |
| AC-P1-007 | Documentação: runbook de bootstrap (não existe hoje — `find docs -iname "*runbook*" -o -iname "*bootstrap*"` vazio); seed do primeiro ADMIN via `IdentityService` | documental/operacional |
| AC-P1-008 | Backend: reuso de `GET /proposals?status=PENDING` (`backend/app/features/proposals/router.py:50-69`); Frontend: badge no shell (`frontend/src/components/app-shell.tsx`, item de nav "05" → `/proposals`, linha 60) e na tela de propostas (`frontend/src/features/proposals/components/pending-proposals.tsx`); visibilidade restrita a ADMIN/PRODUCT_MANAGER (DERIVED de RN-001) | novo (sem infraestrutura nova de notificação — specification §6 F3) |
| AC-P1-009 | Frontend: Initiative Detail (`frontend/src/features/initiatives/components/initiative-detail.tsx`, painel de resumo do BP já existente nas linhas 302-328) — visão expandida em adição ao Canvas (`/initiatives/[initiativeId]/canvas`, `initiative-canvas.tsx`); Backend: API existente `GET /initiatives/{id}/business-plan` (`business_plans/router.py:34-49`, já auditada — revisão `mvp` achado #2 corrigido) | alterado (aditivo; Canvas mantido) |
| AC-P1-010 | Operação: índices via `backend/scripts/create_feature_indexes.py` e `create_identity_indexes.py` (não chamados no startup — `backend/app/main.py` sem hook de lifespan); plano de medição no ambiente produtivo (QO-002); instrumentação/medición P95 (Prometheus/Grafana/Tempo existem em `docker/docker-compose.infra.yml:148-204`, mas o backend não expõe métricas — grep por `prometheus|/metrics` em `backend/` vazio) | operacional |
| AC-P1-011 | Backend: `initiatives/service.py:56-99` (`create` referencia a Opportunity sem transicionar) + máquina de estados de Opportunity (`opportunities/domain/entities.py:69-77` — somente `QUALIFIED -> CONVERTED`); atualização manual existente preservada (`opportunities/service.py:91-92`) | alterado (com conflito de máquina de estados — ver seção 7) |
| AC-P1-012 | Frontend: filtro de recursos da auditoria (`frontend/src/features/audit/components/audit-table.tsx:11` — opções apenas `readiness_assessment` e `initiative`); Backend: já aceita `resource=proposal` (parâmetro livre em `shared/audit/router.py:25`; eventos de proposta usam `resource="proposal"` — `proposals/service.py:251`) | alterado (praticamente só frontend) |
| AC-P1-013 | Frontend: tela de OKR (`frontend/src/features/okrs/components/okr-management.tsx` — exibe `target`, sem barra de progresso); Backend: `KeyResultResponse` já expõe `target` e `current_value` (`okrs/schemas/responses.py:7-15`); condicional a QO-004 | novo (condicional) |

## 3. Comportamento Atual

> Evidências verificadas diretamente no repositório em 2026-12-22 (código,
> scripts e documentação). Fatos observados; nenhuma regra de negócio é
> inferida aqui.

### 3.1 Superfície de identidade (F1, F2)

- A API de identidade expõe apenas operações de escrita/emissão:
  `POST /identity/users` (restrito a ADMIN via `admin_dependency`,
  `identity_router.py:50-64`), `POST /identity/consumers`, rotação de
  credenciais, emissão/refresh de token de usuário/consumer e OIDC
  (`identity_router.py:67-244`). **Não há** listagem de usuários, alteração
  de papel nem desativação (confirma o achado E4 do brief).
- `create_user` persiste `active: True` no documento do usuário
  (`identity_service.py:59-68`) e valida que `workspace_ids` seja subconjunto
  dos workspaces do principal (`identity_service.py:287-290`
  `_validate_workspaces`); duplicidade de username por tenant gera `409`
  (`identity_router.py:59-62`, índice único em `identity_repository.py:55-59`).
- `UserResponse` (`identity_schemas.py:16-22`) **não expõe** `active`,
  `updated_at` nem autor da alteração; `CreateUserRequest`
  (`identity_schemas.py:9-13`) aceita `username`, `password` (mín. 12),
  `roles` e `workspace_ids`.
- `issue_user_token` (`identity_service.py:170-190`) valida credenciais **sem
  checar o campo `active`** — hoje não existe bloqueio de acesso para usuário
  "desativado".
- Refresh de token reemite a partir dos claims **armazenados no próprio
  refresh token** (`identity_service.py:201-231`, `233-261`): o documento de
  refresh guarda snapshot de `roles`/`workspace_ids` no momento da emissão
  (linhas 246-249). Alterações de papel não retroagem a tokens já emitidos.
- Autorização: `require_roles` retorna 403 sem revelar dados
  (`authorization.py:10-18`); Bearer obrigatório em todas as rotas de feature
  (`security.py:106-111`); papel inválido no token produz 401
  (`security.py:59-60`); `can_approve_ai_proposal` = ADMIN + PRODUCT_MANAGER
  (`authorization.py:32`).
- Auditoria: `AuditService` existe e é injetado por feature (ex.:
  `initiatives/service.py:90-98` evento `initiative.created`;
  `proposals/service.py:245-252` eventos `proposal.approved/rejected` com
  `resource="proposal"`); índice de auditoria por
  `(tenant_id, workspace_id, resource, resource_id)`
  (`shared/audit/repository.py:53`).
- Frontend: **não existe** feature de administração — `frontend/src/features/`
  contém `audit, auth, business-plans, business-problems, discovery, evidence,
  hypotheses, initiatives, okrs, opportunities, overview, products, proposals,
  readiness, workspace, workspaces` e `frontend/src/app/` contém `audit,
  initiatives, login, proposals, readiness, workspace` (confirma E5). A sessão
  do usuário guarda `roles` decodificadas do JWT em `sessionStorage`
  (`frontend/src/features/auth/services/auth-service.ts:7-9`); gating por
  papel já existe em `frontend/src/lib/authorization.ts` (`canWrite`,
  `canApprove`).
- Testes de identidade existentes: `backend/tests/unit/test_identity_router.py`
  (6 testes), `test_identity_service.py` (5), `test_auth.py`; integração
  `backend/tests/integration/test_identity_mongo.py`, `test_oidc_rs256.py` —
  padrão estabelecido para os testes de autorização/isolamento exigidos por
  NFR-MVP-010.
- Não há runbook/bootstrap documentado no workspace (`find docs -iname
  "*runbook*" -o -iname "*bootstrap*"` não retorna arquivos).

### 3.2 Propostas e notificações (F3)

- `GET /proposals` aceita filtro `status` (`PENDING|APPROVED|REJECTED`) e
  devolve propostas filtradas por workspaces do principal
  (`proposals/router.py:50-69`; isolamento via `_get_initiative`/
  `list_by_status` — `proposals/service.py:99-129`). `ProposalStatus` é
  `PENDING/APPROVED/REJECTED` (`proposals/domain/enums.py:4-6`).
- **Não há módulo de notificações no backend** (`backend/app/features/` não
  contém `notifications` — confirma E7) nem componente de badge/notificação no
  frontend (grep por `badge|notification` em `frontend/src` vazio).
- O shell da aplicação é `frontend/src/components/app-shell.tsx`; o item de
  navegação "05" aponta para `/proposals` (linha 60). A tela de propostas
  (`pending-proposals.tsx`) já oferece filtro por status incluindo `PENDING`
  (linha 147) e ações de aprovar/rejeitar (linhas 184-230).
- O dashboard de overview **já consome** a contagem de pendências:
  `listPendingProposals()` (`frontend/src/features/overview/components/
  overview-dashboard.tsx:47`; `frontend/src/features/readiness/services/
  readiness-service.ts:24` → `GET /proposals?status=PENDING`) — o caminho de
  dados para o badge existe sem infraestrutura nova.
- O módulo `backend/app/shared/auth/auth.py` (SMTP, confirmação de e-mail) é
  **legacy e propositalmente não montado** — cabeçalho: "must not be imported
  by new code" (`auth.py:1-6`); confirma E6 (sem infraestrutura de e-mail
  para F3-C2).

### 3.3 Business Plan (F5)

- Backend: `GET /initiatives/{initiative_id}/business-plan` e `PATCH`
  (`business_plans/router.py:34-76`), com `AuditService` injetado
  (linhas 28-31; eventos `business_plan.created/updated` — correção do achado
  #2 da revisão independente, run `mvp` §8).
- Frontend: a Initiative Detail **já apresenta um resumo do Business Plan** —
  `initiative-detail.tsx:302-328` (rationale, contagem de campos 5W2H
  preenchidos, versão, registro por chave 5W2H e link para o Canvas). O Canvas
  (edição) vive em `/initiatives/[initiativeId]/canvas`
  (`initiative-canvas.tsx`). Chaves 5W2H: `what/why/where/when/who/how/
  how_much` (`initiative-detail.tsx:34-42`). A visão expandida (REQ-P1-008)
  é, portanto, aditiva sobre este painel existente.

### 3.4 Key Results (F4, condicional)

- `KeyResult` possui `target` e `current_value`; a API já devolve ambos
  (`okrs/schemas/responses.py:7-15`); atualização de `current_value` existe na
  API (`okrs/service.py:135-136`) e no formulário
  (`frontend/src/features/okrs/components/okr-management.tsx`, campos
  `target`/`current_value` nas linhas 360-390).
- A tela de OKR exibe o `target` (linha 239) mas **não apresenta progresso
  (barra current/target)** — confirma a correção de premissa do brief (E8):
  a lacuna é de visualização/agregação, não de atualização.
- Regra de ciclo: 1 ciclo explícito por Product (`okrs/service.py:64-72`).

### 3.5 Transição automática de Opportunity (micro-ajuste #6)

- `InitiativeService.create` (`initiatives/service.py:56-99`) referencia a
  Opportunity (`find_by_id`, linha 64), valida workspace
  (`_validate_opportunity`, linhas 240-245 — **não valida o estado da
  Opportunity**) e insere a Initiative com evento `initiative.created`; **não
  altera o estado da Opportunity** (confirma revisão `mvp` achado #6).
- Máquina de estados de Opportunity (`opportunities/domain/entities.py:69-77`):
  `NEW -> DISCOVERY`; `DISCOVERY -> QUALIFIED | REJECTED`; `QUALIFIED ->
  CONVERTED`; `REJECTED`/`CONVERTED` terminais. **`CONVERTED` só é alcançável
  a partir de `QUALIFIED`.**
- Atualização manual de estado permanece via `PATCH`
  (`opportunities/service.py:91-92` `opportunity.transition_to(request.status)`).
- A criação de Initiative é `POST /opportunities/{opportunity_id}/initiatives`
  (`initiatives/router.py:43`), papéis ADMIN/PRODUCT_MANAGER/CONTRIBUTOR
  (linha 23).

### 3.6 Filtro de auditoria (micro-ajuste #7)

- O select de recursos da tela de auditoria oferece apenas "todos os recursos",
  `readiness_assessment` e `initiative`
  (`frontend/src/features/audit/components/audit-table.tsx:11` — confirma
  revisão `mvp` achado #7).
- O backend já suporta o filtro: `GET /audit-events` aceita `resource` como
  string livre (`shared/audit/router.py:25`) e os eventos de decisão de
  proposta gravam `resource="proposal"` (`proposals/service.py:250-252`). O
  repositório filtra por `resource` e possui índice composto com `resource`
  (`shared/audit/repository.py:25-26,53`). A mudança é essencialmente de
  frontend (+ i18n).

### 3.7 Índices, métricas e observabilidade (F6)

- Todos os repositórios definem `ensure_indexes`, mas **nenhum hook de
  startup os executa** (`backend/app/main.py` sem lifespan; grep por
  `ensure_indexes` fora das definições não retorna chamadas em `app/`) —
  confirma revisão `mvp` achado #5 (adiado, scripts a executar no deploy).
- Scripts existentes: `backend/scripts/create_feature_indexes.py` (12
  repositórios de feature + auditoria) e
  `backend/scripts/create_identity_indexes.py` (índices únicos de
  username/consumer/client_id + TTL de refresh token).
- Observabilidade: `docker/docker-compose.infra.yml` sobe Prometheus
  (linhas 148-162), Grafana (164-183) e Tempo (185-204); **o backend não
  expõe endpoint de métricas nem instrumentação Prometheus** (grep por
  `prometheus|/metrics|histogram` em `backend/` vazio) e `docker/prometheus.yml`
  não tem target para o backend Fluxium (apenas serviços legados de outro
  projeto: `decision-service`, `simulate-service`, `Admin-core`).
- CorrelationId/TraceId: middleware de request context registrado
  (`main.py:41`, `shared/observability/request_context.py`) e propagado à
  auditoria (`shared/audit/service.py:36-54`) — base para medição via logs
  (alternativa F-2 do brief). Endpoint `/health` existe (`main.py:60-62`).
- Não há ferramenta de carga no repositório (nenhum k6/locust referenciado).

## 4. Impactos Técnicos, Dependências e Restrições

- **Extensão aditiva do contrato de identidade (REQ-P1-005):** as novas
  operações não podem alterar claims existentes (`roles`, `workspace_ids`,
  fallback `FLUXIUM_DEFAULT_WORKSPACE_ID` — `settings.py:26`,
  `identity_service.py:281-285`) nem os fluxos de emissão/refresh
  (`identity_router.py:110-141`). A decisão do PO (Q3, brief §9) autoriza a
  extensão; a verificação de não regressão (AC-P1-006) recai sobre os testes
  de identidade existentes (`test_identity_router.py`, `test_identity_service.py`,
  integração OIDC).
- **Desativação e emissão de token (REQ-P1-004/AC-P1-005):** o campo `active`
  já é persistido (`identity_service.py:67`) mas não é checado na emissão
  (`identity_service.py:170-190`). Implementar a perda de acesso exige um
  cheque aditivo nesse caminho — sem alterar a estrutura de claims
  (RESTRIÇÃO de REQ-P1-005).
- **Propagação de alteração de papel (REQ-P1-003/AC-P1-004):** access tokens
  continuam válidos até expirar (JWT stateless — NFR-MVP-006) e refresh tokens
  carregam snapshot de `roles`/`workspace_ids` emitido no momento
  (`identity_service.py:243-255`). "Passa a valer para as operações
  subsequentes" tem, portanto, limite técnico: efeitos dependem do TTL de
  access/refresh token. O implementation plan deve decidir como tratar
  (revogação de refresh tokens, reconsulta do documento na emissão, ou
  documentação do limite) — **não é decisão desta etapa**.
- **Auditabilidade das operações de gestão (NFR-MVP-002):** o padrão existe
  (`AuditService` com actor/versões/correlation — `initiatives/service.py`,
  `proposals/service.py:245-252`); as operações de F1 devem emiti eventos
  equivalentes. O índice de auditoria já cobre filtro por recurso
  (`shared/audit/repository.py:53`).
- **RN-001..007 permanecem válidas** (specification §8): o F3 não altera o
  fluxo de aprovação (apenas expõe contagem); o REQ-P1-010 não apaga histórico
  (RN-007); nenhuma regra do MVP é reescrita.
- **Segurança (F1):** risco de escalação de privilégio na atribuição/alteração
  de papéis (specification §17). Mitigações já confirmadas: extensão aditiva
  (Q3), testes de autorização/isolamento no padrão do backend (NFR-MVP-010),
  avaliação `sdd-security` antes da implementação (recomendação do Reviewer do
  brief §8 e `sdd/docs/ai/instructions.md`).
- **F3 sem infraestrutura nova:** a specification (§6, REQ-P1-007) veda
  criar infraestrutura de notificação; o caminho de dados existente
  (`GET /proposals?status=PENDING`, já consumido pelo overview) é o único
  suporte aprovado. Visibilidade restrita a ADMIN/PRODUCT_MANAGER é DERIVED de
  RN-001 e `mvp` §12 — o gating de papel no cliente já existe
  (`lib/authorization.ts:canApprove`), mas a garantia efetiva é a API (o
  endpoint de leitura é aberto a todos os papéis autenticados —
  `proposals/router.py:20`; a restrição do badge é de apresentação).
- **F3-C2 (e-mail) indisponível:** sem SMTP ativo (`auth.py` legacy não
  montado — E6); fora do escopo aprovado (brief §10).
- **F5 depende de conteúdo existente:** a API e o painel-resumo já existem
  (§3.3); o trabalho é de apresentação (visão expandida) mantendo versionamento
  e auditoria (REQ-MVP-012; eventos já corrigidos na revisão `mvp` §8).
- **F6 depende de ambiente produtivo definido (QO-002):** a decisão do PO (Q7)
  exige medição **sempre no ambiente produtivo**; hoje o repositório só define
  infra local (`docker/docker-compose.infra.yml`) e não há definição de
  ambiente produtivo no workspace. O pré-requisito operacional (índices) tem
  scripts prontos (§3.7).
- **NFR-MVP-007** aplica-se às novas operações (CorrelationId já propagado).
- **Frontend Next.js:** o `frontend/AGENTS.md` alerta para breaking changes
  nesta versão do Next.js — qualquer implementação de UI desta entrega deve
  consultar `node_modules/next/dist/docs/` antes de escrever código (restrição
  de processo, registrada para o plano).

## 5. Riscos

| Risco | Evidência | Severidade |
|-------|-----------|------------|
| Conflito entre RN-P1-001 (transição automática para `CONVERTED` na criação de Initiative) e a máquina de estados atual (somente `QUALIFIED -> CONVERTED`; Initiative pode ser criada de Opportunity em `NEW`/`DISCOVERY`) — ver seção 7 | `opportunities/domain/entities.py:69-77`; `initiatives/service.py:56-99,240-245`; specification §6 RN-P1-001 | alta (bloqueia a definição correta do micro-ajuste #6) |
| Escalação de privilégio / atribuição indevida de papel na superfície administrativa de F1 | specification §17; `identity_router.py:50-64` (única operação administrativa existente é criação) | media (mitigação: testes de autorização/isolamento + avaliação `sdd-security` antes da implementação) |
| Alteração de papel não retroagir a tokens emitidos (access válido até expirar; refresh com snapshot de roles) | `identity_service.py:201-231,243-255`; NFR-MVP-006 (API stateless) | media (limite técnico a documentar/tratar no plano) |
| Medição de F6 sem ambiente produtivo definido não pode ser executada como evidência | specification §18 QO-002; decisão PO Q7 (brief §9); infra atual apenas local (`docker/docker-compose.infra.yml`) | media (bloqueia execução, não o planejamento) |
| Backend sem instrumentação de métricas: P95 via Prometheus exigiria instrumentação nova (decisão de plano) ou medição externa | grep `prometheus|/metrics` em `backend/` vazio; `docker/prometheus.yml` sem target Fluxium | baixa/media (alternativas na seção 6) |
| F4 condicional sem confirmação (QO-004): construir visualização não usada | specification §6 REQ-P1-012, §17 | baixa (ativação somente via QO-004) |
| Ruído de notificação (F3) | specification §17; mitigação: contagem limitada a `PENDING` não resolvidas e restrita a decisores | baixa |
| Regressão nos fluxos de autenticação/identidade pela extensão aditiva | specification AC-P1-006; testes existentes em `backend/tests/unit/test_identity_*.py`, `tests/integration/test_identity_mongo.py`, `test_oidc_rs256.py` | baixa (cobertura de não regressão já existe como base) |
| Piloto sem data/equipe (QO-001): metas do piloto não mensuráveis mesmo com a entrega pronta | specification §18 QO-001 | baixa (não bloqueia desenvolvimento) |

## 6. Alternativas Técnicas Relevantes

> A serem avaliadas na etapa `implementationPlan` — **nenhuma arquitetura é
> escolhida nesta análise**.

- **F3 — atualização da contagem:** polling periódico do endpoint existente
  (`GET /proposals?status=PENDING`) vs. SSE/WebSocket. Restrição da
  specification: nenhuma infraestrutura nova de notificação é criada (REQ-P1-007)
  — SSE/WebSocket tenderiam a contrariar essa restrição e adicionariam estado
  de conexão; o plano deve avaliar dentro desse limite (incl. frequência e
  gatilhos de revalidação após decisões).
- **F3 — ponto de exibição do badge:** nav do shell (`app-shell.tsx`) vs.
  apenas tela de propostas vs. ambos (a specification exige "no shell da
  aplicação e na tela de propostas" — AC-P1-008); mecanismo de compartilhamento
  do dado entre componentes (o overview já faz fetch próprio — não há store
  global de propostas hoje).
- **F1 — modelagem da situação do membro:** reaproveitar o campo `active` já
  persistido (`identity_service.py:67`) vs. modelo explícito de situação; e
  onde aplicar o bloqueio de acesso (emissão de token vs. verificação por
  request) — ambos dentro da restrição de extensão aditiva de claims.
- **F1 — propagação de papéis:** revogação de refresh tokens na alteração de
  papel vs. reconsulta do documento de usuário na emissão/refresh vs.aceitar o
  limite do TTL e documentá-lo (ver seção 4).
- **F4 — origem do progresso:** deriva client-side a partir de `target`/
  `current_value` já presentes na resposta (`okrs/schemas/responses.py:7-15`)
  vs. endpoint dedicado de agregação. Dado de que a API já expõe os dois
  valores, o plano deve weighs trade-offs de Complexidade vs. consistência.
- **F6 — medição de P95:** (a) ferramenta de carga externa (k6/locust) com
  cenários documentados; (b) instrumentar o backend com métricas Prometheus e
  usar a infra Prometheus/Grafana já presente no compose (exige target novo em
  `docker/prometheus.yml` e instrumentação — hoje inexistente); (c) medição via
  logs/CorrelationId (alternativa F-2 do brief, menor rigor). A decisão do PO
  fixa o ambiente (produtivo) mas não o instrumento.
- **F6 — índices:** executar os scripts existentes como parte do deploy
  (recomendação da revisão `mvp` §8, item #5) vs. adicionar hook de startup
  (`main.py` hoje não tem lifespan) — a revisão já tratou como risco aceito
  via deploy; o plano pode reavaliar.
- **F2 — localização e formato do runbook:** docs do workspace vs. diretório
  da feature; conteúdo (seed do primeiro ADMIN via `IdentityService` +
  onboard via F1).

## 7. Lacunas, Conflitos e Decisões Pendentes

> Questões registradas conforme `sdd/core/lifecycle.md` (Etapa 1). A
> specification só é atualizada após decisão do responsável funcional e nova
> aprovação; esta análise não introduz requisitos para resolver lacunas.

| Questão | Quem resolve | Bloqueia |
|---------|--------------|----------|
| ~~**Conflito RN-P1-001 × máquina de estados:**~~ **RESOLVIDO em 2026-12-22** — o PO (`tiagoBarbano`) escolheu a opção "transicionar somente quando permitido": o auto-`CONVERTED` ocorre apenas quando a Opportunity está `QUALIFIED`; nos demais estados o estado atual é mantido. Specification clarificada (REQ-P1-010, RN-P1-001, AC-P1-011, §15.2, §11) e aguardando reaprovação do gate `specification` | Product Owner (`tiagoBarbano`) | *(resolvido — não bloqueia mais)* |
| **QO-001** — Piloto: data de início/fim, equipe e medição das metas (≥5 oportunidades, ≥3 Discovery) | Product Owner (`tiagoBarbano`) | não bloqueia desenvolvimento; bloqueia medição das metas do piloto |
| **QO-002** — Medição de NFR-MVP-003 no ambiente produtivo: responsável e definição do ambiente produtivo | Product Owner (`tiagoBarbano`) | execução de F6 (`AC-P1-010`); o plano de medição pode ser elaborado, a execução não |
| **QO-003** — Concretização de convites por e-mail e SSO no F1 (sem SMTP ativo — E6; decisão de segurança) | Product Owner, com avaliação de segurança | permanece fora do escopo (seção 3.2 da specification); não bloqueia o F1 atual |
| **QO-004** — Confirmação do uso de OKRs no piloto (condição de ativação do REQ-P1-012/AC-P1-013) | Product Owner (`tiagoBarbano`) | ativação do F4; sem confirmação, o requisito não é ativado e a não aplicação é registrada na rastreabilidade |

**Nenhuma questão desta tabela impede o início do planejamento** (o conflito
da primeira linha foi **resolvido em 2026-12-22** por decisão do PO — opção
"transicionar somente quando permitido" — com clarification da specification
aguardando reaprovação; as demais questões QO afetam execução/ativação, não o
escopo aprovado).

## 8. Interpretações (separadas dos fatos)

> Inferências e leituras do analista — não confirmadas por evidência direta
> de decisão humana ou requisito.

- A mudança de REQ-P1-011 é "praticamente só frontend" porque o backend já
  aceita `resource` livre e grava `resource="proposal"` nos eventos (§3.6) —
  leitura do código; a specification não quantifica mudanças de backend.
- O badge do F3 pode reutilizar o caminho de dados do overview
  (`listPendingProposals`) sem infraestrutura nova — inferência técnica a
  partir do código existente (§3.2); a validação de latência/carga fica para
  o plano.
- A visão expandida do F5 é interpretada como extensão do painel-resumo já
  existente na Detail (§3.3), mantendo o Canvas — leitura derivada de
  REQ-P1-008 ("em adição ao Canvas existente") e do estado atual do código.
- O limite de propagação de papéis via tokens (seção 4) é uma leitura
  técnica do código atual; a specification não define TTL nem mecanismo de
  revogação — eventual tratamento é decisão de plano.
- Que a avaliação `sdd-security` antes da implementação de F1/F2 seja
  recomendada (não obrigatória nesta etapa) — derivei de `sdd/docs/ai/
  instructions.md` e da ressalva do Reviewer do brief (§8); a obrigatoriedade
  é do processo, não desta análise.
- A inexistência de runbook no workspace (§3.1) foi verificada por busca de
  nomes; não foi feito inventário semântico completo da documentação.

---

## Registro de governança desta etapa

- Esta análise **não registra gates nem aprovações** e não altera o run
  `pilar-1-fechar-piloto` (a vinculação do artefato e a transição de etapa
  cabem ao orquestrador).
- Ao concluir, a etapa `analysis` **aguarda pedido de aprovação humana**
  (`control.py request pilar-1-fechar-piloto analysis`); somente uma
  confirmação humana permite marcar `approved`.

## Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | Criação da análise (rascunho) a partir da specification aprovada (`AC-P1-001..013`, `REQ-P1-001..012`, `RN-P1-001`, `QO-001..004`), da baseline `mvp` e da verificação direta do código (backend/frontend/scripts); conflito RN-P1-001 × máquina de estados de Opportunity registrado; nenhum gate criado | sdd-analysis (agente) via sessão orquestradora |
| 2026-12-22 | Conflito RN-P1-001 × máquina de estados registrado como RESOLVIDO na §7 conforme decisão do PO (opção "transicionar somente quando permitido"); specification clarificada em paralelo | tiagoBarbano (PO) via conversa, registrado pelo orquestrador |