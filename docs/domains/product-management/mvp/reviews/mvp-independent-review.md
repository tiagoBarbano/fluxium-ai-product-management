# Independent Review — `mvp`

> **Domínio:** `product-management` • **Feature:** `mvp`
> **Run SDD:** `docs/plan/sdd-runs/mvp.json`
> **Entradas recebidas:** specification, diff, testes e standards relevantes,
> sem o histórico ou as conclusões do implementador.
>
> Revisão independente da etapa `codeReview`. Nenhum código de produção foi
> alterado e nenhum commit foi criado durante esta revisão. Este relatório não
> aprova o PR.

---

## 0. Limitações do Contexto

- A revisão foi conduzida em sessão nova, sem o histórico da conversa de
  implementação; a specification, o diff (`git diff c2557fd..HEAD`), o código
  (`backend/app/`, `frontend/src/`), os testes (`backend/tests/`,
  `frontend/tests/`) e os standards foram lidos diretamente nas fontes. As
  conclusões do implementador (traceability.md, testing-evidence.md, plano
  §19) foram tratadas como alegações a verificar, não como evidência.
- **Suíte unitária backend reexecutada nesta revisão:** 193 passed
  (`cd backend && uv run python -m pytest tests/unit tests/test_health.py -q`,
  ~1,5 s) — confere com o número registrado no run.
- **Suítes de integração e E2E não foram reexecutadas nesta revisão** (exigem
  infra Docker com Mongo replica set + Redis e servidor de dev do frontend).
  A verificação delas se limitou à leitura dos specs/código de teste, ao
  artefato `frontend/test-results/.last-run.json` (`status: passed`) e ao
  mapeamento em `testing-evidence.md`. Confiança: média-alta (evidência
  indireta, mas com specs lidos e íntegros).
- A fidelidade do mock E2E (`frontend/tests/e2e/helpers/mock-api.ts`) em
  relação ao backend real foi verificada apenas por amostragem (fluxos 7, 8 e
  9); `testing-evidence.md` §6 já registra essa limitação.

## 1. Diagnóstico Geral

A implementação cobre o escopo aprovado da specification consolidada
(`REQ-MVP-001..012`, `AC-MVP-001..012`, `NFR-MVP-001..010`, `RN-001..007`),
com backend FastAPI em camadas (router → service → repository → domain),
frontend Next.js feature-first e worker de jobs Redis para o caminho de IA.

Verificações independentes dos pontos críticos:

- **Isolamento por tenant/workspace (REQ-MVP-001/NFR-MVP-001):** todas as
  consultas de repositório filtram por `tenant_id`; os services validam
  `workspace_id ∈ principal.workspace_ids` (ex.:
  `backend/app/features/products/service.py:91-94`,
  `backend/app/features/initiatives/service.py:254-257`,
  `backend/app/features/readiness/service.py:144-147`,
  `backend/app/shared/audit/router.py:31-32`). Autorização por papel via
  `require_roles` (`backend/app/shared/auth/authorization.py:10-18`); Bearer
  obrigatório em todas as rotas de feature (`security.py:106-111`).
- **RN-001 (IA não muta sem aprovação humana):** o conteúdo mutável por
  proposta é restrito a `MUTABLE_INITIATIVE_FIELDS`, que **exclui `status`**
  (`backend/app/features/proposals/domain/entities.py:36-43`); o schema rejeita
  campos fora da lista
  (`backend/app/features/proposals/schemas/requests.py:18-24`); aprovação/rejeição
  restritas a `ADMIN`/`PRODUCT_MANAGER`
  (`backend/app/features/proposals/router.py:21,113-142`); rejeição exige
  motivo e não toca a Initiative (`proposals/service.py:154-164`); decisões
  auditadas (`proposals/service.py:196-210`). Testes unitários
  (`tests/unit/features/proposals/test_service.py`, `test_router.py`) e E2E
  fluxos 7/8 confirmam o comportamento.
- **RN-004 (assessments imutáveis):** `ReadinessAssessment` é
  `@dataclass(frozen=True)` (`readiness/domain/entities.py:92`); o
  repositório possui apenas `insert` — não há update/delete
  (`readiness/repository.py:10-17`); nova avaliação cria novo registro com
  snapshot do contexto avaliado (`readiness/service.py:86-104`).
- **Versionamento otimístico:** `expected_version` + `replace` condicional em
  products (`products/service.py:67-68`), initiatives
  (`initiatives/service.py:136-137,166-167`), opportunities
  (`opportunities/service.py:94-95`), business plans
  (`business_plans/service.py:49-50`) e propostas
  (`proposals/service.py:191-194`); conflito retorna 409.
- **Máquina de estados da Initiative:** `ALLOWED_TRANSITIONS` espelha
  `DRAFT -> DISCOVERY -> READY_FOR_PRIORITIZATION -> PRIORITIZED ->
  READY_FOR_DELIVERY | CANCELLED` (spec §11;
  `initiatives/domain/entities.py:64-73`); mudança de status só via endpoint de
  transição (`entities.py:159-160` impede status no `update`); gate de
  readiness ≥ score mínimo configurável antes de `READY_FOR_DELIVERY`
  (`initiatives/service.py:160-191`, `settings.py:36`).
- **Falha de IA (REQ-MVP-010/NFR-MVP-004):** erros tipados
  (`AIProviderError`/`AIProviderTimeoutError`) preservam `manual_content`
  (`ai_gateway/service.py:30-39`, `providers/ollama.py:37-48`); job transiciona
  para `FAILED` com mensagem e permite retry sem perder idempotência
  (`readiness/async_service.py:166-171,190-193`); claim com lease atômico em
  Redis (`shared/jobs/redis.py:101-127`).
- **RN-005 (score ≠ confiança):** campos e exibição separados
  (`readiness/domain/entities.py:93-108`;
  `frontend/src/features/readiness/components/readiness-review.tsx:431-446`).
- **RN-007 (conversão não apaga histórico):** a criação de Initiative
  referencia a Opportunity sem excluí-la
  (`initiatives/service.py:64-89`); o estado `CONVERTED` existe na máquina de
  estados da Opportunity (`opportunities/domain/enums.py:9`,
  `domain/entities.py:74-76`).
- **NFR-MVP-005 (segredos fora do frontend):** o frontend consome apenas
  `/identity/users/token` e `/api/v1`
  (`frontend/src/features/auth/services/auth-service.ts`, `lib/http.ts`);
  credenciais de provider existem só em `config/settings.py` (backend).
- **NFR-MVP-007/009:** CorrelationId/TraceId propagados e auditados
  (`shared/audit/service.py:36-54`); timestamps UTC com validação de
  tz-aware nas entidades (`initiatives/domain/entities.py:87-89,116-118`).

No total: **nenhum BLOCKER**; **2 achados REQUIRED**, **3 RISK** e 2
sugestões (seções 2 e 3). Os achados REQUIRED são desvios pontuais em
caminhos específicos (worker de jobs) e em auditoria de um artefato
(Business Plan), não falhas nos fluxos principais verificados.

## 2. Problemas Críticos

> Bloqueadores. Nenhum problema de severidade crítica/BLOCKER foi identificado.

| # | Problema | Evidência | Severidade |
|---|----------|-----------|------------|
| — | Nenhum (sem BLOCKER nesta revisão) | — | — |

Os achados **REQUIRED** e **RISK** estão detalhados na seção 3 com
classificação explícita, conforme `sdd/agents/sdd-review.agent.md`.

## 3. Melhorias Recomendadas

| # | Achado | Classificação | Evidência |
|---|--------|---------------|-----------|
| 1 | **Worker de readiness ignora os pesos configuráveis de dimensão.** A decisão 18.1.2 (spec) e o plano §6 permitem pesos parametrizáveis; `Settings` valida e expõe `effective_readiness_dimension_weights` (`backend/app/config/settings.py:37-56`). O caminho síncrono usa os pesos (`backend/app/features/readiness/router.py:41`), mas o worker de produção constrói o service **sem** `weights` (`backend/app/workers/readiness_worker.py:102-109`). Com pesos customizados, assessments gerados por job usam os pesos padrão (`DIMENSION_WEIGHTS`, `readiness/domain/entities.py:9-18`) e o score difere do caminho manual para a mesma Initiative. | **REQUIRED** | `workers/readiness_worker.py:105-107` vs `features/readiness/router.py:39-43`; `settings.py:54-56` |
| 2 | **Business Plan não é auditado.** AC-MVP-012 exige que o conteúdo 5W2H "fica associado à Initiative, **versionado e auditável**". O versionamento existe (`BusinessPlan.version` + `expected_version`, `business_plans/domain/entities.py:50,92-96`), mas não há evento de auditoria em criação/atualização (service e router sem `AuditService`: `business_plans/service.py:19-51`, `business_plans/router.py:46-64`) e a entidade não registra `updated_by`. Initiatives, propostas e assessments emitem eventos; o 5W2H não. Observação: o contrato do plano §6.5 também não menciona auditoria do BP — possível divergência spec/plano a reconciliar com o PO, mas a specification prevalece. | **REQUIRED** | `specification.md:273-274` (AC-MVP-012); `business_plans/service.py` (nenhum `audit`); comparativo com `initiatives/service.py:90-98` |
| 3 | **Assessments gerados por job não são auditados.** `readiness.assessment_created` só é gravado quando `AuditService` é injetado (`readiness/service.py:68-83`). O caminho síncrono injeta audit (`readiness/router.py:42`), mas o worker monta o service sem audit (`workers/readiness_worker.py:102-109`) — ou seja, o caminho principal de produção (assessment via IA) não gera evento, enquanto o caminho manual gera. Inconsistência de cobertura de NFR-MVP-002 ("alterações importantes auditáveis"). | **RISK** | `workers/readiness_worker.py:102-109` vs `features/readiness/router.py:39-43` |
| 4 | **Condição de corrida em `_decide` de proposta.** No fluxo APPROVED, a Initiative é substituída **antes** da atualização atômica da proposta (`proposals/service.py:181-194`; `decide` só casa com `status == PENDING`, `proposals/repository.py:88-100`). Interleaving possível: approve A e reject B concorrentes na mesma proposta — B grava REJECTED (sem tocar a Initiative); A substitui a Initiative com sucesso (versão ainda V) e então falha no `decide`, levantando conflito. Resultado: Initiative mutada sem decisão APPROVED registrada e sem evento de auditoria (o audit só é gravado após o `decide`, `service.py:196`). Isso viola o invariante "rejeição não altera dados" (AC-MVP-008/RN-001) nesse intercalação. Probabilidade baixa (exige duas decisões concorrentes na mesma proposta), mas o caminho de correção é simples: decidir a proposta primeiro (PENDING→APPROVED atômico) e só então aplicar a mutação, ou usar transação do replica set (já disponível, `settings.py:21`). | **RISK** | `proposals/service.py:175-194`; `proposals/repository.py:88-100` |
| 5 | **`ensure_indexes` não é executado no startup.** Todos os repositórios definem `ensure_indexes`, mas nenhum hook de lifespan/startup o chama (`backend/app/main.py`); os índices só são criados via `backend/scripts/create_feature_indexes.py` e `create_identity_indexes.py`. Sem eles, as consultas tenant/workspace degradam para collection scan (risco operacional/latência, relacionado a NFR-MVP-003). Já registrado como hardening pendente no plano §19.4 — mantido como risco conhecido, com a recomendação de executar os scripts como parte do deploy. | **RISK** | grep `ensure_indexes` (nenhuma chamada em `app/`); `backend/scripts/create_feature_indexes.py:35`; plano §19.4 |
| 6 | **Estado `CONVERTED` da Opportunity não é transicionado automaticamente** na criação de Initiative (apenas referenciada). RN-007 está satisfeito (histórico preservado) e o estado é alcançável via atualização manual de status (`opportunities/service.py:91-92`), mas a specification não explicita se a conversão deve ser automática. Sugestão: confirmar com o PO e documentar o comportamento (ou implementar a transição na criação da Initiative). | **SUGGESTION** | `initiatives/service.py:56-99`; `specification.md:220` |
| 7 | **Filtro de recursos da tela de auditoria** oferece apenas `readiness_assessment` e `initiative` (`frontend/src/features/audit/components/audit-table.tsx:11`); eventos `proposal.approved/rejected` só aparecem em "todos os recursos". Sugestão: adicionar `proposal` ao filtro. | **SUGGESTION** | `audit-table.tsx:11` |

## 4. Verificação contra os Standards

| Standard/Seção | Evidência | Resultado | Pendência |
|----------------|-----------|-----------|-----------|
| `backend/python-api-guidelines.md` (REST, versionamento, status HTTP) | Prefixo `/api/v1` (`settings.py:19`); recursos substantivos no plural; 201/403/404/409/422 consistentes nos routers (ex.: `proposals/router.py`, `business_plans/router.py:57-64`); OpenAPI 44 paths registrado no run | atende | — |
| `backend/python-coding-standards.md` | Type hints, dataclasses de domínio com validação, erros tipados por feature, Pydantic v2 com `ConfigDict`; padrão router→service→repository respeitado | atende | — |
| `database/python-nosql-mongodb.md` | Consultas sempre tenant-scoped com filtros indexáveis; índices definidos por repositório (`ensure_indexes`); PyMongo async; schema explícito via entidades/schemas | parcial | Índices não criados no startup (achado #5); validação de índices por acesso real pendente (registrada no plano §19.4) |
| `testing/python-pytest.md` | Estrutura `tests/unit` + `tests/integration` + fixtures/fakes; marker `integration`; asyncio_mode auto; 193 unitários reexecutados e passando nesta revisão | atende | Integração não reexecutada nesta revisão (limitação da seção 0) |
| `testing/playwright-e2e.md` | 10 fluxos críticos + login/overview em `frontend/tests/e2e/`; asserções por comportamento observável (papéis, mensagens, estado); mock-api documentado | atende | E2E não reexecutada nesta revisão; fidelidade do mock verificada por amostragem |
| `frontend/nextjs-typescript.md` | Estrutura feature-first (`src/features/*`), tipagem forte, `apiFetch` centralizado, sem segredos no cliente | atende | Hydration warning em dev registrado em `testing-evidence.md` §6 (não bloqueante) |
| `architecture/project-structure.md` | Standard é Java 21+/Spring Boot; o projeto usa a stack Python/FastAPI + Next.js aprovada na specification/plano. Princípios arquiteturais (separação de camadas, fail fast, imutabilidade quando possível) são respeitados na implementação | nao aplicavel (stack Java) | — |
| `quality/code-review.md` e `quality/definition-of-done.md` | Este relatório segue a classificação BLOCKER/REQUIRED/RISK/SUGGESTION/PASS do agente de revisão; DoD verificado por evidência (testes, docs, rastreabilidade) | atende | Achados REQUIRED da seção 3 devem ser tratados antes/junto do PR |

## 5. Testes

Avaliação contra o plano §12 (testes) e `testing-evidence.md`:

- **§12.1 unitários:** 193 testes, reexecutados nesta revisão (todos
  passaram). Cobrem transições de estado (Opportunity/Initiative), isolamento
  de workspace por feature, autorização por papel (incl. `viewer cannot
  create`, `contributor cannot approve`, `viewer cannot reject`), KR
  quantitativo com alvo/prazo, 5W2H ausente/parcial/completo, score ponderado e
  pesos customizados, imutabilidade de assessment, idempotência de job,
  timeout tipado do provider e falha sem perda de conteúdo manual. Amostragem
  direta nesta revisão: `tests/unit/features/proposals/test_service.py`
  (conflito de versão, rejeição sem mutação, replace falho sem mutação,
  auditoria de decisão, rejeição de campos não estruturados) e
  `tests/unit/features/products/test_router.py` entre outros.
- **§12.2 contrato/integração:** 10 testes com infra real (Mongo replica set +
  Redis), condicionados a flags. Mapeamento verificado em
  `testing-evidence.md` §3 (índices tenant/workspace, filtros de isolamento,
  transição otimística atômica, stale versions, OIDC RS256/JWKS, AI gateway com
  fake em sucesso e falha). **Não reexecutados nesta revisão** (limitação da
  seção 0).
- **§12.3 E2E:** os 10 fluxos do plano estão presentes como specs
  (`frontend/tests/e2e/{workspace,initiatives,readiness}/flow-01..10`), além
  de `login.spec.ts` e `overview.spec.ts` (12 no total). Verificação direta dos
  fluxos 7 (aprovação como PM aplica e incrementa versão), 8 (CONTRIBUTOR
  recebe 403 e nada muta) e 9 (conflito de versão não altera estado).
  `testing-evidence.md` §4 confirma 12/12; `.last-run.json` registra
  `passed`.
- **§12.4 casos negativos obrigatórios:** mapeados em `testing-evidence.md`
  §5 (workspace alheio, produto inexistente, KR sem alvo/prazo, aprovação por
  perfil não autorizado, proposta obsoleta, assessment de versão antiga,
  timeout do provider, falha de persistência, sessão expirada, formulário
  vazio). Amostragem confirmou a existência dos testes citados.
- **Lacunas de teste identificadas nesta revisão:**
  1. Não há teste configurando pesos customizados **no worker** (achado #1) —
     os testes de pesos customizados exercitam o service síncrono.
  2. Não há teste do intercalado approve/reject concorrente na mesma proposta
     (achado #4).
  3. Não há teste de evento de auditoria para assessment criado via job
     (achado #3) nem para Business Plan (achado #2).

## 6. Segurança e Operação

- **Autenticação:** JWT HS256 ou RS256 com `sub`/`exp` obrigatórios, audience/
  issuer opcionais por configuração (`security.py:67-98`); roles inválidas no
  token produzem 401 (`security.py:59-60`); refresh de token com rotação
  (`identity_router.py:128-141`, teste de integração de rotação em
  `testing-evidence.md` §3).
- **Autorização:** papel + escopo de workspace em todas as rotas de feature;
  aprovação de propostas restrita a ADMIN/PRODUCT_MANAGER (REQ-MVP-008);
  arquivamento de Product restrito a ADMIN/PM (`products/router.py:16,85-90`);
  criação de usuários/consumers restrita a ADMIN (`identity_router.py:50-56`).
- **Dados sensíveis:** segredos de provider/identity apenas no backend
  (`settings.py`); sessão do usuário em `sessionStorage` (não `localStorage`);
  nenhum `api_key`/credencial de provider referenciada em `frontend/src/`.
- **Observabilidade:** CorrelationId gerado no frontend (`lib/http.ts:11`) e
  propagado; TraceId/CorrelationId gravados nos eventos de auditoria
  (`audit/service.py:49-50`); job preserva correlation id
  (`shared/test_jobs.py` conforme evidência).
- **Operação/rollback:** worker com lease e claim atômico (`jobs/redis.py:101-141`);
  jobs idempotentes por chave (`jobs/redis.py:51-61`); índices via scripts
  dedicados (achado #5); NFR-MVP-003 (P95 ≤ 500 ms) permanece **pendente** com
  justificativa registrada no run e em `traceability.md` §4 — sem infra de carga
  no MVP.
- **Limites conhecidos:** condição de corrida de propostas (achado #4);
  assessments de job sem auditoria (achado #3); Business Plan sem auditoria
  (achado #2); retention de cinco anos (spec §10/§16) é política registrada,
  sem mecanismo de retenção implementado no MVP (fora do escopo verificado).

## 7. Conclusão

A implementação do MVP está **substancialmente conforme** à specification
aprovada: os fluxos críticos verificados por amostragem direta (isolamento de
tenant/workspace, RN-001, RN-004, RN-005, RN-007, máquina de estados da
Initiative, versionamento otimístico, falha de IA sem perda de conteúdo,
segredos fora do frontend) comportam-se como especificado, com testes
unitários reexecutados e passando nesta revisão (193/193).

**Resultado:** sem BLOCKER. Dois achados **REQUIRED** (pesos de dimensão
ignorados pelo worker; ausência de auditoria do Business Plan frente a
AC-MVP-012) e três **RISK** (auditoria de assessment via job; corrida
approve/reject em propostas; índices não criados no startup) devem ser
tratados antes ou junto da aprovação do PR, com evidência de correção
registrada no run. As sugestões (seção 3, itens 6 e 7) podem ser agendadas.

A aprovação do PR e do gate `codeReview` é **decisão humana**, registrada no
run `docs/plan/sdd-runs/mvp.json`; este relatório é evidência da etapa e não a
substitui.

---

## 8. Remediação pós-revisão (acrescido pelo orquestrador após o relatório)

> Acréscito do orquestrador **após** a conclusão da revisão, para registro da
> evidência de correção exigida pela seção 7. Os achados e classificações
> originais (seções 1-7) não foram alterados.

| # | Achado original | Status | Evidência de correção |
|---|-----------------|--------|------------------------|
| 1 | Worker ignora pesos configuráveis (REQUIRED) | **corrigido** | commit `b4d7701` — `build_service` injeta `settings.effective_readiness_dimension_weights`; teste de wiring em `tests/unit/workers/test_readiness_worker.py` |
| 2 | Business Plan não auditado (REQUIRED) | **corrigido** | commit `b4d7701` — eventos `business_plan.created/updated` com actor, versões e correlation/trace; 3 testes unitários em `tests/unit/features/business_plans/test_business_plan_service.py` |
| 3 | Assessment via job sem auditoria (RISK) | **corrigido** | commit `b4d7701` — worker injeta `AuditService`; assessments via job emitem `readiness.assessment_created` com actor = criador do job (mesma correção do #1) |
| 4 | Corrida approve/reject em `_decide` (RISK) | **corrigido** | commit `9805485` — decisão atomática via transação de replica set (initiative replace + CAS da proposta + auditoria na mesma sessão; `WriteConflict` → 409; caminho sem client inalterado). 3 testes unitários + 3 de integração contra replica set real, incluindo corrida approve/reject com invariante RN-001 verificada 5/5 |
| 5 | `ensure_indexes` sem hook de startup (RISK) | **adiado, conforme recomendação da revisão** | scripts de índices executados como parte do deploy (plano §19.4); registrado como risco operacional conhecido — a própria revisão recomenda esse tratamento |
| 6 | Estado `CONVERTED` não automático (SUGESTION) | agendada | requer confirmação de comportamento com o PO; fora do escopo desta correção |
| 7 | Filtro de recursos da tela de auditoria (SUGESTION) | agendada | adicionar `proposal` ao filtro; melhoria de UX não bloqueante |

Verificação pós-remediação: **200/200 testes unitários** e **13/13 testes de
integração** (Mongo replica set + Redis, flags `FLUXIUM_RUN_MONGO_INTEGRATION=1`
e `FLUXIUM_RUN_REDIS_INTEGRATION=1`). A aprovação do gate continua sendo
decisão humana (seção 7).