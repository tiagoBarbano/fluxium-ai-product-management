# Analysis — Cadastro de provedores de IA por tenant

> **Domínio:** `product-management` • **Feature:** `cadastro-provedores-ia`
>
> **Specification:** `docs/domains/product-management/cadastro-provedores-ia/specification.md`
> (gate `specification` `approved` em 2026-12-23 por `tiagoBarbano`; fonte
> normativa: Discovery Brief v0.3 `APPROVED_FOR_DELIVERY`, decisões D1–D15)
>
> **Run SDD:** `docs/plan/sdd-runs/cadastro-provedores-ia.json` (etapa
> `analysis` `in_progress`; este documento não registra gate nem altera o run)
>
> **Status:** rascunho
>
> A Analysis mapeia a specification aprovada contra o sistema existente.
> Não duplica, não altera e não cria requisitos. Fatos observados (com
> evidência verificável em código/testes/documentação — seção 3) estão
> separados das interpretações (seção 9). Nenhuma arquitetura é escolhida
> nesta etapa; as alternativas da seção 6 trazem leituras **não decisórias**
> para a etapa `implementationPlan` (conforme `sdd/standards/ai/
> interaction-protocol.md` e `sdd/core/lifecycle.md` Etapa 1).

---

## 1. Referência à Specification

Critérios e requisitos aprovados mapeados por esta análise:

- **Requisitos:** `REQ-AI-001..REQ-AI-014`, `RN-AI-001..RN-AI-007`
  (specification §6, §8).
- **Critérios de aceite:** `AC-AI-001..AC-AI-015` (specification §14).
- **NFRs novos:** `NFR-AI-001` (criptografia de credenciais em repouso),
  `NFR-AI-002` (masking em qualquer superfície) (specification §7).
- **NFRs herdados aplicados (sem novos):** `NFR-MVP-001` (isolamento,
  adaptado ao escopo tenant — D11), `NFR-MVP-002` (auditoria — base do
  REQ-AI-013), `NFR-MVP-004` (timeout/estado/tratamento de falha em
  operações de IA), `NFR-MVP-005` (segredos fora do frontend),
  `NFR-MVP-007` (CorrelationId), `NFR-MVP-008` (troca de provider sem
  alterar regras do domínio — base da porta `AIProvider`), `NFR-MVP-010`
  (testes de regras, erros, isolamento e fluxos críticos).
- **RN herdadas aplicadas:** `RN-002` (não inventar dados nem esconder
  informação ausente — base da `RN-AI-006`), `RN-003` (preservar
  `provider`/`model` etc. — base da `RN-AI-005`), `REQ-MVP-010` (operação
  manual permanece disponível quando o provider falhar).
- **Decisões do PO (D1–D15, specification §16):** já tomadas na Discovery
  e consolidadas na specification; **não são reabertas nesta análise**
  (escopo por tenant D1/D11; adapters Ollama/Anthropic/OpenAI-compatible
  D2/D4; `api_key` obrigatória para todos os kinds D6; seleção única sem
  fallback D7; modelo livre D8; uso/tokens no escopo D9; migração total
  D10; chave-mestra via env D12; teste de conexão na 1ª entrega D13; seed
  automático D14).
- **Questões em aberto:** `QO-001..QO-005` (specification §18) — analisadas
  na seção 7.
- **Baseline:** specifications `mvp` (§7 NFRs, §8 RNs) e
  `pilar-1-fechar-piloto` (padrão F1 de gestão admin, auditoria, runbook
  bootstrap `runbook-bootstrap.md` ao qual o seed do provedor default se
  ata — D14/REQ-AI-012); precedente de formato deste documento:
  `pilar-1-fechar-piloto/analysis.md`.

## 2. Mapa de Impactos

> Critério aprovado -> áreas, componentes, contratos e integrações
> afetados. Tipos: `novo`, `alterado`, `operacional`, `documental`.
> Âncoras verificadas diretamente no código em 2026-12-22 (seção 3).

| Critério | Área/Componente afetado | Tipo de impacto |
|----------|-------------------------|-----------------|
| AC-AI-001 | Backend: **nova feature de cadastro de provedores** (não existe hoje — `backend/app/features/` não contém módulo de provedores; único cadastro de IA é env var — `config/settings.py:24-25`): repositório Mongo por tenant, router com listagem tenant-scoped, schema de resposta sem `api_key` em texto claro (REQ-AI-008) | novo |
| AC-AI-002 | Backend: gating das operações de gestão via `require_roles(UserRole.ADMIN)` (padrão `shared/auth/authorization.py:10-18`, 403 sem revelar dados); Frontend: gating por papel no padrão de `frontend/src/lib/authorization.ts` (`MANAGE_ROLES`/`canManageMembers`) | novo (restrição ADMIN) |
| AC-AI-003 | Backend: validações de criação — `kind` enum (`ollama\|anthropic\|openai_compatible`), nome duplicado dentro do tenant (índice único `(tenant_id, name)` — padrão de `shared/auth/identity_repository.py` assinalado no pilar-1 §3.1), `api_key` obrigatória para **todos** os kinds (RN-AI-002/D6, incluindo Ollama — formato mínimo/placeholder a detalhar no plano); criptografia no save (REQ-AI-007/NFR-AI-001) | novo |
| AC-AI-004 | Backend: alteração de configuração "passa a valer para as operações subsequentes" — exige **resolução por operação** (não cache de instância): hoje o router cacheia o job service com `@lru_cache(maxsize=1)` (`features/readiness/router.py:46-51`) e as settings também (`config/settings.py:59-61`); auditoria via `AuditService` existente | alterado (restrição de desenho — risco R-4) |
| AC-AI-005 | Backend: situação `ATIVO`/`DESATIVADO` sem exclusão física (RN-AI-007, princípio de arquivamento `mvp` §18.1.5 — precedente de desativação de membro no pilar-1); RN-AI-004: desativar o provedor em uso exige seleção de outro ativo | novo (estado) |
| AC-AI-006 | Backend: seleção **única** de provedor em uso por tenant (RN-AI-001/D7) — modelagem do indicador "em uso" + concorrência entre ADMINs (decisão de plano, seção 6 A-4); auditoria da seleção | novo |
| AC-AI-007 | Backend: `ai_gateway` — factory/registry por `kind` (REQ-AI-006); adapter `ollama` reaproveitado com refatoração para receber configuração por parâmetro (hoje lê `Settings` diretamente — `providers/ollama.py:20,26,31`); adapters `anthropic` e `openai_compatible` novos sobre `httpx` (recomendação da specification §13; sem SDK novo); contrato `AIProvider` (`protocols.py:8-12`) mantido — NFR-MVP-008; timeout/falha tipados preservados (`errors.py:4-12`, `ollama.py:37-48`) | alterado + novo |
| AC-AI-008 | Backend: criptografia Fernet em repouso — biblioteca `cryptography>=44,<46` **já é dependência** (`backend/pyproject.toml`; hoje usada só para serialização RSA em `shared/auth/oidc.py:8` e `security.py:6`); chave-mestra via env `FLUXIUM_AI_KEYS_SECRET` (campo novo em `config/settings.py`, prefixo `FLUXIUM_` — `settings.py:12`); fora do banco e do compose versionado (specification §13); rotação documentada em runbook (D12); avaliação `sdd-security` do desenho é **pré-requisito de implementação** (D12; `sdd/docs/security-process.md`) | novo (operacional + pré-requisito de processo) |
| AC-AI-009 | Backend: masking (`••••last4`) em todas as respostas; nunca ecoar a chave em logs/erros — inclui os erros do teste de conexão (exceções `httpx` não devem vazar headers/body — `providers/ollama.py:43-48` como precedente de erro tipado sem eco); metadados de auditoria sem segredo | novo (restrição transversal) |
| AC-AI-010 | Backend: novo endpoint de teste de conexão (ADMIN, D13) — chamada real com timeout, motivo tipado (indisponibilidade vs autenticação), **sem alterar estado** do provedor nem do em uso; superfície sensível a SSRF via `base_url` fornecido pelo ADMIN (risco R-10, potencial — avaliação `sdd-security`) | novo |
| AC-AI-011 | Backend: observabilidade de uso — `ProviderGeneration`/`AIGenerationResponse` **não têm campo de uso/tokens hoje** (`domain/entities.py:16-20`, `schemas/responses.py:6-15`): extensão aditiva necessária; parsing por kind (Ollama `/api/generate` retorna contagens — hoje **descartadas** pelo adapter, `providers/ollama.py:53-58` parseia só `response`/`model`; OpenAI/Anthropic retornam `usage` — premissa H7); **nova coleção** de tabela de preços + registro de uso (specification §10); RN-AI-006 (sem preço: tokens + custo indisponível explícito); associação via `provider`/`model` (RN-003) e CorrelationId (NFR-MVP-007) | novo + alterado (aditivo) |
| AC-AI-012 | Backend: **migração total (D10)** — `readiness_worker.build_service` (`workers/readiness_worker.py:102-117`, linha 116: `AIGatewayService(OllamaProvider())`) e a dependência do router (`readiness/router.py:46-51`, linha 50) deixam de instanciar o provider por env var e resolvem pelo cadastro do tenant do job; o payload do job **já carrega `tenant_id`** (`readiness/async_service.py:45,70`) — base para resolução por job; env vars `FLUXIUM_OLLAMA_BASE_URL`/`FLUXIUM_OLLAMA_MODEL` (`settings.py:24-25`; `docker/docker-compose.infra.yml:37-38`) deixam de ser caminho de configuração dos consumidores (papel residual: seed — D14); tenant sem provider configurado → falha tipada (RN-AI-004/NFR-MVP-004) com operação manual preservada (REQ-MVP-010); jobs em andamento na transição — QO-003 (seções 6 A-9 e 7) | alterado (ponto crítico da entrega) |
| AC-AI-013 | Operação: seed automático do provedor Ollama local default no bootstrap (D14), **atrelado ao runbook F2** (`pilar-1-fechar-piloto/runbook-bootstrap.md`) — sem segundo processo manual; padrão de script existente: `backend/scripts/seed_first_admin.py` (segredo via env/getpass — SEC-003 do pilar-1; idempotente); worker nunca processa sem configuração | novo (script) + documental (runbook F2) |
| AC-AI-014 | Backend: reuso do `AuditService` (`shared/audit/service.py:13-54` — `record()` **já aceita** `provider`/`model`/`prompt`/correlation/trace/metadata); novo valor de `resource` (ex.: provedores de IA); índice de auditoria já cobre `(tenant_id, workspace_id, resource, resource_id)` (`shared/audit/repository.py:53` — pilar-1 §3.1); Frontend: opção de recurso na tabela de auditoria (`frontend/src/features/audit/components/audit-table.tsx:12` — opções atuais: `readiness_assessment`, `initiative`, `proposal`) | alterado (aditivo) |
| AC-AI-015 | Frontend: nova aba "Provedores de IA" em `/admin` (`frontend/src/app/admin/page.tsx:12-18` — página atual renderiza `MemberManagement` com `workspaceId` da sessão); aba é **tenant-scoped independente do workspace selecionado** — comportamento a confirmar com o PO (QO-002); i18n (hoje 54 chaves `admin.*` — `frontend/src/lib/i18n.ts:522+`); chave nunca chega ao frontend (NFR-MVP-005); padrão de componente: `frontend/src/features/admin/components/member-management.tsx` + `services/member-service.ts` | novo (aditivo) |

## 3. Comportamento Atual

> Evidências verificadas diretamente no repositório em 2026-12-22 (código,
> scripts e documentação). Fatos observados; nenhuma regra de negócio é
> inferida aqui.

### 3.1 Gateway de IA (porta e serviço)

- A porta `AIProvider` é um `Protocol` com `name: str` e
  `async generate(command) -> ProviderGeneration`
  (`features/ai_gateway/protocols.py:8-12`); há ainda `AsyncPostClient`
  (linhas 15-17) e `ProviderFactory` (linha 20). Marcador `# SDD:
  NFR-MVP-008` no topo do arquivo — a porta é a materialização da
  independência de provider.
- `AIGatewayService` recebe **um único provider por construtor**
  (`features/ai_gateway/service.py:16-18`) e não tem qualquer noção de
  tenant: `generate` monta `AIGenerationCommand` (linhas 20-29), chama o
  provider e normaliza a resposta — erros não tipados são embrulhados em
  `AIProviderError` preservando `manual_content` (linhas 30-39),
  confidence é normalizada de escala 0-100 para 0-1 (linhas 9-13, 44) e
  `provider`/`model` resolvidos são propagados na resposta (linhas 47-48).
- `AIGenerationCommand` (`domain/entities.py:5-13`) transporta
  `task/context/output_schema/prompt_version/context_version/language/
  manual_content` — **não tem campo de provider, tenant ou seleção de
  provedor**. `ProviderGeneration` (`domain/entities.py:16-20`) carrega
  apenas `result`, `provider`, `model` — **não há campo de uso/tokens**.
- Erros tipados: `AIProviderError(provider, message, manual_content)` e
  `AIProviderTimeoutError` (`errors.py:4-12`). Fake para testes:
  `FakeAIProvider` (`fakes.py:4-16`).
- Schemas: `AIGenerationRequest` (`schemas/requests.py:6-13`) e
  `AIGenerationResponse` (`schemas/responses.py:6-15`) — sem campos de
  uso/tokens/custo.
- O adapter `OllamaProvider` (`providers/ollama.py:11-58`) lê a
  configuração **diretamente das settings de env**: `ollama_model` (linha
  26), `ollama_base_url` (linha 31); timeout padrão 120 s (linha 18);
  timeout e falhas HTTP viram erros tipados (linhas 37-48); a resposta do
  Ollama é parseada **apenas** nos campos `response` e `model` (linhas
  53-58) — contagens de token retornadas por `/api/generate` (premissa H7)
  são descartadas hoje.
- O módulo `ai_gateway` **não depende de auth nem de tenant** (imports
  verificados: apenas locais, stdlib, `httpx`, `pydantic` e `config.
  settings` no adapter) — a resolução por tenant é uma adição nova, não
  uma remoção de acoplamento existente.
- Consumidores do gateway: **somente readiness** — grep por
  `AIGatewayService|OllamaProvider|ai_gateway` em `backend/app` retorna
  apenas `ai_gateway` próprio, `features/readiness/{router,async_service}.py`
  e `workers/readiness_worker.py`. O módulo de propostas **não** consome o
  gateway (usa repositório próprio — `features/proposals/service.py:75`);
  `provider`/`model` de propostas/assessments preservam RN-003 pelo
  caminho dos assessments (`readiness/service.py:60-61`).

### 3.2 Consumidores: worker e router de readiness

- **Worker** (`workers/readiness_worker.py`): `build_service` instancia
  `AIGatewayService(OllamaProvider())` na linha 116 (dentro de
  `ReadinessAssessmentJobService`, linhas 108-117). O loop processa jobs
  pendentes via `claim_pending` com `lease_seconds` padrão 300
  (linhas 31-37, 128-131); `--tenant-id` é opcional (env
  `FLUXIUM_READINESS_WORKER_TENANT_ID`, linha 132) — sem ele, o worker
  processa jobs de **todos** os tenants (`shared/jobs/redis.py:96`).
- **Router** (`features/readiness/router.py`): a dependência
  `get_readiness_assessment_job_service` é cacheada com
  `@lru_cache(maxsize=1)` (linhas 46-51) e também instancia
  `AIGatewayService(OllamaProvider())` (linha 50). Os endpoints de job
  (submit `POST /initiatives/{id}/readiness-assessment-jobs` linhas
  54-76; status `GET` linhas 79-93; retry `POST .../retry` linhas 96-112)
  usam esse serviço; o processamento em si ocorre no worker.
- **Serviço de job** (`features/readiness/async_service.py`): recebe
  `ai_gateway` por construtor (linhas 12-23); o payload do job inclui
  `tenant_id`, `workspace_ids` e `created_by` (linhas 36-51 — `tenant_id`
  na linha 45); `_run_claimed` lê o contexto da initiative com o
  `tenant_id` do payload (linhas 63-71) e chama `self._ai_gateway.generate`
  (linhas 72-116), propagando `provider`/`model` da resposta para o
  assessment (linhas 119-130).
- **Caminho síncrono** (`features/readiness/service.py:40-84`): recebe
  `provider`/`model` **da request** (linhas 60-61) e audita com esses
  campos (linhas 69-83) — não chama o gateway; é o caminho que preserva
  REQ-MVP-010 (operação manual).
- Semântica de jobs (relevante para QO-003): `find_pending` retorna apenas
  jobs em estado `PENDING` e filtra por tenant **somente quando
  informado** (`shared/jobs/redis.py:91-98`); o claim é `SET NX EX` com
  token `owner:uuid4` e lease de `lease_seconds` (`redis.py:101-127`),
  liberado por compare-and-delete em Lua (`redis.py:129-140`); **não há
  re-enfileiramento de jobs `RUNNING`** órfãos — o retry manual existe
  (`router.py:96-112` -> `service.retry`).

### 3.3 Configuração atual (env vars de IA)

- `config/settings.py`: prefixo `FLUXIUM_` (linha 12);
  `ollama_base_url: str = "http://localhost:11434"` e
  `ollama_model: str = ""` (linhas 24-25); `get_settings` é cacheada com
  `@lru_cache(maxsize=1)` (linhas 59-61). Não existe qualquer env var de
  chave de API de provider hoje.
- `docker/docker-compose.infra.yml:37-38`: `FLUXIUM_OLLAMA_BASE_URL:
  http://ollama:11434` e `FLUXIUM_OLLAMA_MODEL: ${FLUXIUM_OLLAMA_MODEL:-
  qwen3:4b-instruct}` — as env vars alimentam hoje o adapter diretamente
  (caminho que D10 substitui para os consumidores; papel residual: seed —
  D14).
- Precedente de segredo em env fora do compose versionado: segredo JWT
  (`FLUXIUM_IDENTITY_JWT_SECRET` — compose linha 40, com valor default
  obviously-local; `settings.py:27-31`).

### 3.4 Autorização e auditoria

- Papéis: `UserRole` StrEnum `ADMIN/PRODUCT_MANAGER/CONTRIBUTOR/VIEWER`
  (`shared/auth/auth_model.py:8-12`); `IdentityClaims` carrega
  `tenant_id` (linha 19) e `workspace_ids` — base do escopo tenant sem
  alteração de contrato de claims (specification §15.1: extensão aditiva).
- `require_roles` devolve 403 sem revelar dados
  (`shared/auth/authorization.py:10-18`); Bearer obrigatório
  (`shared/auth/security.py`, `HTTPBearer` linha 14); padrão F1 de
  gestão ADMIN já estabelecido (`identity_router.py:64-94` — listagem/
  criação/alteração de usuários; rotação de credenciais de consumer
  `identity_router.py:122-133` como precedente de operação sensível a
  segredo).
- Auditoria: `AuditService.record` já aceita `tenant_id`, `workspace_id`,
  `actor`, `action`, `resource`, `resource_id`, versões, `assessment`,
  `provider`, `model`, `prompt`, `correlation_id`, `trace_id`, `metadata`
  (`shared/audit/service.py:13-54`) — **os campos de provider/model já
  existem** para os eventos de gestão novos; índice de auditoria por
  `(tenant_id, workspace_id, resource, resource_id)`
  (`shared/audit/repository.py:53`); o router de auditoria aceita
  `resource` como string livre (`shared/audit/router.py:25`).
- Precedente de evento em feature: `readiness/service.py:69-83`
  (`readiness.assessment_created` com provider/model/prompt/correlation).

### 3.5 Frontend — superfície admin e i18n

- A rota `/admin` existe (F1): `frontend/src/app/admin/page.tsx:12-18`
  gateia por `canManageMembers(session.roles)` e renderiza
  `MemberManagement` com o `workspaceId` da sessão — hoje a superfície é
  **organizada por workspace** (contexto da ressalva QO-002).
- `frontend/src/lib/authorization.ts`: `MANAGE_ROLES = ["ADMIN"]` e
  `canManageMembers` — padrão a replicar para a gestão de provedores.
- Componente de referência: `frontend/src/features/admin/components/
  member-management.tsx` (listar/criar/alterar com estado de loading/
  error/feedback e i18n via `useI18n`) + serviço
  `frontend/src/features/admin/services/member-service.ts`.
- i18n: 54 chaves `admin.*` a partir de `frontend/src/lib/i18n.ts:522`
  (bloco pt-BR) — novas chaves seguem o mesmo padrão.
- Tabela de auditoria: filtro de recurso com opções
  `readiness_assessment/initiative/proposal`
  (`frontend/src/features/audit/components/audit-table.tsx:12`) — novo
  recurso de auditoria exige opção nova (aditivo).
- Restrição de processo: `frontend/AGENTS.md` alerta para breaking changes
  nesta versão do Next.js — consultar `node_modules/next/dist/docs/` antes
  de escrever UI (mesma restrição registrada no pilar-1 §4).

### 3.6 Dependências e criptografia disponíveis

- `backend/pyproject.toml`: `httpx>=0.28,<1.0` (já usado pelo adapter
  Ollama), `cryptography>=44.0,<46.0` (**já é dependência** — usada hoje
  apenas para serialização RSA em `shared/auth/oidc.py:8` e
  `shared/auth/security.py:6`), `pydantic-settings`, `PyJWT`, `pymongo`,
  `redis`. **Não há** SDK de Anthropic nem de OpenAI nas dependências.
- Consequência factual: Fernet (criptografia reversível exigida por
  REQ-AI-007/NFR-AI-001) está disponível **sem nova dependência**
  (`cryptography.fernet`); adapters sobre `httpx` também — a escolha entre
  `httpx` puro e SDK oficial é alternativa de plano (seção 6 A-2), e SDK
  acionaria `sdd-vulnerability` (specification §13, risco 4).

### 3.7 Scripts, índices e bootstrap

- `backend/scripts/seed_first_admin.py`: padrão de seed do piloto —
  segredo **nunca via argv** (env `FLUXIUM_SEED_ADMIN_PASSWORD` ou
  `getpass`, cabeçalho SEC-003), idempotente com saída clara em conflito,
  reuso de serviços existentes (sem inserção direta). É o precedente do
  seed do provedor default (D14/REQ-AI-012).
- `backend/scripts/create_feature_indexes.py`: índices de 12 repositórios
  de feature + auditoria (pilar-1 §3.7); **não há hook de startup** —
  `backend/app/main.py` não possui lifespan nem chamada de
  `ensure_indexes` (verificado por grep). Coleções novas dependem de
  extensão desses scripts no deploy.
- Runbook F2 existente: `docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md` — ao qual o seed do provedor default deve se
  atrelar (D14; REQ-AI-012 não cria segundo processo manual).

### 3.8 Testes existentes (base de não regressão — NFR-MVP-010)

- `backend/tests/unit/features/ai_gateway/test_ollama.py` (3 testes:
  payload/decode, timeout tipado, falha HTTP tipada) e `test_service.py`
  (5 testes: payload audível mínimo, confidence não inventada,
  normalização percentual, timeout tipado com `manual_content` preservado,
  wrapping de falha não tipada) — cobertura do contrato atual a preservar.
- `backend/tests/unit/features/readiness/test_async_service.py`,
  `backend/tests/unit/workers/test_readiness_worker.py` (2 testes: claim
  único em corrida de workers; `build_service` injeta pesos/auditoria —
  o teste exercita exatamente o ponto de migração),
  `backend/tests/integration/test_readiness_redis.py` — suíte de
  regressão do caminho assíncrono citada pela specification §15.2.
- Padrões de isolamento/autorização a replicar: `test_identity_mongo.py`,
  `test_identity_members_mongo.py` (F1), `test_auth.py`.

### 3.9 Síntese do as-is do fluxo de IA

1. Submissão: ADMIN/PM/CONTRIBUTOR cria job de readiness
   (`router.py:54-76`) — payload com `tenant_id` (`async_service.py:45`).
2. Processamento: worker claim com lease 300 s (`redis.py:101-127`) ->
   `ReadinessAssessmentJobService._run_claimed` -> `AIGatewayService` ->
   `OllamaProvider` **fixo por injeção de construtor**, configurado por
   env global (`readiness_worker.py:116`; `ollama.py:20,26,31`).
3. Registro: assessment com `provider`/`model` do provider
   (`async_service.py:119-130`) e auditoria (`readiness/service.py:69-83`).
4. Falha: erros tipados (`errors.py`), sem fallback entre providers
   (não existe mais de um), operação manual preservada
   (`readiness/service.py` caminho síncrono; REQ-MVP-010).

O cadastro por tenant (D1/D11) transforma o passo 2 de "provider único
global por env" em "provider resolvido por tenant a partir do cadastro" —
os passos 1 e 3 permanecem intactos (o payload já carrega o tenant e a
propagação RN-003 já existe).

## 4. Impactos Técnicos, Dependências e Restrições

- **A porta `AIProvider` é o limite estável (NFR-MVP-008):** adapters
  novos e factory/registry são extensão aditiva do contrato
  (`protocols.py:8-12`); nenhuma regra de domínio é alterada. A mudança
  estrutural real é **onde** o provider é resolvido: de construtor fixo
  (`service.py:16-18`) para resolução por tenant por operação.
- **Contexto de tenant precisa alcançar a resolução:** o payload do job já
  tem `tenant_id` (`async_service.py:45`), mas `AIGenerationCommand`
  (`entities.py:5-13`) não tem campo de tenant/provedor — qualquer
  desenho de resolução exige extensão aditiva do command ou injeção de
  resolvido no ponto de chamada (decisão de plano — seção 6 A-1).
- **Cache de instância é incompatível com "alteração passa a valer para as
  operações subsequentes" (REQ-AI-003):** `@lru_cache(maxsize=1)` no job
  service do router (`router.py:46-51`) e nas settings
  (`settings.py:59-61`) congelam a configuração no primeiro uso. A
  resolução por cadastro exige reconstrução por operação (ou cache apenas
  de repositórios/resolvers, nunca do provider com config embedada) —
  risco R-4.
- **Refatoração do `OllamaProvider` para reuso (REQ-AI-006/D10):** hoje lê
  `Settings` diretamente (`ollama.py:20,26,31`). Para ser construído pela
  factory a partir do cadastro, precisa receber `base_url`, `model`,
  `api_key` e timeout por parâmetro. Os testes existentes
  (`test_ollama.py`) já injetam `client` — a refatoração deve preservá-los
  (NFR-MVP-010).
- **Criptografia (REQ-AI-007/NFR-AI-001/D12):** Fernet disponível sem nova
  dependência (§3.6); chave-mestra via env `FLUXIUM_AI_KEYS_SECRET`
  (campo novo em `settings.py`; precede o padrão de segredo JWT —
  `settings.py:27-31`, compose `docker-compose.infra.yml:40`). A chave não
  entra no banco nem no compose versionado (specification §13). Derivação
  por tenant vs chave única é decisão de plano (A-3), com avaliação
  `sdd-security` como **pré-requisito de implementação** (D12).
- **Masking transversal (REQ-AI-008/NFR-AI-002/AC-AI-009):** vale para
  respostas de API, UI, **logs e mensagens de erro** — inclusive os erros
  do teste de conexão. O precedente de erro tipado sem eco está em
  `ollama.py:43-48`; exceções de `httpx` e payloads de request não devem
  vazar headers com a chave. Metadados de auditoria (`audit/service.py`)
  também não gravam segredo.
- **SSRF via `base_url` fornecido pelo ADMIN (potencial):** o teste de
  conexão (REQ-AI-009) e as chamadas de geração passam a aceitar URL
  escolhida por usuário admin do tenant. A specification §17 não lista
  esse risco; ele é apontado como **potencial** (interpretações, seção 9)
  e deve ser avaliado por `sdd-security` junto com o desenho de cripto
  (D12). Mitigações possíveis (allowlist de scheme, bloqueio de metadata
  endpoints, timeout) são decisão de plano/avaliação de segurança.
- **Timeouts vs lease (NFR-MVP-004):** o adapter Ollama usa timeout de
  120 s (`ollama.py:18`) contra lease de job de 300 s
  (`readiness_worker.py:128-131`) — margem atual 2,5x. Adapters cloud
  podem latenciar mais (risco 6 da specification); se o timeout de um
  adapter novo exceder o lease, o job pode ser re-claimado por outro
  worker durante a chamada. O plano deve manter timeout < lease ou
  explicitar o ajuste de lease.
- **RN-AI-002 (`api_key` obrigatória inclusive para Ollama):** a validação
  precisa de formato mínimo ou placeholder reconhecido **sem reverter a
  decisão D6** — o detalhamento do formato pertence à Analysis/
  Implementation Plan (a própria specification §8 o delega). Opções
  (placeholder reconhecido vs mínimo de caracteres) são de plano; o teste
  de conexão não deve tratar a chave do Ollama como obstáculo.
- **Observabilidade de uso (REQ-AI-010/QO-001):** extensão aditiva de
  `ProviderGeneration`/`AIGenerationResponse` (hoje sem campos de uso —
  §3.1); parsing por kind (Ollama: contagens em `/api/generate`, hoje
  descartadas — `ollama.py:53-58`; OpenAI/Anthropic: `usage` — premissa
  H7 a confirmar na implementação); tabela de preços e registro de uso são
  **novas coleções** (specification §10) com índices nos scripts de deploy
  (§3.7); RN-AI-006 dá o comportamento provisório para modelos sem preço.
- **Migração total (REQ-AI-011/D10) tem dois pontos de corte identificados
  no código:** `readiness_worker.py:116` e `router.py:50`. Após a migração,
  `FLUXIUM_OLLAMA_*` não é mais caminho de configuração dos consumidores
  (papel residual: seed — D14). Jobs em andamento na transição e tenants
  sem provider configurado são QO-003 (seções 6 A-9 e 7).
- **Seed e bootstrap (REQ-AI-012/D14):** script novo (ou extensão do
  padrão `seed_first_admin.py`) atrelado ao runbook F2; a ordem de
  implantação importa — seed antes do corte do worker (sem ele, jobs
  falhariam — risco R-3/R-13).
- **Isolamento por tenant (NFR-MVP-001 adaptado — D11):** o cadastro é
  tenant-scoped; testes de acesso cruzado no padrão AC-MVP-001/F1
  (`test_identity_members_mongo.py`). A UI `/admin` é organizada por
  workspace (QO-002) — a aba de provedores ignora o workspace, mas a API
  nunca deve aceitar workspace como escopo do cadastro.
- **Índices sem hook de startup:** coleções novas (provedores, preços,
  uso) dependem de extensão de `create_feature_indexes.py` no deploy
  (§3.7) — mesmo padrão aceito no pilar-1 (achado #5 da revisão `mvp`).
- **Auditoria sem infraestrutura nova:** `AuditService` já aceita
  provider/model/correlation (§3.4); REQ-AI-013 é extensão de uso, não de
  contrato. O filtro de recurso da UI de auditoria precisa de opção nova
  (aditivo — §3.5).
- **RN-001..007 e REQ-MVP-010 permanecem:** nenhuma regra do MVP é
  reescrita; o caminho síncrono manual (`readiness/service.py:40-84`)
  continua como fallback operacional quando o provider falhar (RN-AI-004).

## 5. Riscos

> Riscos herdados da specification §17 (com evidência de código quando
> aplicável) + riscos novos identificados nesta análise. Severidade:
> leitura do analista; bloqueio é decisão humana (`sdd/docs/security-
> process.md`).

| # | Risco | Evidência | Severidade |
|---|-------|-----------|------------|
| R-1 | Vazamento de credencial em API, logs, frontend ou backups do banco (herdado — risco 1) | nova superfície de escrita/leitura de segredo; precedentes de masking inexistem hoje (nenhum campo de chave no código); mitigação: REQ-AI-007/008, NFR-AI-001/002, auditoria REQ-AI-013, `sdd-security` pré-código (D12) | alta (mitigação obrigatória antes do código) |
| R-2 | Chave-mestra concentrada em env (herdado — risco 9, D12): vazamento permite descriptografar todos os ciphertexts do piloto; perda sem backup = credenciais irrecuperáveis (exigem re-cadastro) | Fernet é reversível por definição (REQ-AI-007); precedente de segredo env: JWT (`settings.py:27-31`); mitigação: fora do banco/compose versionado, rotação em runbook (D12), KMS/Vault = evolução futura | media |
| R-3 | Migração total sem fallback env (herdado — risco 2, D10): worker/router param de ler env; sem seed, jobs falhariam | pontos de corte `readiness_worker.py:116` e `router.py:50`; mitigação: seed automático D14 + suíte de regressão (§3.8); residual: jobs em andamento (QO-003) | alta na execução (mitigação definida: seed-first + regressão) |
| R-4 | **Novo** — Resolução congelada por cache: `lru_cache` no job service do router e nas settings congelaria config antiga, violando REQ-AI-003 ("passa a valer para as operações subsequentes") | `router.py:46-51`; `settings.py:59-61`; `OllamaProvider` embute `Settings` no construtor (`ollama.py:20`) | media (restrição de desenho — tratável no plano) |
| R-5 | `api_key` obrigatória para Ollama local (herdado — risco 3, D6/RN-AI-002): fricção de validação/UX; risco de validação branda demais virar brecha | specification §8 RN-AI-002 delega formato mínimo à Analysis/Plan; Ollama local normalmente não exige chave (brief §7) | baixa/media (decisão do PO; mitigação = formato mínimo/placeholder) |
| R-6 | Dependências novas (herdado — risco 4): SDKs Anthropic/OpenAI adicionam cadeia de suprimentos | `pyproject.toml` não tem SDKs; `httpx` + `cryptography` já presentes (§3.6); recomendação da specification §13: `httpx` puro ou `sdd-vulnerability` | baixa se httpx; media se SDK (exige `sdd-vulnerability`) |
| R-7 | Rede no piloto (herdado — risco 5, QO-004): adapters cloud exigem saída HTTPS do Docker local; viabilidade não confirmada | specification §13/§18 QO-004; ambiente atual é compose local com Ollama em rede interna (`docker-compose.infra.yml:18-19,37`) | media (bloqueia comprometer Claude/OpenAI ao piloto, não o código) |
| R-8 | Timeouts/latência de inferência cloud (herdado — risco 6) + interação com lease: timeout de adapter > lease de 300 s permite re-claim durante chamada | `ollama.py:18` (120 s) vs `readiness_worker.py:128-131` (300 s); NFR-MVP-004 | media (plano deve manter timeout < lease ou ajustar lease) |
| R-9 | Tabela de preços desatualizada → custo estimado incorreto (herdado — risco 7, H7/QO-001) | specification §10/§17; RN-AI-006 dá comportamento provisório (tokens + custo indisponível) | baixa/media (política de atualização = QO-001) |
| R-10 | **Novo (potencial)** — SSRF via `base_url` fornecido pelo ADMIN (teste de conexão + geração): admin malicioso ou engano aponta o backend para endpoint interno | não listado na specification §17; superfície nova (hoje `base_url` só vem de env — `settings.py:24`); mitigação candidata: `sdd-security` no desenho (D12), validação de scheme/host | media (avaliação de segurança obrigatória antes do código) |
| R-11 | Isolamento cross-tenant do cadastro (NFR-MVP-001 adaptado — D11): vazamento de provedores/chaves entre tenants | padrão de teste estabelecido (AC-MVP-001/F1 — `test_identity_members_mongo.py`); ciphertext por tenant aprofunda o isolamento se adotada derivação por tenant (A-3) | media (mitigação: testes de acesso cruzado + isolamento por tenant no repositório) |
| R-12 | Crescimento de escopo (herdado — risco 8): billing completo, allowlist de modelos, failover | D7/D8 já decidiram Won't (failover/allowlist); limites da specification §3.2 | baixa |
| R-13 | **Novo** — Ordem de implantação seed × corte: worker novo sem seed prévio processa jobs sem configuração → falhas em cascata no piloto | AC-AI-013 ("após o bootstrap, o worker nunca processa jobs sem configuração"); jobs `RUNNING` órfãos não são re-enfileirados (§3.2) — janela de corte exige drain/retry | media (runbook/plano definem a ordem; QO-003) |
| R-14 | Regressão nos fluxos assíncronos existentes pela reescrita da resolução | suíte §3.8 (`test_readiness_worker.py` exercita `build_service`; `test_async_service.py`; integração Redis); NFR-MVP-010 | baixa (base de não regressão já existe) |

## 6. Alternativas Técnicas Relevantes

> A serem avaliadas na etapa `implementationPlan` — **nenhuma arquitetura
> é escolhida nesta análise**. As leituras abaixo se limitam a mapear
> trade-offs dentro dos limites já decididos pelo PO (D1–D15).

- **A-1 — Ponto de resolução do provider (núcleo da migração D10):**
  - (a) **Resolver dentro do `AIGatewayService`:** o gateway passa a
    receber um resolutor tenant-scoped (injeção) e resolve o provider a
    cada `generate`. Pró: mantém os consumidores (worker/router) estáveis
    e concentra RN-003/propagação num só lugar; contra: exige que o
    contexto de tenant alcance o command (extensão aditiva de
    `AIGenerationCommand` — hoje sem campo de tenant, `entities.py:5-13`).
  - (b) **Resolver no consumidor:** worker/router resolvem o provider do
    tenant antes de chamar e injetam no gateway por chamada. Pró: gateway
    permanece intocado (mínima mudança em `ai_gateway`); contra: lógica de
    resolução replicada nos dois consumidores (risco de divergir) e o
    contrato `AIProvider` continua sem vínculo com o cadastro.
  - (c) **Híbrido:** gateway recebe `tenant_id` no command e usa um
    registry injetado. Pró: combina (a) e (b) com registry único; contra:
    dois pontos de extensão (command + gateway). A decisão pesa sobre
    NFR-MVP-008 (porta estável) e NFR-MVP-010 (testes).
- **A-2 — Base dos adapters novos:** `httpx` puro (recomendação da
  specification §13; zero dependência nova — `httpx` já é base do adapter
  Ollama) vs SDK oficial Anthropic/OpenAI (contratos mais próximos dos
  upstreams, mas cadeia de suprimentos nova → `sdd-vulnerability`
  obrigatório antes do uso, risco R-6).
- **A-3 — Derivação da chave de criptografia:** chave-mestra única para
  todos os tenants (mais simples; um vazamento da chave-mestra expõe todos
  os ciphertexts — R-2) vs derivação por tenant (ex.: KDF a partir da
  chave-mestra + `tenant_id`; isola blast radius por tenant e reforça
  R-11, com complexidade de rotação maior). A specification exige apenas
  chave-mestra via env (D12); a derivação é decisão de plano com
  `sdd-security`.
- **A-4 — Modelagem do "provedor em uso" (seleção única — RN-AI-001):**
  flag booleana com índice único parcial por tenant vs documento de
  seleção por tenant vs coleção dedicada. Critério: concorrência entre
  ADMINs (duas seleções simultâneas não podem criar dois "em uso") e
  simplicidade de auditoria da transição (REQ-AI-005/AC-AI-006).
- **A-5 — Reuso do `OllamaProvider`:** parameterizar configuração
  (`base_url`/`model`/`api_key`/timeout no construtor) vs manter leitura
  de `Settings`. Parameterização é pré-condição do factory (REQ-AI-006) e
  do corte D10; os testes existentes injetam `client`
  (`test_ollama.py`) e devem continuar válidos.
- **A-6 — Seed do provedor default (D14/REQ-AI-012):** script dedicado
  (`seed_default_provider.py`) vs extensão de
  `seed_first_admin.py`. Restrição: atrelado ao runbook F2, **sem segundo
  processo manual** — a decisão é de forma, não de existência; o padrão
  de segredo (env/getpass, idempotência) do `seed_first_admin.py` é
  precedente obrigatório.
- **A-7 — Registro de uso (REQ-AI-010):** coleção nova de registro de uso
  (specification §10 indica "Registro de uso de IA (novo)") vs metadados
  em evento de auditoria vs ambos. Critérios: associabilidade à operação
  (`provider`/`model` + CorrelationId — NFR-MVP-007/RN-003), consulta por
  provedor/modelo e separação entre dado operacional (uso) e trilha
  auditável.
- **A-8 — Rework do `lru_cache` do router (`router.py:46-51`):** remover o
  cache (construir dependências por request) vs cachear apenas
  repositórios/resolvers e construir o provider por operação. Restrição:
  REQ-AI-003 (alteração vale para operações subsequentes — R-4).
- **A-9 — Estratégia de corte da migração (QO-003):**
  - (a) **Seed-first + resolução dinâmica por job + drain:** semeia o
    provider default, para de aceitar novos jobs (ou drena), deixa os
    `PENDING`/`RUNNING` terminarem com o código novo (o payload já é
    compatível — `tenant_id` no payload, `async_service.py:45`), e corta
    as env vars. Pró: sem job órfão; contra: janela operacional.
  - (b) **Big-bang com restart do worker:** jobs `RUNNING` no momento do
    restart ficam órfãos (**não há re-enfileiramento** — §3.2); exige
    retry manual (`router.py:96-112`) ou espera do lease (300 s) — na
    prática, jobs presos permanecem `RUNNING` até intervenção.
  - (c) **Convivência env + cadastro (fallback):** **excluída pela D10**
    (env deixa de ser caminho de configuração) — registrada apenas para
    fechar o espaço de alternativas.
  Leitura não decisória: (a) é a única que preserva a garantia do
  AC-AI-013 ("worker nunca processa jobs sem configuração") sem janela de
  falha; a decisão final (incl. necessidade de janela de manutenção) é do
  Implementation Plan com o PO (QO-003).
- **A-10 — Formato mínimo/placeholder da `api_key` do Ollama (RN-AI-002):**
  placeholder reconhecido (ex.: valor sentinel aceito e mascarado) vs
  mínimo de caracteres vs regex de formato de chave. Critério: não reverter
  D6, não criar falsa segurança no Ollama local e manter o teste de
  conexão funcional. Detalhamento é do plano (a specification §8 delega).

## 7. Questões em Aberto — Análise

> Questões registradas na specification §18. Esta seção analisa as
> implicações técnicas; **nenhuma é resolvida aqui** — decisão pertence ao
> responsável indicado. A specification só é atualizada após decisão e
> nova aprovação (`sdd/core/lifecycle.md`).

### QO-001 — Premissa H7 (observabilidade de custo, D9)

- **(a) Origem dos dados por kind — viabilidade técnica confirmada no
  código, com uma ressalva:** o adapter Ollama hoje **descarta** as
  contagens de `/api/generate` (`ollama.py:53-58` parseia só
  `response`/`model`); a premissa H7 de que Ollama retorna
  `prompt_eval_count`/`eval_count` e OpenAI/Anthropic retornam `usage`
  **não foi re-verificada contra API viva nesta análise** (sem acesso de
  rede; ver seção 9). A extensão aditiva de `ProviderGeneration`
  (`entities.py:16-20`) e `AIGenerationResponse`
  (`schemas/responses.py:6-15`) com campos de uso é necessária em
  qualquer cenário e é incompatibilidade atual confirmada.
- **(b) Política da tabela de preços:** nova coleção (specification §10);
  atualização manual no piloto; modelos sem preço → RN-AI-006 (exibir
  tokens + custo indisponível explícito — nunca estimar com dado
  inventado). Quem mantém a tabela e com que frequência é decisão do PO.
- **(c) Escopo de medição do piloto (tokens vs tokens+custo):** decisão
  do PO. Nota técnica: a medição de tokens é pré-requisito do custo e não
  depende da tabela — pode entrar antes da política de preços sem
  retrabalho.
- **Bloqueia:** a parte de **custo** de AC-AI-011; a parte de tokens pode
  ser planejada de imediato.

### QO-002 — UI tenant-scoped no `/admin` (organizado por workspace)

- Fato verificado: a página `/admin` hoje é workspace-scoped —
  `page.tsx:18` passa o `workspaceId` da sessão para
  `MemberManagement`; o seletor de workspace existe no shell.
- Implicação: a aba "Provedores de IA" deve **ignorar o workspace
  selecionado** e listar por tenant (D11/REQ-AI-014), com aviso explícito
  de escopo na UI (ressalva 2 do Reviewer do brief). Tecnicamente trivial
  (componente novo sem `workspaceId`); o que está em aberto é a
  **confirmação do comportamento** com o PO.
- **Bloqueia:** detalhe final da UI (AC-AI-015); não bloqueia backend nem
  planejamento.

### QO-003 — Migração total do worker (D10): jobs em andamento e corte

- Fatos verificados: payload do job carrega `tenant_id`
  (`async_service.py:45`) — a resolução por cadastro pode ocorrer no
  processamento, sem mudança de payload; `find_pending` vê só `PENDING`
  (`redis.py:91-98`); jobs `RUNNING` de worker morto **não são
  re-enfileirados** (retry manual existe — `router.py:96-112`); lease
  padrão 300 s (`readiness_worker.py:128-131`); worker sem `--tenant-id`
  processa todos os tenants (`redis.py:96`).
- Cenários a cobrir no plano: (1) jobs `PENDING` enfileirados antes do
  corte — processados pelo código novo com resolução por cadastro
  (compatíveis se o seed existir); (2) jobs `RUNNING` no restart — órfãos
  até retry/manual (sem re-enfileiramento automático); (3) tenants sem
  provider configurado — falha tipada (RN-AI-004/NFR-MVP-004) com
  operação manual disponível (REQ-MVP-010) e erro visível na gestão;
  (4) ordem seed → corte (R-13).
- A specification §18 atribui a decisão "Product Owner, com Analysis/
  Implementation Plan" — esta análise contribui com as alternativas A-9 e
  os fatos acima; **a estratégia de corte é decisão do plano**, não desta
  etapa.
- **Bloqueia:** execução da migração (AC-AI-012/AC-AI-013); não bloqueia
  o planejamento do cadastro.

### QO-004 — Saída HTTPS do Docker local para APIs cloud

- Fato: o compose atual sobe Ollama em rede interna (`docker-compose.infra.yml`
  serviço ollama; backend aponta `http://ollama:11434` — linha 37); não há
  configuração de proxy/egress no repositório.
- Implicação: adapters `anthropic`/`openai_compatible` podem estar
  tecnicamente prontos e operacionalmente inutilizáveis no piloto até
  validar egress. **Bloqueia:** comprometer Claude/OpenAI ao piloto; não
  bloqueia o código nem o Ollama default.

### QO-005 — Validação da hipótese H1 (cenário concreto do PO)

- Não tem implicação técnica; é risco de viés de confirmação da alternativa
  A (brief §8). **Não bloqueia** desenvolvimento; registra-se para
  acompanhamento do PO.

## 8. Superfície de Identificação e Arquivos Previstos

> Lista **preliminar** para o Implementation Plan (nomes exatos, organização
> de módulos e schemas pertencem à etapa `implementationPlan`; nada aqui é
> decisão de arquitetura). Base: superfície afetada da specification §15.1
> + verificação de código desta análise.

### 8.1 Backend — novos (feature de cadastro de provedores)

- Módulo novo de feature (nome a definir no plano; candidato natural:
  `backend/app/features/ai_providers/`): router (operações ADMIN
  tenant-scoped), service, repository (Mongo), schemas (request/response
  **sem** `api_key` em texto claro — masking), domínio (entidade
  provedor + estados ATIVO/DESATIVADO), criptografia (Fernet +
  derivação conforme A-3) e registry/factory por `kind` (REQ-AI-006).
- Adapter novo `anthropic` e adapter novo `openai_compatible` em
  `backend/app/features/ai_gateway/providers/` (ou módulo equivalente
  decidido no plano), sobre `httpx` (A-2).
- Coleções novas: provedores (índice único de nome por tenant +
  seleção/flag de "em uso" conforme A-4), tabela de preços por modelo,
  registro de uso de IA (specification §10) — com extensão de
  `backend/scripts/create_feature_indexes.py` (sem hook de startup —
  §3.7).

### 8.2 Backend — alterados

- `features/ai_gateway/service.py` — ponto de resolução por tenant (A-1).
- `features/ai_gateway/protocols.py` — extensão aditiva se o desenho
  exigir (a porta `AIProvider` permanece — NFR-MVP-008).
- `features/ai_gateway/providers/ollama.py` — parameterização de
  configuração (A-5); parsing de contagens de token (QO-001).
- `features/ai_gateway/domain/entities.py` e `schemas/responses.py` —
  extensão aditiva de campos de uso (tokens/custo).
- `features/ai_gateway/errors.py` — possível erro tipado novo (ex.:
  configuração ausente/inválida — RN-AI-004; decisão de plano).
- `workers/readiness_worker.py:102-117` (`build_service`) — corte D10.
- `features/readiness/router.py:46-51` — corte D10 + rework de cache (A-8).
- `config/settings.py` — campo novo `ai_keys_secret` (env
  `FLUXIUM_AI_KEYS_SECRET`); env vars Ollama mantêm papel residual de
  seed (D14).
- `app/main.py` — registro do novo router (padrão das linhas 12-26).
- `backend/pyproject.toml` — **somente se** SDK for escolhido (A-2 +
  `sdd-vulnerability`); com `httpx` puro, nenhuma mudança.

### 8.3 Backend — scripts e operação

- Script de seed do provedor default Ollama (A-6), atrelado ao runbook F2
  (`docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md`) — padrão `seed_first_admin.py` (segredo via
  env/getpass; idempotente).
- `docker/docker-compose.infra.yml` — apenas passagem de env da
  chave-mestra (valor **fora** do arquivo versionado — specification §13;
  precedente JWT linha 40); env vars Ollama mantidas para o seed.
- Runbook de rotação da chave-mestra (D12/REQ-AI-007) — documento novo
  desta feature ou seção do runbook F2 (local é decisão de plano).

### 8.4 Frontend

- `frontend/src/app/admin/page.tsx` — nova aba "Provedores de IA"
  (REQ-AI-014; tenant-scoped — QO-002).
- `frontend/src/features/admin/components/` — componente de gestão de
  provedores novo (padrão `member-management.tsx`).
- `frontend/src/features/admin/services/` — serviço de API de provedores
  novo (padrão `member-service.ts`).
- `frontend/src/lib/authorization.ts` — gating ADMIN para a nova área
  (padrão `MANAGE_ROLES`/`canManageMembers`).
- `frontend/src/lib/i18n.ts` — chaves novas (padrão `admin.*`, hoje 54
  chaves a partir da linha 522).
- `frontend/src/features/audit/components/audit-table.tsx:12` — opção de
  recurso novo no filtro (AC-AI-014).
- Restrição de processo: consultar `node_modules/next/dist/docs/` antes de
  escrever UI (`frontend/AGENTS.md`).

### 8.5 Testes (novos e preservados)

- Novos: unit (registry/factory por kind, criptografia/masking, validações
  de criação — kind inválido/nome duplicado/`api_key` ausente, seleção
  única, teste de conexão sem alterar estado, erros tipados sem eco de
  chave); integração (isolamento cross-tenant no padrão
  `test_identity_members_mongo.py`; autorização ADMIN × demais papéis no
  padrão AC-AI-002); fluxo de migração (resolução por tenant no worker).
- Preservados (NFR-MVP-010): `test_ollama.py` (3), `test_service.py` (5),
  `test_async_service.py`, `test_readiness_worker.py` (2),
  `test_readiness_redis.py` — §3.8.

## 9. Interpretações (separadas dos fatos)

> Inferências e leituras do analista — não confirmadas por evidência direta
> de decisão humana ou requisito.

- **H7 não re-verificada contra API viva:** a afirmação de que Ollama
  retorna `prompt_eval_count`/`eval_count` e OpenAI/Anthropic retornam
  `usage` vem da premissa H7 do brief (especificação §10/§14 AC-AI-011);
  não foi possível confirmar contra as APIs nesta análise (sem acesso de
  rede). A verificação pertence à implementação (teste de contrato por
  adapter). O que **é** fato de código: o adapter atual descarta as
  contagens (`ollama.py:53-58`) e não existe campo de uso nos contratos
  (`entities.py:16-20`; `schemas/responses.py:6-15`).
- **R-4 (cache) e a interação timeout×lease (R-8) são leituras de código:**
  decorrem de `router.py:46-51`, `settings.py:59-61`, `ollama.py:18` e
  `readiness_worker.py:128-131`; a specification não os quantifica.
- **R-10 (SSRF) é risco potencial derivado do analista:** não consta da
  specification §17; foi inferido da superfície nova (`base_url` vindo de
  usuário admin). A qualificação (se material ou não) pertence à avaliação
  `sdd-security` pré-código (D12).
- **R-13 (ordem seed × corte) é leitura de operacionalidade:** decorre da
  ausência de re-enfileiramento de jobs `RUNNING` (§3.2) e da garantia do
  AC-AI-013; a estratégia formal é do plano (QO-003/A-9).
- **Derivação de chave por tenant (A-3) é alternativa, não requisito:** a
  specification exige apenas criptografia reversível + chave-mestra via env
  (D12); a derivação por tenant é hipótese de isolamento adicionada pelo
  analista.
- **"Propostas não consomem o gateway" é fato verificado por grep**
  (§3.1), mas a preservação de RN-003 em propostas citada pela
  specification §10 permanece válida pelo caminho dos assessments.
- **Nomes de módulos/coleções na seção 8 são candidatos**, não decisões —
  o plano pode reorganizar dentro dos limites de
  `sdd/standards/architecture/project-structure.md`.
- A severidade da tabela de riscos (seção 5) é leitura do analista;
  bloqueio/aceite é decisão humana (`sdd/docs/security-process.md`).

---

## Registro de governança desta etapa

- Esta análise **não registra gates nem aprovações** e não altera o run
  `cadastro-provedores-ia` (a vinculação do artefato e a transição de
  etapa cabem ao orquestrador).
- Pré-requisitos de processo levantados (não são gates desta etapa):
  avaliação `sdd-security` do desenho de criptografia/migração **antes do
  código** (D12; `sdd/docs/security-process.md`), e `sdd-vulnerability`
  caso SDKs sejam escolhidos (A-2; specification §13).
- Ao concluir, a etapa `analysis` **aguarda pedido de aprovação humana**
  (`control.py request cadastro-provedores-ia analysis`); somente uma
  confirmação humana permite marcar `approved`.

## Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | Criação da análise (rascunho) a partir da specification aprovada (`REQ-AI-001..014`, `RN-AI-001..007`, `AC-AI-001..015`, `NFR-AI-001/002`, `QO-001..005`), da baseline `mvp`/`pilar-1-fechar-piloto` e da verificação direta do código (gateway, worker, router, jobs, settings, auth, audit, frontend, scripts, testes); riscos herdados + 4 novos (R-4, R-10, R-13 e interação timeout×lease em R-8); alternativas A-1..A-10 não decisórias; nenhum gate criado; run não alterado | sdd-analysis (agente) via sessão orquestradora |
