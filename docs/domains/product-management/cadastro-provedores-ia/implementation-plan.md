# Implementation Plan — Cadastro de provedores de IA por tenant

> **Domínio:** `product-management` • **Feature:** `cadastro-provedores-ia`
>
> **Specification:** `docs/domains/product-management/cadastro-provedores-ia/specification.md`
> (gate `specification` `approved` em 2026-12-23 por `tiagoBarbano`)
>
> **Analysis:** `docs/domains/product-management/cadastro-provedores-ia/analysis.md`
> (gate `analysis` `approved` em 2026-12-23 por `tiagoBarbano`)
>
> **Discovery Brief:** `docs/domains/product-management/cadastro-provedores-ia/discovery-brief.md`
> (v0.3, `APPROVED_FOR_DELIVERY` — decisões D1–D15 do PO `tiagoBarbano`)
>
> **Run SDD:** `docs/plan/sdd-runs/cadastro-provedores-ia.json`
>
> **Status:** aprovado — gate `implementationPlan` `approved` no run
> (aprovador `tiagoBarbano`, 2026-12-23, evidência commit `46d7303` +
> confirmação na conversa); validação independente registrada na seção 9
> (veredito APTO). O run canônico é `docs/plan/sdd-runs/cadastro-provedores-ia.json`.
>
> O plano deriva da Specification aprovada e usa a Analysis como mapa de
> impactos. Não copia nem cria requisitos; as decisões funcionais aprovadas
> (D1–D15) permanecem na Specification. Este documento decide apenas questões
> técnicas (arquitetura, alternativas, riscos e ordem de implementação). A
> implementação só começa quando `implementationPlan` e `planValidation`
> estiverem `approved` no run **e** a avaliação `sdd-security` do passo 1 da
> seção 7 tiver sido concluída sem achado `blocking` não tratado (exigência
> registrada na decisão D12 e em `sdd/docs/security-process.md`).

---

## 1. Arquitetura Proposta — Desenho por Requisito

### 1.0 Visão geral

A entrega introduz **uma nova feature de backend**
(`backend/app/features/ai_providers/`), **dois adapters novos** no gateway
existente (`anthropic`, `openai_compatible` sobre `httpx` puro), **quatro
coleções novas** (`ai_providers`, `ai_provider_selections`,
`ai_model_prices`, `ai_usage_records`), uma **aba nova na UI `/admin`** e
**artefatos operacionais** (seed do provedor default + vínculos de runbook).
Nada além disso.

Fronteiras mantidas (sem alteração de contrato externo): router → service →
domain → repository; a porta `AIProvider` (`protocols.py:8-12`) permanece o
contrato estável (NFR-MVP-008) — adapters novos a implementam. A mudança
estrutural real é **onde o provider é resolvido**: de construtor fixo com env
vars para resolução por tenant por operação, exclusivamente pelo cadastro
(REQ-AI-011/D10).

```
ADMIN ── UI /admin (aba "Provedores de IA") ──> /api/v1/ai-providers (router, require_roles ADMIN)
                                                     │
worker (readiness_job) ──┐                           ▼
router  (readiness sync) ─┴─> AIGatewayService ──> ProviderResolver (tenant) ──> ai_providers (Mongo)
                                     │                                        └─> ai_provider_selections
                                     ├── OllamaProvider (reaproveitado, parameterizado)
                                     ├── AnthropicProvider (novo, httpx)
                                     └── OpenAICompatibleProvider (novo, httpx)
                                     └──> ai_usage_records (tokens/custo, RN-AI-006 via ai_model_prices)
```

### 1.1 Cadastro e gestão — REQ-AI-001..004 (tenant-scoped, ADMIN)

**Módulo novo** `backend/app/features/ai_providers/` (padrão de feature do
`backend/app/features/readiness/` e do F1 `shared/auth/`):

- `domain/entities.py` — entidade `AIProviderConfig` (dataclass frozen,
  padrão `entities.py` do gateway): `id`, `tenant_id`, `name`,
  `kind ∈ {ollama, anthropic, openai_compatible}`, `base_url`, `model`
  (livre — RN-AI-003), `api_key_ciphertext` (nunca texto claro),
  `active: bool`, `created_at/updated_at/created_by/updated_by`. Estado
  ATIVO/DESATIVADO representado por `active` (sem exclusão física —
  RN-AI-007, princípio de arquivamento da `mvp` §18.1.5).
- `crypto.py` — criptografia Fernet (`cryptography>=44,<46` já é
  dependência — Analysis §3.6). Chave-mestra via env
  `FLUXIUM_AI_KEYS_SECRET` (campo novo `ai_keys_secret` em
  `config/settings.py`, padrão dos segredos JWT `settings.py:27-31`).
  **Decisão A-3:** chave-mestra **única** para o piloto (simplicidade,
  alinhada a D12 e ao precedente JWT); derivação por tenant (HKDF a partir da
  chave-mestra + `tenant_id`) fica registrada como evolução caso
  `sdd-security` exija isolamento de blast radius (R-2/R-11). A chave-mestra
  nunca entra no banco nem no compose versionado (specification §13).
- `repository.py` — `MongoAIProviderRepository`: `find_by_tenant`,
  `find_active_by_tenant`, `find_in_use_by_tenant`, `create`, `update`,
  `deactivate`; todas as consultas **sempre filtradas por `tenant_id`**
  (NFR-MVP-001 adaptado — D11). Índice único de nome por tenant
  (`tenant_id + name`); o cadastro **não aceita `workspace_id` como escopo**
  (Analysis §4).
- `service.py` — `AIProviderService`: `list_providers` (response **sem**
  `api_key` — apenas masking `api_key_masked`), `create_provider` (valida
  `kind` ∈ enumerados; nome único por tenant → 409; `api_key` obrigatória
  para **todos** os kinds — RN-AI-002; criptografa; auditoria
  `ai_provider.created`), `update_provider` (auditoria
  `ai_provider.updated`; vale para operações subsequentes — REQ-AI-003),
  `deactivate_provider` (sem DELETE; auditoria `ai_provider.deactivated`;
  RN-AI-004: se era o em uso, novas operações falham tipadamente até outra
  seleção), `select_provider` (RN-AI-001: seleção **única** por tenant —
  ver §1.2; auditoria `ai_provider.selected`), `test_connection` (REQ-AI-009
  — §1.5).
- `schemas/requests.py` / `schemas/responses.py` — `CreateAIProviderRequest`
  (`name`, `kind`, `base_url`, `model`, `api_key`),
  `UpdateAIProviderRequest` (campos opcionais), `AIProviderResponse`
  (`id`, `name`, `kind`, `base_url`, `model`, `active`, `in_use`,
  `api_key_masked`, timestamps — **jamais** a chave, NFR-MVP-005/REQ-AI-008).
- `router.py` — `APIRouter` com `require_roles(UserRole.ADMIN)` (padrão F1
  `shared/auth/authorization.py`); escopo sempre o tenant dos claims
  (`IdentityClaims`), nunca parâmetro do cliente.
- `errors.py` — `AIProviderNotFoundError` (404), `AIProviderDuplicateNameError`
  (409), `AIProviderInvalidKeyError` (422), `AIProviderNotActiveError`
  (409 em seleção de provedor inativo — RN-AI-004).
- `validation.py` — validação de `base_url` (defesa SSRF — R-10): scheme
  allowlist (`http`/`https` apenas), host obrigatório, **bloqueio de
  metadata/link-local** (`169.254.0.0/16`, `fe80::/10`, `100.100.100.200`
  Aliyun, `metadata.google.internal`); redes privadas (`10/8`, `172.16/12`,
  `192.168/16`, `localhost`) **permanecem permitidas** porque o Ollama local
  do piloto roda em rede interna (`docker-compose.infra.yml:37` —
  `http://ollama:11434`); essa qualificação é exatamente o que a avaliação
  `sdd-security` do passo 1 deve confirmar/ajustar (R-17).

**RN-AI-002 (formato mínimo da `api_key` — decisão A-10):** validação comum
a todos os kinds — não vazia após trim, ≤ 512 caracteres, sem whitespace
interna. Para `kind=ollama`, além do mínimo, é aceito o **placeholder
reconhecido** `local-not-required` (documentado no runbook e na UI), já que
Ollama local normalmente não exige chave; o placeholder é criptografado e
mascarado como qualquer chave. Nenhuma regex de formato de vendor (não cria
falsa segurança nem reverte D6).

### 1.2 Seleção do provedor em uso — REQ-AI-005, RN-AI-001

**Decisão A-4:** coleção dedicada `ai_provider_selections` com **um documento
por tenant** (`tenant_id` único — índice único natural do Mongo):
`{tenant_id, provider_id, selected_at, selected_by}`. A seleção é um
`replace_one(..., upsert=True)` atômico por tenant — duas seleções
simultâneas de dois ADMINs não podem criar dois "em uso" (sem necessidade de
transação multi-documento, ao contrário da flag booleana com índice parcial).
A listagem (§1.1) faz `left join` lógico com a seleção para expor `in_use`.
Sem fallback/retry automático entre provedores (D7/RN-AI-001): falha do
provedor em uso segue o tratamento existente (NFR-MVP-004) e a operação
manual permanece disponível (REQ-MVP-010). Desativar o provedor em uso não
apaga a seleção (histórico — RN-AI-007), mas a resolução subsequentemente
falha tipadamente (`AIProviderNotActiveError` no gateway) até nova seleção
(RN-AI-004).
### 1.3 Adapters por `kind` com factory/registry — REQ-AI-006, RN-AI-005

**Decisão A-1 (ponto de resolução):** opção **(a) com extensão aditiva do
command** — `AIGatewayService` passa a receber um `ProviderResolver`
(injeção de construtor, opcional para retrocompatibilidade dos testes
existentes) e resolve o provider **a cada `generate`** a partir do
`tenant_id`. `AIGenerationCommand` (`entities.py:5-13`) ganha campo
aditivo `tenant_id: str = ""` (default preserva os 5 testes de
`test_service.py` e os 3 de `test_ollama.py` — NFR-MVP-010). O resolver é
construído uma vez (repositórios + registry) e **nunca embute configuração
congelada** (R-4): o cache existente (`lru_cache` em `router.py:46-51` e
`settings.py:59-61`) é reworkado na migração (§1.7) para cachear apenas
repositórios/resolver — decisão A-8.

**Registry/factory** (`ai_providers/registry.py`):
`build_provider(config: AIProviderConfig) -> AIProvider` mapeia
`kind → adapter`, construindo o adapter a partir **exclusivamente** do
cadastro (`base_url`, `model`, `api_key` descriptografada, timeout).
`kind` desconhecido → erro tipado (falha visível, sem fallback).

- **`OllamaProvider` (reaproveitado — decisão A-5):** parameterizado no
  construtor (`base_url`, `model`, `api_key`, `timeout` como parâmetros,
  com defaults atuais preservando o comportamento legado); envia
  `Authorization: Bearer <api_key>` quando a chave não é o placeholder;
  **passa a parsear as contagens de token** de `/api/generate`
  (`prompt_eval_count`/`eval_count` — hoje descartadas em `ollama.py:53-58`)
  para `ProviderGeneration.usage`. Injeção de `client` preservada
  (`test_ollama.py` continua válido).
- **`AnthropicProvider` (novo):** Messages API (`POST /v1/messages`,
  header `x-api-key`) sobre `httpx` — **decisão A-2: `httpx` puro, sem SDK**
  (zero dependência nova; `httpx>=0.28,<1.0` já existe; dispensa
  `sdd-vulnerability` — registrado aqui, caso um SDK seja considerado no
  futuro, `sdd-vulnerability` volta a ser obrigatório — R-6). Parseia
  `usage.input_tokens`/`usage.output_tokens` (premissa H7 — confirmar com
  teste de contrato na implementação).
- **`OpenAICompatibleProvider` (novo):** Chat Completions
  (`POST /v1/chat/completions`, header `Authorization: Bearer`) sobre
  `httpx`; cobre OpenAI, Azure OpenAI e gateways compatíveis, incluindo o
  caso "Copilot" do PO (D4). Parseia `usage.prompt_tokens`/
  `usage.completion_tokens`.
- Todos os adapters novos preservam timeout/tratamento de falha existentes
  (NFR-MVP-004): **timeout de 120 s por chamada** (< lease de 300 s do job —
  R-8); erros de rede/timeout/HTTP mapeados para `AIProviderError`/
  `AIProviderTimeoutError` **sem ecoar headers nem payloads com a chave**
  (REQ-AI-008/NFR-AI-002 — R-18: `httpx` nunca loga/propaga `request.headers`
  em exceções capturadas).
- **RN-AI-005:** o `provider`/`model` resolvidos propagam em toda operação
  (`ProviderGeneration` → `AIGenerationResponse` → assessment), como hoje.

### 1.4 Criptografia e masking — REQ-AI-007/008, NFR-AI-001/002

- **Em repouso:** Fernet (reversível) com chave-mestra via env
  `FLUXIUM_AI_KEYS_SECRET` (D12). Sem `FLUXIUM_AI_KEYS_SECRET`, criação de
  provedor falha com erro de configuração tipado (fail-closed — nenhuma
  escrita em texto claro).
- **Masking transversal:** `api_key_masked` no formato `prefixo***`
  (ex.: `sk-***` na specification; implementação: até o primeiro separador
  `-` + `***`, nunca mais que 8 caracteres do original). A chave **não**
  aparece em: respostas de API, UI, logs estruturados, mensagens de erro
  (inclusive teste de conexão) e metadados de auditoria. Testes dedicados
  varrem resposta/erro/log por substring da chave (AC-AI-009).
- **Rotação da chave-mestra:** runbook próprio (seção 7, passo 8) —
  procedimento: gerar nova chave, re-criptografar ciphertexts com script de
  migração idempotente (`scripts/rotate_ai_keys.py`, opcional na 1ª entrega
  se a avaliação de segurança não exigir; registrado como condição).

### 1.5 Teste de conexão — REQ-AI-009 (D13)

Endpoint `POST /ai-providers/{id}/test-connection` (ADMIN, tenant-scoped):
resolve o cadastro, valida `base_url` (§1.1) e executa uma chamada mínima
de verificação pelo adapter do `kind` (Ollama: `GET /api/tags`-equivalente
via chamada leve; Anthropic/OpenAI: request mínimo de mensagens com a chave
cadastrada). Retorna `{ok: bool, reason: "unavailable"|"auth_failed"|"ok"}`
com motivo **sem credencial** em logs/erros (REQ-AI-008). Não altera estado
do provedor nem da seleção. Timeout curto (10 s) para não bloquear a UI.

### 1.6 Observabilidade de uso — REQ-AI-010, RN-AI-006 (QO-001)

**Decisão QO-001 (consolidada na seção 3):** tokens **sempre** medidos;
custo **somente** com preço conhecido na tabela; tabela de preços manual é a
premissa H7.

- **Extensão aditiva:** `ProviderGeneration` (`entities.py:16-20`) ganha
  `usage: ProviderUsage | None` (`prompt_tokens`, `completion_tokens`);
  `AIGenerationResponse` (`schemas/responses.py:6-15`) ganha campo de uso
  correspondente. Defaults vazios → contratos existentes preservados.
- **Coleção nova** `ai_usage_records` (decisão A-7): um documento por
  operação de IA — `{tenant_id, provider, model, operation, correlation_id,
  prompt_tokens, completion_tokens, cost_estimated: float | None,
  price_source: "table" | null, created_at}`. Escrita **best-effort** (falha
  de gravação de uso não derruba a operação de IA; log sem segredo).
  Auditável (trilha) permanece no `AuditService` — separação dado
  operacional × trilha.
- **Tabela de preços** `ai_model_prices` (nova coleção):
  `{model, provider_kind, input_price_per_mtok, output_price_per_mtok,
  updated_at, updated_by}`; atualização **manual** no piloto (seed/runbook);
  índice único por `model + provider_kind`.
- **RN-AI-006:** custo estimado = tokens × preço da tabela **somente** se
  existir linha para o modelo; sem preço, `cost_estimated = null` e a
  superfície de consulta exibe tokens + "custo indisponível" explicitamente
  (nunca estima com dado inventado — RN-002 da `mvp`).
- **Associação à operação:** `correlation_id` (NFR-MVP-007) +
  `provider`/`model` resolvidos (RN-003/RN-AI-005).

### 1.7 Migração total do worker/router — REQ-AI-011 (D10, QO-003)

**Decisão A-9 (estratégia de corte):** **seed-first + resolução dinâmica por
job + drain**:

1. Seed do provedor default Ollama (§1.8) **antes** de qualquer corte.
2. Deploy do código novo: worker e router passam a resolver pelo cadastro
   (`ProviderResolver`) em **cada** job/requisição (payload do job já carrega
   `tenant_id` — `async_service.py:45`; sem mudança de payload).
3. Drain: parar de aceitar novos jobs (ou aguardar), deixar `PENDING`
   serem processados pelo código novo (compatíveis — payload igual), e
   `RUNNING` terminarem ou serem reprocessados via retry manual existente
   (`router.py:96-112`) — não há re-enfileiramento automático (§3.2 da
   Analysis), logo a janela de corte é operacional e documentada no runbook
   (R-13).
4. Cortar `FLUXIUM_OLLAMA_BASE_URL`/`FLUXIUM_OLLAMA_MODEL` como caminho de
   configuração dos consumidores; env vars mantêm **papel residual de seed**
   (D14).

**Pontos de corte no código:** `workers/readiness_worker.py:102-117`
(`build_service` — deixa de instanciar `OllamaProvider` com Settings; passa
a construir `ProviderResolver` + `AIGatewayService` com resolver) e
`features/readiness/router.py:46-51` (remover `lru_cache` do provider;
construir dependências por request/repositórios — decisão A-8, R-4).

**Falhas tipadas na transição:** tenant sem provider ativo/seleção →
`AIProviderNotActiveError` (erro novo em `ai_gateway/errors.py`) tratado
como falha NFR-MVP-004 (job falha com motivo visível; caminho manual
REQ-MVP-010 disponível) — cenários (1)–(4) da Analysis §7 QO-003 cobertos
nos testes do passo 6.

### 1.8 Seed do provedor default — REQ-AI-012 (D14)

**Decisão A-6:** script dedicado `backend/scripts/seed_default_provider.py`
(mais claro que estender `seed_first_admin.py`; padrão obrigatório do
precedente: idempotente, segredo nunca via argv — aqui a "senha" é a
`api_key` do Ollama, aceita via env `FLUXIUM_SEED_PROVIDER_API_KEY` ou
placeholder `local-not-required` documentado). Cria (se não existir) o
provedor `ollama` default do tenant com `base_url`/`model` vindos das env
vars existentes (`FLUXIUM_OLLAMA_BASE_URL`/`FLUXIUM_OLLAMA_MODEL` — papel
residual de seed) e o seleciona como em uso. Atrelado ao runbook F2
(`docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md`)
— **sem segundo processo manual** (D14). `docker/docker-compose.infra.yml`
ganha apenas a **passagem** de `FLUXIUM_AI_KEYS_SECRET` (valor fora do
arquivo versionado — precedente JWT linha 40).

### 1.9 Auditoria e UI — REQ-AI-013/014

- **Auditoria (REQ-AI-013):** eventos `ai_provider.created`,
  `ai_provider.updated`, `ai_provider.selected`,
  `ai_provider.deactivated` via `AuditService` existente (padrão F1 —
  `shared/audit/service.py` já aceita provider/model/correlation;
  metadados **sem** segredo). Filtro de recurso da UI de auditoria ganha a
  opção `ai_provider` (aditivo — `audit-table.tsx:12`, AC-AI-014).
- **UI (REQ-AI-014, QO-002):** nova aba **"Provedores de IA"** em
  `frontend/src/app/admin/page.tsx` com gating `ADMIN` (extensão de
  `frontend/src/lib/authorization.ts` — padrão `canManageMembers`).
  **Decisão QO-002 (consolidada na seção 3):** a aba é **tenant-scoped e
  ignora o workspace selecionado**, com aviso explícito de escopo tenant na
  UI (ressalva 2 do Reviewer do brief). Componente novo
  `features/admin/components/provider-management.tsx` (padrão
  `member-management.tsx`) com listar/criar/escolher em uso/testar
  conexão/desativar; serviço novo `features/admin/services/provider-service.ts`
  (padrão `member-service.ts`); chave nunca chega ao frontend (somente
  `api_key_masked`); chaves i18n novas em `frontend/src/lib/i18n.ts`
  (padrão `admin.*`). **Restrição de processo:** consultar
  `node_modules/next/dist/docs/` antes de escrever UI (`frontend/AGENTS.md`
  — R-15).

### 1.10 Endpoints

| Método | Rota | Papel | Observações |
|--------|------|-------|-------------|
| GET | `/api/v1/ai-providers` | ADMIN | listagem tenant-scoped, masking (REQ-AI-001) |
| POST | `/api/v1/ai-providers` | ADMIN | criação (REQ-AI-002); 409 duplicado; 422 inválido |
| PATCH | `/api/v1/ai-providers/{id}` | ADMIN | alteração (REQ-AI-003); auditada |
| POST | `/api/v1/ai-providers/{id}/deactivate` | ADMIN | desativação (REQ-AI-004); sem DELETE |
| POST | `/api/v1/ai-providers/{id}/select` | ADMIN | seleção em uso (REQ-AI-005); RN-AI-001 |
| POST | `/api/v1/ai-providers/{id}/test-connection` | ADMIN | teste de conexão (REQ-AI-009) |

Registro do router em `app/main.py` (padrão das linhas 12-26). Sem mudança em
contratos de readiness/worker além da resolução (§1.7).

### 1.11 Modelo de dados (coleções novas — specification §10)

| Coleção | Documento | Índices |
|---------|-----------|---------|
| `ai_providers` | `{tenant_id, name, kind, base_url, model, api_key_ciphertext, active, created_at/by, updated_at/by}` | único `tenant_id+name`; `tenant_id+active` |
| `ai_provider_selections` | `{tenant_id, provider_id, selected_at, selected_by}` | único `tenant_id` (RN-AI-001) |
| `ai_model_prices` | `{model, provider_kind, input_price_per_mtok, output_price_per_mtok, updated_at/by}` | único `model+provider_kind` |
| `ai_usage_records` | `{tenant_id, provider, model, operation, correlation_id, prompt_tokens, completion_tokens, cost_estimated, price_source, created_at}` | `tenant_id+created_at`; `provider+model` |

Índices criados via extensão de `backend/scripts/create_feature_indexes.py`
(sem hook de startup — padrão aceito no pilar-1, Analysis §3.7/§4).

---

## 2. Alternativas Técnicas Consideradas (resolução de A-1..A-10 da Analysis)

| Alt. | Questão | Decisão deste plano | Justificativa |
|------|---------|---------------------|---------------|
| A-1 | Ponto de resolução do provider | **(a)** — `AIGatewayService` recebe `ProviderResolver` injetado e resolve por operação; `tenant_id` aditivo no command | Concentra RN-003/propagação num só lugar; consumidores (worker/router) estáveis; extensão aditiva preserva testes existentes (NFR-MVP-008/010). (b) duplicaria lógica nos dois consumidores; (c) híbrido sem ganho sobre (a) |
| A-2 | Base dos adapters novos | **`httpx` puro** (sem SDK Anthropic/OpenAI) | Zero dependência nova (`httpx>=0.28,<1.0` já é base do `OllamaProvider`); dispensa `sdd-vulnerability` nesta entrega (R-6); se um SDK for considerado depois, `sdd-vulnerability` é obrigatório antes do uso |
| A-3 | Derivação da chave de criptografia | **Chave-mestra única** (Fernet via env); derivação por tenant (HKDF) registrada como evolução | Alinhada a D12 e ao precedente JWT; blast radius mitigado por masking + auditoria + `sdd-security` pré-código; complexidade de rotação maior não se justifica no piloto. Reavaliar se `sdd-security` apontar achado |
| A-4 | Modelagem do "provedor em uso" | **Coleção dedicada** `ai_provider_selections` (um doc por tenant, upsert atômico) | Unicidade garantida por índice único sem transação multi-documento (flag booleana com índice único parcial exigiria transação para limpar o anterior); auditoria da transição trivial |
| A-5 | Reuso do `OllamaProvider` | **Parameterização** do construtor (`base_url`/`model`/`api_key`/timeout) com defaults que preservam o legado | Pré-condição do factory (REQ-AI-006) e do corte D10; injeção de `client` mantida → `test_ollama.py` válido sem alteração |
| A-6 | Seed do provedor default | **Script dedicado** `seed_default_provider.py`, atrelado ao runbook F2 | Sem segundo processo manual (D14); padrão de segredo/idempotência do `seed_first_admin.py` é precedente obrigatório |
| A-7 | Registro de uso | **Coleção nova** `ai_usage_records` (+ tabela de preços `ai_model_prices`) | Associabilidade a operação (`provider`/`model` + CorrelationId), consulta por provedor/modelo e separação entre dado operacional e trilha auditável (que permanece no `AuditService`) |
| A-8 | Rework do `lru_cache` do router | **Cachear apenas repositórios/resolver**; provider construído por operação | REQ-AI-003 exige que alteração "passa a valer para as operações subsequentes" (R-4); cache do provider congelaria config |
| A-9 | Estratégia de corte da migração | **Seed-first + resolução dinâmica por job + drain** (§1.7) | Única alternativa que preserva AC-AI-013 ("worker nunca processa jobs sem configuração") sem janela de falha; big-bang deixaria jobs `RUNNING` órfãos (sem re-enfileiramento); convivência env excluída por D10 |
| A-10 | Formato mínimo/placeholder da `api_key` do Ollama | **Mínimo comum** (não vazio, ≤ 512 chars, sem whitespace) + **placeholder reconhecido** `local-not-required` para `ollama` | Não reverte D6; não cria falsa segurança; teste de conexão funcional; placeholder documentado no runbook/UI |

---

## 3. Decisões Consolidadas (QO-001..005)

> Questões herdadas da Specification §18. Este plano consolida a resolução
> técnica de cada uma; **a formalização na Specification (se aplicável) e a
> aprovação humana permanecem no processo SDD** — este plano não as substitui.

- **QO-001 (H7 / observabilidade de custo) — adotado RN-AI-006:** tokens
  são **sempre** medidos e registrados (pré-requisito do custo, não depende
  da tabela — Analysis §7); custo estimado **somente** com preço do modelo na
  tabela `ai_model_prices` (atualização **manual** no piloto — premissa H7);
  sem preço, tokens exibidos + "custo indisponível" explícito (RN-AI-006 —
  nunca estimar com dado inventado). A verificação de H7 contra APIs vivas
  pertence à implementação (teste de contrato por adapter — §1.3). Quem
  mantém a tabela/com que frequência: **pendência do PO** (seção 8), sem
  bloquear o desenvolvimento (a medição de tokens entra antes da política de
  preços sem retrabalho).
- **QO-002 (UI tenant-scoped no `/admin`) — adotado:** a aba "Provedores de
  IA" exibe os provedores do **tenant** independentemente do workspace
  selecionado, com aviso explícito de escopo tenant na UI (§1.9). Confirmação
  final do comportamento com o PO registrada na seção 8 (não bloqueia
  backend nem planejamento).
- **QO-003 (migração total — jobs em andamento/corte) — adotado A-9:**
  seed-first + resolução dinâmica por job + drain (§1.7); cenários (1)–(4) da
  Analysis §7 cobertos nos testes do passo 6 da ordem de implementação; a
  janela de manutenção operacional é documentada no runbook (R-13).
- **QO-004 (saída HTTPS do Docker local) — pré-condição operacional, não
  bloqueio de código:** adapters cloud podem estar tecnicamente prontos e
  operacionalmente inutilizáveis até validar egress; a validação de rede é
  **pré-condição para comprometer Claude/OpenAI ao piloto**, não para o
  código (Análise §7 QO-004). Registrado como condição de ativação na seção 8.
- **QO-005 (hipótese H1) — registrada:** sem implicação técnica; risco de
  viés de confirmação da alternativa A acompanhado pelo PO (seção 8).

---

## 4. Riscos Técnicos, Modos de Falha e Limites

> R-1..R-14 herdados da Analysis §5 (mantidos, com mitigação deste plano);
> R-15..R-18 são novos deste plano. Severidade: leitura do analista/planner;
> **bloqueio é decisão humana** (`sdd/docs/security-process.md`).

| # | Risco | Evidência / Mitigação neste plano | Severidade |
|---|-------|-----------------------------------|------------|
| R-1 | Vazamento de credencial em API, logs, frontend ou backups (herdado) | REQ-AI-007/008, NFR-AI-001/002 (§1.4), auditoria REQ-AI-013, `sdd-security` pré-código (passo 1 — **bloqueante**); testes de varredura por substring da chave (AC-AI-009) | alta (mitigação obrigatória antes do código) |
| R-2 | Chave-mestra concentrada em env (herdado) | Fora do banco/compose versionado (§1.8); rotação em runbook (passo 8); derivação por tenant = evolução (A-3); KMS/Vault = futura | media |
| R-3 | Migração total sem fallback env (herdado) | Seed automático D14 (§1.8) + estratégia A-9 (§1.7) + suíte de regressão preservada (NFR-MVP-010) | alta na execução (mitigação definida: seed-first + regressão) |
| R-4 | Resolução congelada por cache (novo — Analysis) | A-8: cache apenas de repositórios/resolver; provider por operação (§1.3/§1.7); teste dedicado "alteração vale para operação subsequente" (AC-AI-004) | media (tratável no desenho) |
| R-5 | `api_key` obrigatória para Ollama (herdado — D6) | A-10: mínimo comum + placeholder `local-not-required` (§1.1); teste de conexão não trata a chave como obstáculo | baixa/media |
| R-6 | Dependências novas (herdado) | **A-2: `httpx` puro — nenhuma dependência nova**; `pyproject.toml` sem mudança; SDK futuro exigiria `sdd-vulnerability` | baixa (com A-2) |
| R-7 | Rede no piloto (herdado — QO-004) | Validação de egress HTTPS é pré-condição operacional para adapters cloud (§3 QO-004); não bloqueia código nem Ollama default | media (bloqueia comprometer Claude/OpenAI ao piloto) |
| R-8 | Timeouts/latência cloud × lease (herdado) | Adapters novos com timeout **120 s < lease 300 s** (§1.3); se um provedor exigir mais, ajuste de lease é decisão explícita (fora desta entrega) | media |
| R-9 | Tabela de preços desatualizada (herdado) | RN-AI-006: sem preço → tokens + custo indisponível (§1.6); `price_source` registra a origem; política de atualização = pendência do PO | baixa/media |
| R-10 | SSRF via `base_url` do ADMIN (novo — Analysis) | `validation.py` (§1.1): scheme allowlist + bloqueio de metadata/link-local; redes privadas mantidas (Ollama interno) — qualificação final é objeto da avaliação `sdd-security` do passo 1 (**bloqueante**) | media (avaliação de segurança obrigatória antes do código) |
| R-11 | Isolamento cross-tenant do cadastro (herdado) | Repositório sempre filtra por `tenant_id` (§1.1); API nunca aceita workspace/tenant de cliente; testes de acesso cruzado no padrão `test_identity_members_mongo.py` (passo 5) | media |
| R-12 | Crescimento de escopo (herdado) | Limites da specification §3.2; D7/D8 já decidiram Won't (failover/allowlist); este plano não adiciona escopo | baixa |
| R-13 | Ordem de implantação seed × corte (novo — Analysis) | A-9 seed-first + drain (§1.7); runbook documenta a janela (passo 8); AC-AI-013 verificado no passo 6 | media (mitigação definida) |
| R-14 | Regressão nos fluxos assíncronos (herdado) | Suíte existente preservada: `test_readiness_worker.py`, `test_async_service.py`, `test_readiness_redis.py`, `test_ollama.py`, `test_service.py` (§1.3/§1.7); passos 2–7 exigem suítes verdes | baixa |
| R-15 | **Novo** — UI Next.js: APIs/convenções divergem do treinamento (versão local com breaking changes) | `frontend/AGENTS.md`: consultar `node_modules/next/dist/docs/` antes de **cada** passo de UI (passo 9); heeded deprecation notices | media (processo obrigatório) |
| R-16 | **Novo** — Concorrência entre dois ADMINs na seleção do provedor em uso | A-4: upsert atômico por tenant em `ai_provider_selections` (§1.2); teste de concorrência (duas seleções simultâneas → um único em uso) no passo 5 | baixa |
| R-17 | **Novo** — Conflito SSRF × Ollama em rede interna: bloquear IPs privados quebraria `http://ollama:11434`; liberar tudo abre metadata | Mitigção calibrada (§1.1): bloqueio **somente** de metadata/link-local; privado permitido; a qualificação é exatamente o escopo da avaliação `sdd-security` (passo 1); teste dedicado no passo 4 | media (decisão de segurança humana) |
| R-18 | **Novo** — Exceções do `httpx` vazar headers/payload com a chave em logs/erros | Adapters mapeiam exceções para `AIProviderError` sem propagar `request.headers`/body (§1.3); teste de varredura de log/erro por substring da chave (AC-AI-009) | media |

**Limites desta entrega (não são riscos, são fronteiras aprovadas):**
RN-001..007 e `NFR-MVP-001..010` da `mvp` permanecem válidas (aplicadas, não
reescritas); REQ-MVP-010 (operação manual) permanece como caminho de
fallback operacional; nenhum run `mvp`/`pilar-1-fechar-piloto` é reaberto;
billing completo, allowlist de modelos e failover ficam fora (D7/D8,
specification §3.2); `pyproject.toml` sem mudança (A-2).

---

## 5. Arquivos e Classes Afetados

### 5.1 Novos

**Backend — feature `ai_providers`:**

- `backend/app/features/ai_providers/__init__.py`
- `backend/app/features/ai_providers/domain/entities.py` — `AIProviderConfig`,
  `AIProviderSelection`, `AIModelPrice`, `AIUsageRecord` (dataclasses frozen)
- `backend/app/features/ai_providers/crypto.py` — `ApiKeyCipher` (Fernet;
  `encrypt`/`decrypt`/`mask`; falha tipada sem chave-mestra)
- `backend/app/features/ai_providers/validation.py` — validação de `kind`,
  `base_url` (SSRF — §1.1/R-10/R-17), formato mínimo de `api_key` (RN-AI-002)
- `backend/app/features/ai_providers/repository.py` — `MongoAIProviderRepository`
  (+ seleção e preços/uso nas coleções correspondentes)
- `backend/app/features/ai_providers/registry.py` — `build_provider`
  (factory por `kind` — REQ-AI-006)
- `backend/app/features/ai_providers/service.py` — `AIProviderService`
- `backend/app/features/ai_providers/schemas/requests.py`,
  `schemas/responses.py` — sem `api_key` em texto claro (masking)
- `backend/app/features/ai_providers/router.py` — 6 endpoints (§1.10)
- `backend/app/features/ai_providers/errors.py` — erros tipados (§1.1)

**Backend — gateway (adapters):**

- `backend/app/features/ai_gateway/providers/anthropic.py` — Messages API
  sobre `httpx` (usage — H7)
- `backend/app/features/ai_gateway/providers/openai_compatible.py` — Chat
  Completions sobre `httpx` (usage — H7)

**Backend — scripts/operacionais:**

- `backend/scripts/seed_default_provider.py` — seed idempotente do Ollama
  default (A-6/D14; padrão `seed_first_admin.py`)
- `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`
  — seed vinculado ao runbook F2 + rotação da chave-mestra (D12) + janela de
  corte A-9 (R-13)

**Frontend:**

- `frontend/src/features/admin/components/provider-management.tsx`
- `frontend/src/features/admin/services/provider-service.ts`
- `frontend/tests/e2e/provider-management.spec.ts`

**Testes (novos):**

- `backend/tests/unit/features/ai_providers/` — `test_service.py`,
  `test_crypto.py`, `test_validation.py`, `test_registry.py`
- `backend/tests/unit/features/ai_gateway/` — `test_anthropic.py`,
  `test_openai_compatible.py` (httpx mock), extensão de `test_ollama.py`
  (token counts)
- `backend/tests/integration/test_ai_providers_mongo.py` (opt-in —
  padrão `test_identity_members_mongo.py`)
- `backend/tests/unit/test_readiness_worker_migration.py` (resolução por
  tenant no worker)

### 5.2 Alterados

**Backend:**

- `backend/app/config/settings.py` — campo `ai_keys_secret` (env
  `FLUXIUM_AI_KEYS_SECRET`); env vars Ollama mantêm papel residual de seed
- `backend/app/features/ai_gateway/domain/entities.py` — `tenant_id`
  aditivo em `AIGenerationCommand`; `usage` aditivo em `ProviderGeneration`
- `backend/app/features/ai_gateway/schemas/responses.py` — campo de uso
  aditivo em `AIGenerationResponse`
- `backend/app/features/ai_gateway/service.py` — resolução por tenant via
  `ProviderResolver` injetado (A-1); escrita best-effort de uso (A-7)
- `backend/app/features/ai_gateway/protocols.py` — Protocol
  `ProviderResolver` (aditivo; `AIProvider` inalterado — NFR-MVP-008)
- `backend/app/features/ai_gateway/providers/ollama.py` — parameterização
  (A-5) + parsing de contagens de token
- `backend/app/features/ai_gateway/errors.py` — `AIProviderNotActiveError`
  (configuração ausente/inválida — RN-AI-004)
- `backend/app/features/ai_gateway/fakes.py` — fake de resolver (testes)
- `backend/app/workers/readiness_worker.py` — `build_service` (linhas
  102-117): corte D10 (resolver em vez de `OllamaProvider` fixo)
- `backend/app/features/readiness/router.py` — corte D10 (linhas 46-51) +
  rework de cache (A-8/R-4)
- `backend/app/main.py` — registro do router `ai_providers` (padrão linhas
  12-26)
- `backend/scripts/create_feature_indexes.py` — índices das 4 coleções
  (§1.11)
- `docker/docker-compose.infra.yml` — **apenas passagem** de
  `FLUXIUM_AI_KEYS_SECRET` (valor fora do arquivo versionado)
- `docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md`
  — vínculo ao seed do provedor default (REQ-AI-012/D14)

**Frontend:**

- `frontend/src/app/admin/page.tsx` — nova aba "Provedores de IA" (gating
  ADMIN; tenant-scoped com aviso de escopo — QO-002)
- `frontend/src/lib/authorization.ts` — gating da nova área (padrão
  `canManageMembers`)
- `frontend/src/lib/i18n.ts` — chaves novas (`aiProviders.*`)
- `frontend/src/features/audit/components/audit-table.tsx` — opção de
  recurso `ai_provider` no filtro (AC-AI-014)

**Preservados (NFR-MVP-010 — sem alteração):** suítes `test_ollama.py` (3),
`test_service.py` (5), `test_async_service.py`, `test_readiness_worker.py`
(2), `test_readiness_redis.py`; E2E baseline (`flow-01`..`flow-10`,
`overview.spec.ts`, `login.spec.ts`); `member-management.spec.ts`.

---

## 6. Testes Previstos (por critério de aceite)

> Padrões do projeto: unit com fake repository/provider
> (`backend/tests/unit/`); integração Mongo **opt-in**
> (`FLUXIUM_RUN_MONGO_INTEGRATION=1`, padrão `test_identity_members_mongo.py`);
> E2E Playwright com mock de API (padrão `member-management.spec.ts`,
> `frontend/tests/e2e/`); adapters novos testados com **mock de `httpx`**
> (mesmo padrão de `test_ollama.py`, que injeta `client`). Todo código/teste
> novo carrega marcadores `SDD: REQ-AI-###`/`SDD: AC-AI-###` (mesmo padrão
> dos marcadores `SDD:` da baseline). Vinculação final critério → teste na
> etapa `traceability` do run.

| Critério | Teste | Tipo |
|----------|-------|------|
| AC-AI-001 (listagem isolada por tenant; sem chave em claro) | `test_service.py`: listagem retorna apenas provedores do tenant (fake repo com dois tenants); response sem `api_key` — apenas `api_key_masked`; integração: isolamento em MongoDB real | unitário + integração |
| AC-AI-002 (não-ADMIN rejeitado — UI e API) | unit: cada papel não-ADMIN (`PRODUCT_MANAGER`, `CONTRIBUTOR`, `VIEWER`) → 403 nas 6 operações (padrão `require_roles`); integração: tenant alheio inacessível sem revelar dados; E2E: aba invisível/inacessível para não-ADMIN | unitário + integração + e2e |
| AC-AI-003 (criação válida; kind inválido/duplicado/`api_key` ausente rejeitados; chave criptografada) | `test_service.py`: criação com kind válido aparece na listagem; `kind` inválido → 422; nome duplicado no tenant → 409; `api_key` ausente → 422 (RN-AI-002: mínimo comum + placeholder `local-not-required` aceito para ollama); **modelo arbitrário aceito sem allowlist (RN-AI-003)** — incorporado via achado da validação independente (§9); `test_crypto.py`: ciphertext ≠ texto claro, decrypt reversível | unitário |
| AC-AI-004 (alteração auditada e vale para operações subsequentes) | unit: `PATCH` grava `updated_at/by`, emite `ai_provider.updated`; **teste dedicado R-4**: alterar config e a operação de IA seguinte usa a nova config (resolver reconstrói provider — sem cache congelado); integração: persistência | unitário + integração |
| AC-AI-005 (desativação sem exclusão; RN-AI-004) | unit: `deactivate` persiste `active=false` sem DELETE; histórico/auditoria preservados; seleção de provedor inativo → 409; operador sobre inativo → falha tipada com operação manual disponível (REQ-MVP-010) | unitário + integração |
| AC-AI-006 (seleção única; sem transição automática em falha) | unit: seleção concluída e auditada; **concorrência (R-16)**: duas seleções simultâneas → um único documento em uso (upsert atômico); falha do em uso → `AIProviderNotActiveError`/erro NFR-MVP-004 **sem** fallback para outro provedor | unitário + integração |
| AC-AI-007 (factory por kind; contrato `AIProvider`; propagação provider/model) | `test_registry.py`: cada `kind` resolve para o adapter correto a partir do cadastro; kind desconhecido → erro tipado; `test_anthropic.py`/`test_openai_compatible.py`/`test_ollama.py` (extensão): implementam `AIProvider` (httpx mock); propagação `provider`/`model` resolvidos na resposta (RN-AI-005) | unitário |
| AC-AI-008 (`api_key` obrigatória p/ todos os kinds; criptografia com env; rotação em runbook) | unit: `api_key` ausente → 422 para os três kinds; sem `FLUXIUM_AI_KEYS_SECRET` → erro de configuração tipado (fail-closed); evidência documental: seção de rotação no runbook (passo 8) | unitário + operacional |
| AC-AI-009 (nenhuma superfície expõe a chave em claro; masking) | varredura por substring da chave em: respostas de API (todas as 6 rotas), logs estruturados (capura de handler), mensagens de erro (inclusive teste de conexão — R-18); `test_crypto.py`: `mask` nunca retorna a chave | unitário |
| AC-AI-010 (teste de conexão: sucesso/falha com motivo; sem alterar estado; sem vazar credencial) | unit (httpx mock): sucesso → `{ok:true}`; indisponibilidade → `unavailable`; falha de autenticação → `auth_failed`; estado do provedor/seleção inalterado; timeout de 10 s; erro sem credencial; E2E: botão "Testar conexão" na UI com mock | unitário + e2e |
| AC-AI-011 (uso por provedor/modelo com tokens; custo com/sem preço — RN-AI-006) | unit: `usage` parseado por kind (Ollama `prompt_eval_count`/`eval_count`; OpenAI/Anthropic `usage` — httpx mock; H7 confirmada nos testes de contrato); registro em `ai_usage_records` com `correlation_id`; com preço na tabela → `cost_estimated` calculado + `price_source="table"`; sem preço → `cost_estimated=null` + indicação explícita de indisponibilidade (nunca inventado); falha de gravação de uso não derruba a operação | unitário + integração |
| AC-AI-012 (worker/router resolvem exclusivamente pelo cadastro; sem env como caminho; comportamento preservado com default semeado) | `test_readiness_worker_migration.py`: worker resolve pelo cadastro (fake repo); router síncrono idem; **grep de não regressão**: nenhuma leitura de `FLUXIUM_OLLAMA_*` nos consumidores após o corte; suítes `test_readiness_worker.py`/`test_async_service.py`/`test_readiness_redis.py` verdes sem alteração | unitário + integração |
| AC-AI-013 (bootstrap semeia default; worker nunca processa sem configuração; atrelado ao runbook F2) | unit do `seed_default_provider.py`: idempotente (re-execução não duplica); cria+seleciona o Ollama default; evidência operacional: walkthrough do runbook (seed → corte A-9 → drain) em ambiente limpo | unitário + operacional |
| AC-AI-014 (auditoria de criação/alteração/seleção/desativação consultável) | unit: cada operação emite evento via `AuditService` (padrão F1); metadados sem segredo; filtro `ai_provider` na UI de auditoria (componente); integração: eventos persistidos | unitário + integração + e2e |
| AC-AI-015 (aba "Provedores de IA" no `/admin`, gating ADMIN, listar/criar/escolher/testar/desativar; chave nunca no frontend; tenant-scoped) | E2E `provider-management.spec.ts` (padrão `member-management.spec.ts`): aba visível apenas para ADMIN; fluxo completo com mock de API; aviso de escopo tenant presente (QO-002); resposta mockada **sem** campo de chave (verificação de que o frontend nunca recebe texto claro); build/lint verdes | e2e + unitário (frontend) |

**Cobertura de não regressão transversal:** a suíte unitária existente do
backend e os E2E da baseline (`flow-01`..`flow-10`, `overview.spec.ts`,
`login.spec.ts`) devem permanecer verdes ao final de cada passo da ordem de
implementação (seção 7) — NFR-MVP-010, R-14.

---

## 7. Ordem de Implementação

> Passos ordenados com critério de verificação por passo. Cada passo de UI
> começa com a consulta a `node_modules/next/dist/docs/` (R-15;
> `frontend/AGENTS.md`). Nenhum passo cria requisitos nem altera a
> Specification; marcadores `SDD:` em todo código novo. A implementação
> global só inicia após `implementationPlan.approved` e `planValidation.approved`
> no run **e** a conclusão sem achado `blocking` não tratado do passo 1
> (D12; `sdd/docs/security-process.md` — precedente F1/F2 do pilar-1).

1. **Avaliação de segurança independente (`sdd-security`) sobre o desenho**
   — criptografia da chave-mestra (A-3), SSRF via `base_url` do ADMIN
   (R-10/R-17: scheme allowlist + bloqueio de metadata/link-local × Ollama em
   rede interna), masking/logs/erros (R-1/R-18), autorização tenant-scoped
   (R-11). Recomendação da specification §13 e decisão D12.
   *Verifica com*: relatório de avaliação sem achado `blocking` não tratado;
   **bloqueante** para os passos 2–10 (todo o código). `sdd-vulnerability`
   **não é acionado** nesta entrega (A-2: `httpx` puro, zero dependência
   nova — registrado; volta a ser obrigatório se um SDK for considerado).
2. **Backend — base do cadastro** — `settings.py` (`ai_keys_secret`),
   `domain/entities.py`, `crypto.py` (Fernet), `validation.py` (kind,
   `base_url`/SSRF, formato mínimo de `api_key`), `repository.py` (isolamento
   por tenant), `registry.py` (factory por kind). *Verifica com*:
   `test_crypto.py` + `test_validation.py` + `test_registry.py` verdes
   (AC-AI-003 parcial, AC-AI-007 parcial, AC-AI-008 parcial); suíte existente
   do backend verde.
3. **Backend — adapters e gateway** — parameterização do `OllamaProvider`
   (A-5) + parsing de contagens de token; `anthropic.py` e
   `openai_compatible.py` novos (httpx puro, timeout 120 s < lease 300 s —
   R-8); extensão aditiva de `entities.py`/`responses.py` (`tenant_id`,
   `usage`); `ProviderResolver` em `protocols.py`; `service.py` resolve por
   operação (A-1); `errors.py` (`AIProviderNotActiveError`); `fakes.py`.
   *Verifica com*: `test_ollama.py` (3) e `test_service.py` (5) **sem
   alteração** verdes (NFR-MVP-010/R-14); `test_anthropic.py` +
   `test_openai_compatible.py` verdes com httpx mock (AC-AI-007; contratos de
   uso/H7 confirmados nos testes de contrato).
4. **Backend — API de gestão** — `service.py` (`list/create/update/
   deactivate/select/test-connection`), schemas com masking, `router.py`
   (6 endpoints, `require_roles(ADMIN)`, tenant dos claims), auditoria
   (REQ-AI-013), seleção atômica por tenant (A-4/R-16), teste de conexão sem
   alterar estado (REQ-AI-009). *Verifica com*: `test_service.py` (ai_providers)
   verde — AC-AI-001..006, AC-AI-009 (varredura de chave em respostas/erros/
   logs), AC-AI-010, AC-AI-014 (parcial); registro do router em `main.py`.
5. **Backend — integração MongoDB (opt-in)** —
   `test_ai_providers_mongo.py` com `FLUXIUM_RUN_MONGO_INTEGRATION=1`:
   isolamento cross-tenant (padrão `test_identity_members_mongo.py`),
   unicidade de seleção (concorrência — R-16), índices das 4 coleções
   criados por `create_feature_indexes.py`, persistência de auditoria.
   *Verifica com*: integração verde (AC-AI-001, AC-AI-002, AC-AI-006,
   AC-AI-014 integrais).
6. **Backend — migração dos consumidores (D10/A-9)** — corte em
   `readiness_worker.py:102-117` (`build_service` → resolver) e
   `router.py:46-51` (remoção do `lru_cache` do provider; A-8/R-4); escrita
   best-effort de uso em `ai_usage_records` + tabela de preços (A-7/RN-AI-006);
   cenários de transição (1)–(4) da Analysis §7 QO-003. *Verifica com*:
   `test_readiness_worker_migration.py` verde (AC-AI-011, AC-AI-012);
   `test_readiness_worker.py` (2), `test_async_service.py`,
   `test_readiness_redis.py` verdes sem alteração (R-14); verificação por
   grep: nenhum consumidor lê mais `FLUXIUM_OLLAMA_*` como configuração.
7. **Backend — seed e índices** — `seed_default_provider.py` (A-6/D14:
   idempotente, segredo via env/placeholder, papel residual das env vars
   Ollama) + extensão de `create_feature_indexes.py` (§1.11). *Verifica com*:
   testes do seed verdes (AC-AI-013 parcial — idempotência, criação+seleção);
   índices aplicados em ambiente de integração.
8. **Operação — runbooks e compose** —
   `runbook-ai-providers.md` (seed vinculado ao runbook F2 — sem segundo
   processo manual; **rotação da chave-mestra** D12; **janela de corte A-9**
   com drain — R-13); passagem de `FLUXIUM_AI_KEYS_SECRET` no
   `docker-compose.infra.yml` (valor **fora** do arquivo versionado);
   vínculo no `runbook-bootstrap.md` do pilar-1. *Verifica com*: walkthrough
   do runbook em ambiente limpo documentado (AC-AI-008 rotação, AC-AI-013
   integrais); `docker compose config` sem segredo versionado.
9. **Frontend — aba "Provedores de IA"** — **antes:** consultar
   `node_modules/next/dist/docs/` (R-15). `provider-service.ts`,
   `provider-management.tsx` (listar/criar/escolher/testar/desativar; aviso
   de escopo tenant — QO-002), aba em `admin/page.tsx` com gating ADMIN
   (`authorization.ts`), chaves i18n (`aiProviders.*`). *Verifica com*:
   `provider-management.spec.ts` verde (AC-AI-002 UI, AC-AI-010 UI,
   AC-AI-015) + build/lint do frontend sem erro; E2E baseline verdes;
   verificação de que nenhuma resposta mockada/real contém campo de chave.
10. **Frontend — filtro de auditoria** — opção `ai_provider` em
    `audit-table.tsx:12` + i18n (AC-AI-014 UI). *Verifica com*: teste de
    componente verde; filtro envia `resource=ai_provider` ao backend.
11. **Fechamento** — suíte completa verde (unit + integração opt-in + E2E);
    verificação de observabilidade (CorrelationId associado ao uso —
    NFR-MVP-007/REQ-AI-010); `planValidation` (Etapa 3) e `traceability`
    pelo orquestrador/validador. *Verifica com*: validação do plano contra
    Specification e Analysis (`sdd/core/lifecycle.md`, Etapa 3) e matriz de
    rastreabilidade preenchida (AC-AI-001..015 → testes).

---

## 8. Decisões Pendentes

> Questões herdadas da Specification §18 — nenhuma bloqueia a aprovação deste
> plano; afetam execução/ativação. Devem estar resolvidas (ou explicitamente
> aceitas como bloqueio) antes dos passos dependentes.

| Questão | Responsável | Status |
|---------|-------------|--------|
| **QO-001** — Política da tabela de preços: quem mantém e com que frequência (H7); escopo do piloto (tokens vs tokens+custo) | Product Owner (`tiagoBarbano`) | `aberta` — não bloqueia desenvolvimento (tokens medidos desde o passo 6; RN-AI-006 dá o comportamento provisório); bloqueia comprometer valor de custo ao piloto |
| **QO-002** — Confirmação final do comportamento tenant-scoped da aba (independente de workspace) com aviso de escopo na UI | Product Owner (`tiagoBarbano`) | `aberta` — plano adota tenant-scoped (§1.9); confirmação antes do passo 9 (detalhe final da UI) |
| **QO-003** — Janela de manutenção operacional para o corte A-9 (drain de jobs) | Product Owner, com Operação | `aberta` — estratégia definida (§1.7); janela a combinar antes do passo 8 (runbook) |
| **QO-004** — Validação de egress HTTPS do Docker local para Anthropic/OpenAI | Operação / Product Owner | `aberta` — pré-condição para **ativar** adapters cloud no piloto; não bloqueia código nem Ollama default (passos 3–7) |
| **QO-005** — Cenário/empresa concreta que valida a hipótese H1 | Product Owner (`tiagoBarbano`) | `aberta` — acompanhamento; sem implicação técnica |
| **Aprovação deste plano** — gates `implementationPlan` e `planValidation` do run | Responsável técnico (humano) + validador | `implementationPlan` **approved** (`tiagoBarbano`, 2026-12-23, commit `46d7303` + conversa); `planValidation` em aprovação humana — veredito da seção 9: **APTO** (42 âncoras conferidas, 0 achado bloqueante) |

**Restrições que persistem nesta entrega** (não são decisões pendentes, são
limites aprovados): D1–D15 permanecem (specification §16); RN-001..007 e
`NFR-MVP-001..010` da `mvp` aplicadas, não reescritas; REQ-MVP-010 (operação
manual) permanece como fallback; `pyproject.toml` sem mudança (A-2);
billing/allowlist/failover fora do escopo (specification §3.2); segredos fora
do banco, do compose versionado e do frontend (NFR-MVP-005, NFR-AI-001/002).

---

## Registro de governança desta etapa

- Este plano **não registra gates nem aprovações** e **não altera** o run
  `cadastro-provedores-ia` (a vinculação do artefato `implementationPlan` e a
  transição de etapa cabem ao orquestrador).
- A Specification e a Analysis são os artefatos normativos vinculados; este
  plano não as duplica nem as substitui e não cria requisitos.
- Pré-requisitos de processo registrados (não são gates desta etapa):
  avaliação `sdd-security` do desenho **antes do código** (passo 1 — D12);
  `sdd-vulnerability` dispensado nesta entrega (A-2: `httpx` puro; obrigatório
  se um SDK for considerado).
- Ao concluir, a etapa `implementationPlan` **aguarda pedido de aprovação
  humana** (`control.py request cadastro-provedores-ia implementationPlan`,
  acionado pelo orquestrador); somente uma confirmação humana permite marcar
  `approved`. A aprovação do plano não substitui a aprovação da validação
  (`planValidation`) nem autoriza implementar (`sdd/core/lifecycle.md`).

## Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-23 | Criação do plano (rascunho) a partir da specification e da análise aprovadas (`REQ-AI-001..014`, `AC-AI-001..015`, `RN-AI-001..007`, `NFR-AI-001/002`, `QO-001..005`; D1–D15), resolução das alternativas A-1..A-10 da Analysis, consolidação técnica de QO-001..005, riscos herdados R-1..R-14 + novos R-15..R-18, desenho por requisito, testes por AC e ordem de implementação com passo 1 bloqueante (`sdd-security`); nenhum gate criado; run não alterado; nenhum código alterado | sdd-implementation (agente) via sessão orquestradora |
| 2026-12-23 | Validação independente (seção 9): critérios da Etapa 3 confirmados, 42 âncoras de código conferidas diretamente no repositório (todas consistentes), matriz AC→teste conferida, R-1..R-18 mapeados, veredito **APTO**; achados 1 INFO (redação do status — corrigida pelo orquestrador), 1 LOW (RN-AI-003 sem caso de teste explícito na linha AC-AI-003 — incorporado aos passos 2/4), 2 INFO cosméticos | sdd-quality-audit (agente) via sessão orquestradora |
| 2026-12-23 | Ajuste de redação do cabeçalho e da linha "Aprovação deste plano" para refletir o estado canônico do run (`implementationPlan` approved; `planValidation` em aprovação humana) | orquestrador |

---

## 9. Validação do plano (planValidation, 2026-12-23)

Comparação formal deste plano (artefato comitado em `46d7303`, 717 linhas)
com a `specification.md` aprovada, com o mapa de impactos da `analysis.md` e
com as decisões D1–D15 do `discovery-brief.md` (v0.3
`APPROVED_FOR_DELIVERY`), conforme a Etapa 3 do `sdd/core/lifecycle.md`.
Pré-condição confirmada somente leitura no run `cadastro-provedores-ia`:
`specification`, `analysis` e `implementationPlan` = `approved` (2026-12-23,
`tiagoBarbano`) e `planValidation` = `in_progress`; árvore de trabalho limpa
sobre `dad3a59`. Esta validação é **independente**: não registra gates,
aprovações nem transições de run; somente esta seção foi preenchida, por
instrução do orquestrador — nenhum código, run ou outro documento foi
alterado.

### 9.1 Metodologia

- **Fontes lidas integralmente**: `AGENTS.md`, `sdd/docs/ai/instructions.md`,
  `sdd/core/lifecycle.md` (Etapa 3), `sdd/agents/sdd-quality-audit.agent.md`
  (papel, severidades e envelope), este plano, a specification (gates
  `specification`/`analysis`/`implementationPlan` aprovados), a analysis, o
  discovery brief (D1–D15, H7, ressalvas do Reviewer) e a seção 9 do
  precedente `pilar-1-fechar-piloto/implementation-plan.md` (formato).
- **Verificações executadas** (somente leitura, 2026-12-23): (a) critérios da
  Etapa 3 do lifecycle (§9.2); (b) cobertura de REQ-AI-001..014, RN-AI-001..007
  e NFR-AI-001/002 (§9.3); (c) aderência a D1–D15 e ausência de escopo extra
  (§9.3/§9.4); (d) regras de negócio (§9.5); (e) resolução das alternativas
  A-1..A-10 da analysis §6 (§9.6); (f) riscos R-1..R-18, limites e lacunas
  (§9.7); (g) matriz AC→teste (§9.8); (h) consistência interna do plano;
  (i) **amostragem de ~40 âncoras de código citadas pelo plano conferidas
  diretamente no repositório** (§9.9); (j) pré-condições do run e estado do
  git (confirmados acima).
- **Severidade** dos achados conforme `sdd/agents/sdd-quality-audit.agent.md`
  (CRITICAL/HIGH/MEDIUM/LOW/INFO); bloqueio é decisão humana independente de
  severidade (`sdd/docs/security-process.md` §4).

### 9.2 Critérios do lifecycle (Etapa 3)

| Critério | Resultado | Evidência |
|---|---|---|
| Todos os requisitos estão cobertos | Sim | §9.3 (REQ-AI-001..014 + RN-AI-001..007 + NFR-AI-001/002 e NFR-MVP aplicáveis) |
| Nenhuma funcionalidade extra será implementada | Sim | §9.4 |
| Nenhuma regra de negócio foi omitida | Sim | §9.5 |
| Alternativas técnicas e trade-offs relevantes considerados (ou não aplicabilidade justificada) | Sim | §9.6 (as 10 alternativas A-1..A-10 da analysis §6, todas resolvidas) |
| Riscos, limites e mitigações registrados, com lacunas e responsáveis explícitos | Sim | §9.7 (R-1..R-18, limites da §4 do plano, QO-001..005 com responsáveis) |
| Critérios de aceite mapeados a testes (verificação adicional da entrega) | Sim | §9.8 (AC-AI-001..015) |
| Verificação por amostragem contra o código real | Sim | §9.9 (~40 âncoras conferidas, todas consistentes) |
| Divergências | Nenhuma bloqueante | §9.10 (1 LOW + 3 INFO) |

### 9.3 Cobertura requisito → plano → evidência

| Requisito | Cobertura no plano | Evidência |
|---|---|---|
| REQ-AI-001 (listagem tenant-scoped, sem chave em claro) | Sim | §1.1 (`list_providers` com masking; repositório sempre filtrado por `tenant_id`), §1.10 (`GET /ai-providers`), §1.11 (`ai_providers`); teste AC-AI-001 (§6) |
| REQ-AI-002 (criação com kind/base_url/modelo/chave; D2/D6/D8) | Sim | §1.1 (`create_provider`; 3 kinds; modelo livre RN-AI-003; `api_key` obrigatória p/ todos os kinds — RN-AI-002 com mínimo comum + placeholder A-10), §1.10 (`POST`); testes AC-AI-003/008 |
| REQ-AI-003 (alteração auditada; vale p/ operações subsequentes) | Sim | §1.1 (`update_provider`; auditoria), §1.3/§1.7 (A-8: sem cache de provider — R-4; REQ-AI-003 é a justificativa registrada de A-8), §1.10 (`PATCH`); teste dedicado R-4 em AC-AI-004 |
| REQ-AI-004 (desativação sem exclusão; RN-AI-004/007) | Sim | §1.1 (`deactivate_provider`; sem DELETE; `active`), §1.2 (falha tipada até nova seleção), §1.10 (`/deactivate`); teste AC-AI-005 |
| REQ-AI-005 (seleção única; sem fallback — D7) | Sim | §1.2 (A-4: coleção `ai_provider_selections`, 1 doc/tenant, upsert atômico; sem fallback/retry; NFR-MVP-004 + REQ-MVP-010 preservados), §1.10 (`/select`); teste AC-AI-006 |
| REQ-AI-006 (adapters por kind com factory/registry; NFR-MVP-004/008) | Sim | §1.3 (`registry.py` `build_provider`; `OllamaProvider` parameterizado A-5; `AnthropicProvider`/`OpenAICompatibleProvider` novos sobre httpx — A-2; timeout 120 s < lease 300 s — R-8; Protocol `AIProvider` inalterado); testes AC-AI-007 |
| REQ-AI-007 (criptografia reversível; env; D12) | Sim | §1.4 (Fernet; `FLUXIUM_AI_KEYS_SECRET`; fail-closed; fora do banco/compose versionado; rotação em runbook — passo 8); A-3 registra HKDF por tenant como evolução; testes AC-AI-008 |
| REQ-AI-008 (masking; não eco em logs/erros/frontend) | Sim | §1.4 (`api_key_masked`; varredura por substring em respostas/erros/logs — AC-AI-009; R-18 httpx); §1.9 (chave nunca chega ao frontend) |
| REQ-AI-009 (teste de conexão — D13) | Sim | §1.5 (`POST /ai-providers/{id}/test-connection`; motivo sem credencial; não altera estado; timeout 10 s); teste AC-AI-010 |
| REQ-AI-010 (observabilidade de uso — D9; H7) | Sim | §1.6 (A-7: `ai_usage_records` best-effort; `ai_model_prices` manual; tokens sempre; custo só com preço — RN-AI-006; `correlation_id` + provider/model resolvidos — RN-003/RN-AI-005); QO-001 consolidada (§3); teste AC-AI-011 |
| REQ-AI-011 (migração total — D10) | Sim | §1.7 (A-9: seed-first + resolução dinâmica por job + drain; pontos de corte `readiness_worker.py:102-117` e `router.py:46-51`; payload já carrega `tenant_id` — `async_service.py:45`; cenários (1)–(4) da Analysis §7 QO-003 cobertos no passo 6; env vars com papel residual de seed — D14); teste AC-AI-012 |
| REQ-AI-012 (seed no bootstrap — D14; runbook F2) | Sim | §1.8 (A-6: `seed_default_provider.py` idempotente; segredo via env/placeholder — padrão `seed_first_admin.py`; atrelado ao runbook F2 sem segundo processo manual); teste AC-AI-013 |
| REQ-AI-013 (auditoria dos eventos de gestão) | Sim | §1.9 (4 eventos via `AuditService` padrão F1; metadados sem segredo); §1.10; teste AC-AI-014 |
| REQ-AI-014 (UI "Provedores de IA" no `/admin` — D5/D11) | Sim | §1.9 (aba tenant-scoped com aviso de escopo — QO-002; gating ADMIN; padrão `member-management.tsx`; i18n; restrição R-15 `node_modules/next/dist/docs/`); teste AC-AI-015 |
| RN-AI-001..007 | Sim | §9.5 abaixo |
| NFR-AI-001/002 | Sim | §1.4 (criptografia em repouso; masking transversal — API/UI/logs/erros) |
| NFR-MVP-001/002/004/005/007/008/010 (herdados) | Sim | §4 (limites), §5.2 (suítes preservadas), §6 (isolamento/autorização/testes): 001 (§1.1/§1.11), 002 (§1.9), 004 (§1.3/§1.7), 005 (§1.4/§1.9), 007 (§1.6), 008 (§1.0/§1.3), 010 (§5.2/§6) |

Todos os 14 requisitos funcionais, as 7 regras novas, os 2 NFRs novos e os
NFR-MVP aplicáveis estão cobertos; nenhum requisito novo foi criado pelo
plano (as decisões D1–D15 permanecem na Specification; o plano decide apenas
questões técnicas).

### 9.4 Escopo extra

Nenhuma funcionalidade extra será implementada:

- **As 4 coleções novas** (`ai_providers`, `ai_provider_selections`,
  `ai_model_prices`, `ai_usage_records` — §1.11) correspondem uma a uma aos
  dados da specification §10; nenhum campo/coleção além do previsto.
- **Itens registrados como evolução/condição, não entregues**: derivação por
  tenant (HKDF — A-3), `scripts/rotate_ai_keys.py` (opcional na 1ª entrega,
  condição da avaliação `sdd-security` — §1.4), KMS/Vault e rotação
  automática (D12).
- **Exclusões explícitas e verificadas**: fallback/retry entre provedores
  (D7/RN-AI-001), allowlist de modelos (D8/RN-AI-003), billing completo,
  failover e integração específica com GitHub Copilot (D4: `openai_compatible`
  cobre o caso "Copilot" do PO) — todos fora do escopo (specification §3.2;
  §4 "Limites" do plano); convivência env × cadastro excluída por D10 (§2 A-9).
- **`sdd-vulnerability` dispensado com justificativa registrada** (A-2:
  `httpx` puro, zero dependência nova; volta a ser obrigatório se um SDK for
  considerado — §2/§7 passo 1/R-6), em vez de ser omitido silenciosamente.

### 9.5 Regras de negócio

| Regra | Onde o plano a trata |
|---|---|
| RN-AI-001 (seleção única; sem fallback) | §1.2 (A-4: índice único `tenant_id` + upsert atômico; falha segue NFR-MVP-004 sem transição automática); teste AC-AI-006 (incl. concorrência R-16) |
| RN-AI-002 (`api_key` obrigatória p/ todos os kinds) | §1.1 (A-10: mínimo comum + placeholder `local-not-required` documentado; não reverte D6); testes AC-AI-003/008 |
| RN-AI-003 (modelo livre) | §1.1 (entidade `model` livre; sem allowlist em nenhum ponto do desenho); AC-AI-003 — ver achado §9.10 nº 2 (caso de teste explícito recomendado) |
| RN-AI-004 (somente ativos em uso/selecionáveis) | §1.1 (`AIProviderNotActiveError` 409 na seleção), §1.2/§1.7 (falha tipada na resolução até nova seleção; operação manual preservada); teste AC-AI-005 |
| RN-AI-005 (provider/model resolvidos propagados) | §1.3 (propagação `ProviderGeneration` → resposta → assessment, como hoje); §1.6 (uso registrado com provider/model); teste AC-AI-007 |
| RN-AI-006 (custo só com preço; nunca inventado) | §1.6 (`cost_estimated=null` + "custo indisponível" explícito; `price_source`); teste AC-AI-011 |
| RN-AI-007 (desativação não exclui; histórico/auditoria preservados) | §1.1 (`active`; sem DELETE; seleção não apagada — histórico); teste AC-AI-005 |
| RN-001..007 e NFR-MVP-001..010 da `mvp` | §4 "Limites": permanecem válidas, aplicadas não reescritas; RN-002 (base da RN-AI-006) e RN-003 (base da RN-AI-005) referenciadas explicitamente |

Nenhuma regra de negócio omitida.

### 9.6 Alternativas e trade-offs

As 10 alternativas técnicas da analysis §6 foram todas resolvidas na seção 2
do plano, com trade-offs registrados:

| Alternativa (analysis §6) | Resolução no plano |
|---|---|
| A-1 ponto de resolução do provider | (a) `ProviderResolver` injetado no `AIGatewayService`, resolução por operação, `tenant_id` aditivo no command; (b)/(c) descartadas com justificativa (duplicação/sem ganho) |
| A-2 base dos adapters | `httpx` puro (zero dependência nova; dispensa `sdd-vulnerability` nesta entrega — R-6); SDK descartado com gatilho de retorno do `sdd-vulnerability` |
| A-3 derivação da chave de criptografia | chave-mestra única Fernet (alinhada a D12 e ao precedente JWT); HKDF por tenant registrado como evolução condicionada a achado do `sdd-security` |
| A-4 modelagem do "em uso" | coleção dedicada com upsert atômico; flag booleana com índice parcial descartada (exigiria transação multi-documento) |
| A-5 reuso do `OllamaProvider` | parameterização com defaults que preservam o legado; injeção de `client` mantida (`test_ollama.py` válido) |
| A-6 seed do default | script dedicado atrelado ao runbook F2; extensão de `seed_first_admin.py` descartada (mais claro separado; padrão de segredo/herança respeitado) |
| A-7 registro de uso | coleção nova `ai_usage_records` + tabela `ai_model_prices`; reuso do `AuditService` para dado operacional descartado (separação trilha × dado operacional) |
| A-8 rework do `lru_cache` | cachear apenas repositórios/resolver; provider por operação (REQ-AI-003/R-4) |
| A-9 estratégia de corte | seed-first + resolução dinâmica + drain; big-bang descartado (jobs `RUNNING` órfãos — sem re-enfileiramento); convivência env excluída por D10 |
| A-10 formato/placeholder da `api_key` | mínimo comum + placeholder reconhecido `local-not-required`; regex de vendor descartada (falsa segurança; D6 preservado) |

As decisões são técnicas e não promovem preferências a requisitos de produto
(`sdd/core/lifecycle.md`, Etapa 2). Nenhuma alternativa crítica omitida.

### 9.7 Riscos, limites e lacunas

- Os **14 riscos da analysis §5** estão todos presentes na §4 do plano
  (R-1..R-14, correspondência um-a-um), com mitigação atualizada pelas
  decisões do plano e severidade registrada. O plano acrescenta 4 riscos
  (R-15..R-18) com mitigação e responsável.
- **Limites desta entrega** registrados (§4 do plano): RN/NFR da `mvp`
  permanecem; REQ-MVP-010 como fallback operacional; billing/allowlist/
  failover fora (D7/D8); `pyproject.toml` sem mudança (A-2); segredos fora
  do banco, do compose versionado e do frontend.
- **Lacunas/decisões pendentes com responsável explícito** (§8): QO-001..005
  — todas atribuídas (PO/Operação), nenhuma bloqueia a aprovação do plano;
  afetam execução/ativação (preço ao piloto — QO-001; detalhe final da UI —
  QO-002; janela de manutenção — QO-003; egress HTTPS — QO-004; cenário H1 —
  QO-005). QO-003 tem estratégia definida (A-9) e cenários de transição
  mapeados (Analysis §7 itens (1)–(4)).
- **Passo 1 bloqueante**: a avaliação `sdd-security` do desenho precede todo
  o código (passos 2–10), conforme D12 e `sdd/docs/security-process.md`; a
  qualificação SSRF × Ollama interno (R-10/R-17) é explicitamente objeto
  dessa avaliação. Nenhuma lacuna crítica impede a aprovação desta etapa.

### 9.8 Critérios de aceite → testes

Os 15 critérios de aceite estão mapeados na matriz da seção 6 (critério →
teste → tipo), cobrindo unitários com fake repository/provider, integração
MongoDB opt-in (`FLUXIUM_RUN_MONGO_INTEGRATION=1`, padrão
`test_identity_members_mongo.py`), E2E Playwright com mock de API (padrão
`member-management.spec.ts`) e evidência operacional documental (AC-AI-008
rotação, AC-AI-013 walkthrough):

- AC-AI-001..006 → cadastro/seleção (isolamento por tenant, autorização,
  criação, alteração com teste dedicado R-4, desativação, seleção única com
  concorrência);
- AC-AI-007/008 → factory por kind + criptografia/placeholder/rotação;
- AC-AI-009/010 → varredura de chave em todas as superfícies (incl. R-18) e
  teste de conexão sem estado/credencial;
- AC-AI-011 → uso/tokens/custo com e sem preço (H7 confirmada nos testes de
  contrato);
- AC-AI-012/013 → migração dos consumidores (grep de não regressão de
  `FLUXIUM_OLLAMA_*`) e seed idempotente atrelado ao runbook F2;
- AC-AI-014/015 → auditoria consultável + filtro `ai_provider` e aba
  `/admin` com gating e aviso de escopo tenant (QO-002).

Marcadores `SDD:` planejados em todo código/teste novo e cobertura de não
regressão transversal declarada (suítes `test_ollama.py` (3),
`test_service.py` (5), `test_readiness_worker.py` (2), `test_async_service.py`,
`test_readiness_redis.py` + E2E baseline — existência e contagens confirmadas
na amostragem §9.9). Única ressalva: caso explícito de "modelo livre" para
RN-AI-003 não enumera na linha AC-AI-003 da matriz — achado LOW (§9.10 nº 2),
não bloqueante.

### 9.9 Verificação por amostragem contra o código real

Foram conferidos diretamente no repositório (~40 âncoras citadas pelo plano
e pela analysis, 2026-12-23, somente leitura); **todas consistentes**:

| # | Âncora | Citação no plano | Resultado |
|---|--------|------------------|-----------|
| 1 | `ai_gateway/protocols.py:8-12` | Porta `AIProvider` estável (NFR-MVP-008) | Consistente |
| 2 | `ai_gateway/domain/entities.py:5-13` | `AIGenerationCommand` sem `tenant_id` (extensão aditiva A-1) | Consistente |
| 3 | `ai_gateway/domain/entities.py:16-20` | `ProviderGeneration` sem `usage` (extensão §1.6) | Consistente |
| 4 | `ai_gateway/schemas/responses.py:6-15` | `AIGenerationResponse` sem campo de uso | Consistente |
| 5 | `ai_gateway/providers/ollama.py:18` | timeout 120,0 s (R-8: < lease 300 s) | Consistente |
| 6 | `ai_gateway/providers/ollama.py:53-58` | parsing usa só `response`/`model`; contagens de token descartadas (A-5/QO-001) | Consistente |
| 7 | `ai_gateway/providers/ollama.py:20,30-33` | `Settings` embutida no construtor; `client` injetável (R-4; A-5) | Consistente |
| 8 | `ai_gateway/service.py` | serviço com provider único fixo (ponto de corte A-1) | Consistente |
| 9 | `ai_gateway/errors.py` | `AIProviderError`/`AIProviderTimeoutError`; não há `AIProviderNotActiveError` (novo em §5.2) | Consistente |
| 10 | `ai_gateway/fakes.py` | fakes existentes p/ testes (§5.2) | Consistente |
| 11 | `config/settings.py:24-25` | `ollama_base_url`/`ollama_model` (env vars — papel residual de seed, D14) | Consistente |
| 12 | `config/settings.py:27-31` | campos de segredo JWT (precedente de A-3/D12) | Consistente |
| 13 | `config/settings.py:59-61` | `@lru_cache` em `get_settings` (A-8/R-4) | Consistente |
| 14 | `workers/readiness_worker.py:102-117` | `build_service` instancia `AIGatewayService(OllamaProvider())` (linha 116) — ponto de corte D10 | Consistente |
| 15 | `workers/readiness_worker.py:128-131` | lease padrão 300 s (R-8) | Consistente |
| 16 | `features/readiness/router.py:46-51` | `lru_cache` da dependência do provider (ponto de corte A-8/R-4) | Consistente |
| 17 | `features/readiness/router.py:96-112` | retry manual de job `RUNNING` (A-9 drain) | Consistente |
| 18 | `features/readiness/async_service.py:45` | payload do job já carrega `tenant_id` (A-9, sem mudança de payload) | Consistente |
| 19 | `shared/jobs/redis.py:85-115` | `find_pending` vê só `PENDING`; sem re-enfileiramento automático (A-9/R-13) | Consistente |
| 20 | `shared/auth/auth_model.py:8-12` | `UserRole` (ADMIN/PRODUCT_MANAGER/CONTRIBUTOR/VIEWER — AC-AI-002) | Consistente |
| 21 | `shared/auth/auth_model.py:19` | `IdentityClaims.tenant_id` (D11) | Consistente |
| 22 | `shared/auth/authorization.py:10-11` | `require_roles` (padrão F1 — D5) | Consistente |
| 23 | `shared/audit/service.py` | `AuditService` aceita provider/model/correlation (REQ-AI-013) | Consistente |
| 24 | `shared/audit/repository.py:53` | índice composto de auditoria (REQ-AI-013) | Consistente |
| 25 | `backend/app/main.py:12-26` | padrão de registro de routers (§1.10) | Consistente |
| 26 | `backend/app/main.py` | sem hook de lifespan/startup (índices via scripts — §1.11; grep vazio) | Consistente |
| 27 | `docker/docker-compose.infra.yml:37` | backend aponta `http://ollama:11434` (R-10/R-17/QO-004) | Consistente |
| 28 | `docker/docker-compose.infra.yml:40` | precedente de passagem de segredo JWT (§1.8) | Consistente |
| 29 | `backend/pyproject.toml:8` | `httpx>=0.28,<1.0` presente (A-2) | Consistente |
| 30 | `backend/pyproject.toml:10` | `cryptography>=44,<46` presente (Fernet §1.4) | Consistente |
| 31 | `backend/scripts/seed_first_admin.py` | segredo via env/getpass, nunca argv (precedente A-6) | Consistente |
| 32 | `backend/scripts/create_feature_indexes.py` | script de índices existente (§1.11) | Consistente |
| 33 | `frontend/src/app/admin/page.tsx` | página `/admin` existente (REQ-AI-014) | Existe |
| 34 | `frontend/src/features/admin/components/member-management.tsx` + `services/member-service.ts` | padrões citados em §1.9 | Existem |
| 35 | `frontend/src/features/audit/components/audit-table.tsx:12` | filtro de recursos da auditoria (AC-AI-014) | Consistente |
| 36 | `frontend/src/lib/authorization.ts`, `frontend/src/lib/i18n.ts` | padrões `canManageMembers`/`admin.*` (§1.9) | Existem |
| 37 | `frontend/AGENTS.md` + `frontend/node_modules/next/dist/docs/` | restrição de processo R-15 | Existem |
| 38 | Suítes preservadas: `test_ollama.py` (3 testes), `test_service.py` (5), `test_readiness_worker.py` (2), `test_async_service.py`, `test_readiness_redis.py` | contagens citadas em §5.2/R-14 | Existem; contagens conferem |
| 39 | `backend/tests/integration/test_identity_members_mongo.py` | padrão de integração opt-in (§6/passo 5) | Existe |
| 40 | E2E baseline: `flow-01`..`flow-10` (em subdiretórios `workspace/`, `initiatives/`, `readiness/`), `readiness/overview.spec.ts`, `auth/login.spec.ts`, `admin/member-management.spec.ts` (17 specs no total) | lista de não regressão (§5.2/§6) | Todas existem |
| 41 | `docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md` | runbook F2 (REQ-AI-012/D14) | Existe |
| 42 | `sdd/docs/security-process.md` | pré-requisito de processo (D12; passo 1) | Existe (§1–§7) |

Nenhuma inconsistência entre as âncoras citadas e o código foi encontrada. O
plano está vinculado ao commit `46d7303` (artefato do run) e a árvore estava
limpa sobre este arquivo no momento da validação.

### 9.10 Achados encontrados

**Nenhuma divergência bloqueante, crítica, alta ou média.** Achados:

1. **INFO** — Estado de redação defasado em relação ao run: o cabeçalho
   ("Status: rascunho — etapa `implementationPlan` `in_progress`") e a última
   linha da §8 ("aguardando pedido de aprovação humana") descrevem o estado
   de redação do plano, mas o run `cadastro-provedores-ia` registra
   `implementationPlan` = `approved` (2026-12-23, `tiagoBarbano`, evidência
   commit `46d7303`) e `planValidation` = `in_progress`. Conforme `AGENTS.md`,
   o run é canônico; esta validação considerou o estado do run. O ajuste de
   redação dos documentos é atribuição do orquestrador, fora do escopo desta
   etapa (mesma observação do precedente pilar-1 §9.9 nº 2). Sem ação.
2. **LOW** — RN-AI-003 (modelo livre — D8) não tem caso de teste **explícito**
   na linha AC-AI-003 da matriz da seção 6 (a linha cobre kind válido/
   inválido, duplicidade e `api_key`), embora a specification vincule
   RN-AI-003 a AC-AI-003 (§19.1) e o AC-AI-003 mencione "modelo livre". O
   risco é estruturalmente baixo (não há allowlist em nenhum ponto do
   desenho), mas recomenda-se acrescentar o caso "modelo arbitrário aceito"
   aos testes do passo 2 (`test_validation.py`) ou passo 4. Não bloqueia a
   aprovação; vinculação final na etapa `traceability`.
3. **INFO** — A §7 declara o passo 1 (`sdd-security`) "bloqueante para os
   passos 2–10 (todo o código)", mas o passo 8 é operacional (runbooks/
   compose), não código. Bloquear também o passo 8 é **mais estrito** que o
   mínimo exigido por D12 (conservador), não é lacuna. Sem ação.
4. **INFO** — A nomenclatura da baseline E2E na §5.2/§6 (`flow-01`..`flow-10`,
   `overview.spec.ts`, `login.spec.ts`, `member-management.spec.ts`) não
   indica os subdiretórios reais (`workspace/`, `initiatives/`, `readiness/`,
   `auth/`, `admin/`); todos os arquivos citados foram localizados (§9.9
   nº 40). Meramente cosmeticamente impreciso; sem ação.

### 9.11 Conclusão

**Apto** para prosseguimento da etapa `planValidation`: todos os critérios da
Etapa 3 do lifecycle foram confirmados, não há inconsistências que interrompam
a implementação (`sdd/core/lifecycle.md`: "Caso exista qualquer inconsistência,
interrompa a implementação" — nenhuma foi encontrada) e este plano está
alinhado à Specification aprovada, ao mapa de impactos da Analysis e às
decisões D1–D15 do Discovery Brief. Os achados (§9.10) são informativos ou de
severidade baixa, com recomendação endereçada à implementação/traceability,
não à aprovação desta etapa.

Próximo passo (atribuição do orquestrador/humano, **não** executado por esta
validação): vincular esta seção como evidência e submeter `planValidation` a
pedido de aprovação humana (`sdd/scripts/control.py request
cadastro-provedores-ia planValidation`); somente confirmação humana autoriza
`planValidation.approved`. A implementação só inicia após essa aprovação **e**
a conclusão do passo 1 (`sdd-security`) sem achado `blocking` não tratado
(D12). Esta seção não registra gate, aprovação nem transição de run.

> Validador: agente de validação independente do plano (sdd-quality-audit),
> 2026-12-23 — leitura de: `AGENTS.md`, `sdd/docs/ai/instructions.md`,
> `sdd/core/lifecycle.md` (Etapa 3), specification, analysis, discovery brief,
> este plano, precedente `pilar-1-fechar-piloto/implementation-plan.md` §9 e
> amostragem direta do código (somente leitura).
