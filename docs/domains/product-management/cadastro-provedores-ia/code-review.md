# Code Review — `cadastro-provedores-ia`

> **Domínio:** `product-management` • **Feature:** `cadastro-provedores-ia`
> **Run SDD:** `docs/plan/sdd-runs/cadastro-provedores-ia.json` (etapa `codeReview`
> **não iniciada** no momento desta revisão — `testing` `completed`; este
> relatório é evidência e **não registra gate nem altera o run**).
>
> **Entradas recebidas:** specification aprovada (gate 2026-12-23, `tiagoBarbano`),
> security-assessment (veredito APTO condicional, SEC-001..SEC-010), plano de
> implementação aprovado (gate 2026-12-23), runbook-ai-providers.md, traceability,
> diff dos commits da entrega (`9f77e09` passos 2-4, `042d3b2` passos 5-7,
> `f78c4fb` passos 9-10, `bf71fd5` passo 8) sobre a baseline `258d9a1` — código e
> testes lidos diretamente nas fontes.
>
> Revisão independente da etapa `codeReview`, conduzida sem o histórico da
> conversa de implementação. **Nenhum código de produção foi alterado, nenhum
> commit criado e o run não foi modificado** (árvore git limpa ao final; HEAD
> verificado `062027f`). A aprovação é decisão humana registrada no run.

---

## 1. Escopo

Revisão do DIFF completo da entrega (63 arquivos, +7409/−64 entre `258d9a1..HEAD`,
excluindo commits documentais) contra:

1. **Specification aprovada** — REQ-AI-001..014, RN-AI-001..007, NFR-AI-001/002,
   AC-AI-001..015, decisões D1–D15 (QO-001..005 consolidadas).
2. **Plano de implementação** — §1 (arquitetura, alternativas A-1..A-10), §7
   (ordem de passos 1–10), riscos R-1..R-18.
3. **Security assessment** — SEC-001..SEC-010: SEC-001/002 exigiam tratamento
   **antes do código** (passo 4); SEC-004..010 durante a implementação.
4. **Standards do repo** — `sdd/standards/quality/code-review.md` e
   `definition-of-done.md`; formato seguido do precedente
   `pilar-1-fechar-piloto/reviews/pilar-1-independent-review.md`.

Foram revisados **os diffs dos quatro commits** (não só o estado final), com
verificação de que as **suítes imutáveis não foram alteradas** e de que os
contratos legados (`model_dump()` do gateway, `AIGatewayService(provider)`,
`OllamaProvider()` default) permanecem válidos.

## 2. Metodologia e evidências reexecutadas

- **Leitura integral** do código novo (`backend/app/features/ai_providers/` —
  crypto, validation, repository, registry, service, router, schemas, domain;
  `backend/app/features/ai_gateway/` — providers ollama/anthropic/openai_compatible,
  common, service, resolver, protocols, errors; pontos de corte D10 em
  `workers/readiness_worker.py` e `features/readiness/router.py`; scripts
  `seed_default_provider.py`, `rotate_ai_keys_secret.py`,
  `create_feature_indexes.py`; `docker/docker-compose.infra.yml`; frontend
  `provider-management.tsx`, `provider-service.ts`, `admin/page.tsx`,
  `audit-table.tsx`, `authorization.ts`, `types/api.ts`).
- **Suítes reexecutadas nesta revisão:**
  - Backend completo: `uv run python -m pytest tests -q` → **449 passed,
    20 skipped** (skips = integrações opt-in sem MongoDB; unit isolada:
    **446 passed**, confere com a evidência do run).
  - Frontend **não reexecutado** (validado pelo orquestrador: 446 unit / 19 /
    24 E2E verdes); confirmado por amostragem — specs E2E lidas, tipos/i18n
    conferidos.
- **Suítes imutáveis verificadas como NÃO alteradas** (`git diff 258d9a1..HEAD`
  sobre os arquivos): `tests/unit/features/ai_gateway/test_ollama.py`,
  `tests/unit/features/ai_gateway/test_service.py` (gateway),
  `tests/unit/test_readiness_worker.py`, `tests/unit/test_async_service.py`,
  `tests/unit/test_readiness_redis.py` — **todos intactos e verdes**. Todos os
  arquivos de teste da entrega são novos (adições; nenhum existente modificado).
- **Verificações estáticas:** grep de `assert_resolved_endpoint_safe`,
  `AIKeyDecryptionError`, `DuplicateKeyError`, TODO/FIXME/placeholder;
  ausência de dependências novas (`pyproject.toml`/`uv.lock`/`package.json`
  intactos — `httpx` e `cryptography` já existentes); marcadores `SDD:` presentes
  em todos os arquivos novos; segredos apenas via env (compose renderiza
  `${FLUXIUM_AI_KEYS_SECRET:-}` nos dois serviços, sem valor literal).

## 3. Conformidade com specification, plano e security assessment

### 3.1 Requisitos e ACs (amostragem normativa)

| Item | Status | Evidência |
|---|---|---|
| REQ-AI-001/002 (listar/criar tenant-scoped) | ✅ | `service.py:45-91`, `router.py:55-76`; validação de kind/base_url/api_key (`validation.py:49-67`); 409 duplicado + 422 inválido |
| REQ-AI-003/004/005 (atualizar/desativar/selecionar) | ✅ | `service.py:96-182`; seleção atômica `replace_one+upsert` (`repository.py:113-125`); sem exclusão física |
| REQ-AI-006/011 (factory por kind; resolução por operação) | ✅ | `registry.py:20-70` (sem cache — R-4); gateway resolve por comando (`ai_gateway/service.py:100-114`); D10 cortado nos dois pontos (`readiness_worker.py:129-146`, `readiness/router.py:64-79` — `lru_cache` removido) |
| REQ-AI-007/008, NFR-AI-001/002 (criptografia + masking) | ✅ | Fernet SHA-256 fail-closed (`crypto.py:35-51`); `LazyAPIKeyCipher` (`crypto.py:54-73`); masking `prefixo***` (`crypto.py:25-32`); resposta só com `api_key_masked` (`responses.py:7-21`); frontend nunca recebe chave em claro (E2E `not.toContain("api_key")`) |
| REQ-AI-009 (teste de conexão) | ✅ | `service.py:187-212` (timeout 10 s, motivo genérico, não altera estado); evento `ai_provider.tested` |
| REQ-AI-010, RN-AI-006, QO-001 (uso/preços) | ✅ | `MongoAIUsageRecorder` best-effort (`repository.py:185-214`); `estimate_cost` retorna `(None, None)` sem preço (`repository.py:160-179`); `ai_model_prices` sem rota de escrita (manual); `usage` com `exclude=True` — `model_dump()` legado intacto (`ai_gateway/schemas/responses.py`, teste `test_gateway_resolver.py:77-93`) |
| REQ-AI-012/AC-AI-013 (seed) | ✅ | `seed_default_provider.py` reutiliza o serviço (validação+cripto+auditoria), idempotente, exit codes documentados; walkthrough real no runbook §7 |
| REQ-AI-013/AC-AI-014 (auditoria) | ⚠️ | Eventos `ai_provider.created/updated/selected/deactivated/tested` sem segredo (`service.py:245-269`) — **mas não consultáveis na superfície F1** (achado M-1) |
| REQ-AI-014/AC-AI-015 (UI /admin) | ✅ | Aba com gating ADMIN (`authorization.ts:26-28`, `MANAGE_ROLES=["ADMIN"]`; backend `require_roles(UserRole.ADMIN)`), tenant-scoped independente de workspace com aviso (QO-002) (`admin/page.tsx`, `provider-management.tsx:124-126`) |

### 3.2 Security assessment (SEC-001..SEC-010 no código real)

| Achado | Momento exigido | Status no código |
|---|---|---|
| SEC-001(a) canonicalização/encoding de IP | antes do código | ✅ `validation.py:112-129` — decimal convertido e bloqueado; octal/hex/leading-zeros rejeitados fail-closed; IPv4-mapped verificado via `ipv4_mapped` (`validation.py:70-76`); testes dedicados (`test_validation.py:92-105`) |
| SEC-001(b) verificação do IP resolvido na conexão | antes do código | ❌ **função existe e é testada isoladamente, mas não é chamada por nenhum caminho de produção** (achado H-1) |
| SEC-001(c) risco residual documentado no runbook | antes do código | ❌ runbook não documenta o risco de DNS rebinding (decorre de H-1) |
| SEC-002 https obrigatório p/ nuvem | antes do código | ✅ `validation.py:94-95` (CLOUD_KINDS); `http` só para ollama (calibração R-17); credenciais embutidas na URL rejeitadas (`validation.py:96-97`) |
| SEC-003 rotação obrigatória | durante | ✅ `rotate_ai_keys_secret.py` duas fases (valida decifração integral antes de qualquer escrita), `--dry-run`, exit codes, revogação comprovada no walkthrough §7.4 |
| SEC-004 exceções sem vazamento | durante | ✅ adapters com mensagens genéricas (sem eco de headers/payload — `ollama.py:69-76`, `anthropic.py:57-64`, `openai_compatible.py:54-61`); `test_connection` com catch-all → `"unavailable"` (`service.py:200-203`) |
| SEC-005 auditoria sem segredo | durante | ✅ metadata apenas `ok`/`reason` (`service.py:210`); documento auditado sem ciphertext (kind/model apenas) |
| SEC-006 limite de listagem | durante | ✅ padrão 50, máx 200 (`router.py:57` `Query(ge=1, le=200)`); frontend `LIST_LIMIT=50` |
| SEC-007 seleção atômica | durante | ✅ coleção `ai_provider_selections` + índice único `tenant_id` (`repository.py:65-69`) + `replace_one(upsert=True)`; testes de concorrência dedicados (unit `test_service.py:344` + integração `test_ai_providers_mongo.py:125`) |
| SEC-008 404 opaco cross-tenant | durante | ✅ lookup sempre tenant-scoped (`repository.py:82-83`); `AIProviderNotFoundError` 404 não-revelador (`errors.py:13-20`); testes cross-tenant (unit `test_service.py:453`, `test_router.py:174`, integração `test_ai_providers_mongo.py:92`) |
| SEC-009 segredos só via env | durante | ✅ seed: `FLUXIUM_SEED_AI_PROVIDER_API_KEY` (+alt) nunca argv (`seed_default_provider.py:50-52,86-90`); rotação: OLD/NEW só via env (`rotate_ai_keys_secret.py:35-68`); compose apenas passagem (`docker-compose.infra.yml`, valor nunca versionado); saída dos scripts sem material de credencial |
| SEC-010 usage sem credencial/superfície de leitura | durante | ✅ `AIUsageRecord` sem campos de credencial (`entities.py:49-60`); nenhuma rota de leitura de `ai_usage_records`; `usage` fora da serialização |

### 3.3 Regression safety

- **Suítes imutáveis intactas** (ver metodologia) e verdes — NFR-MVP-010
  preservado: a asserção exata de `model_dump()` em `test_service.py` não foi
  tocada; `usage` é campo aditivo `exclude=True`.
- Chamadas legadas permanecem válidas: `AIGatewayService(provider)` (parâmetros
  `resolver`/`usage_recorder` aditivos com default), `OllamaProvider()` com
  defaults de `Settings` (`ollama.py:20-39`) — `test_ollama.py` sem alteração.
- Extensões de schema com defaults preservam contratos: `AIGenerationRequest.tenant_id`/
  `correlation_id` (`requests.py`), `ProviderGeneration.usage` (`entities.py`).
- Sem código morto/placeholder além do H-1; sem TODO/FIXME; sem dependências novas.
- Frontend: tipos `AIProvider` alinhados aos schemas do backend; nenhuma resposta
  expõe `api_key` (verificado nas specs e no código do serviço).

## 4. Achados

Severidades: `blocking` / `high` / `medium` / `low` / `info`.

### H-1 (high) — SEC-001(b): `assert_resolved_endpoint_safe` não está incorporada ao caminho de conexão (código morto em produção)

- **Âncora:** `backend/app/features/ai_providers/validation.py#L132` (definição);
  ausência de chamadores em todo `backend/app` (grep reexecutado nesta revisão);
  adapters `ollama.py#L47-61`, `anthropic.py#L47-49`, `openai_compatible.py#L42-46`
  executam `httpx` sem verificação do IP resolvido; `service.py#L196-199`
  revalida apenas `validate_base_url` (síncrona, sem DNS).
- **Descrição:** o security-assessment (SEC-001, remediação (b)) exige, **na
  conexão**, verificar o IP resolvido antes de enviar (hook de transporte httpx ou
  resolver custom) para eliminar DNS rebinding/TOCTOU. A função foi implementada e
  tem testes unitários **isolados** (`test_validation.py#L139-162`, resolver mockado),
  mas nenhum caminho de produção a chama — a mitigação é dead code. A mensagem do
  commit `9f77e09` ("assert_resolved_endpoint_safe - SEC-001b") e a linha de
  traceability §5 ("resolução DNS antes da conexão", `traceability.md#L139`)
  sobrestimam a cobertura: o teste comprova a função, não a sua aplicação no
  fluxo real. A remediação (c) (documentar o risco residual aceito no runbook)
  também não foi feita — o runbook não menciona SSRF/rebinding.
- **Impacto:** ADMIN (ator já privilegiado, piloto de equipe pequena) pode cadastrar
  hostname próprio que rebinda para IP de metadata/link-local no momento da conexão,
  usando `test-connection` ou o adapter em uso como canal de sondagem. Vetor
  **mantido aberto** apesar de a avaliação ter condicionado o veredito APTO à
  incorporação de SEC-001(b) **antes do passo 4**.
- **Ação recomendada (condição de aprovação):** incorporar a verificação ao
  caminho de conexão — ex.: aguardar `assert_resolved_endpoint_safe(base_url)`
  antes dos POSTs de `generate`/`test_connection` nos três adapters (ou transport
  httpx custom com resolver validado) — **ou** registro de aceitação humana
  explícita do risco residual + documentação no runbook (remediação (c)). Como é
  restrição de segurança pré-código do assessment, tratar antes do gate
  `codeReview.approved`.

### M-1 (medium) — AC-AI-014: eventos de auditoria `ai_provider` não são consultáveis na superfície F1

- **Âncoras:** `backend/app/features/ai_providers/service.py#L260`
  (`workspace_id=""` em todos os eventos de gestão);
  `backend/app/shared/audit/router.py#L22` (`workspace_id` obrigatório,
  `min_length=1`); `backend/app/shared/audit/repository.py#L100-103` (filtro
  sempre por `workspace_id`); `frontend/src/features/audit/components/audit-table.tsx#L13`
  (a UI sempre envia o workspace selecionado); E2E
  `audit-resource-filter.spec.ts#L73` (mock usa `workspace_id: "ws-fluxium"`
  não vazio, mascarando a lacuna).
- **Descrição:** os eventos `ai_provider.*` são persistidos (integração
  `test_ai_providers_mongo.py` comprova) e sem segredo, mas são gravados com
  `workspace_id` vazio enquanto a superfície de consulta F1 (endpoint e UI) exige
  workspace não vazio e filtra por ele. Na prática, o novo filtro `ai_provider`
  (passo 10) **nunca retornará eventos** em ambiente real. AC-AI-014 exige
  eventos "consultáveis no padrão do F1"; o plano (§1.9) não resolveu a tensão
  entre feature tenant-scoped (QO-002) e superfície de auditoria workspace-scoped.
- **Impacto:** auditabilidade parcial — os eventos existem mas são inelegíveis
  pela UI/API de auditoria; um ADMIN que filtrar por "Provedor de IA" verá lista
  vazia e pode concluir incorretamente que nada foi auditado.
- **Ação recomendada (condição de aprovação):** decisão humana sobre uma das
  saídas: (i) permitir consulta tenant-scoped na auditoria (ex.: `workspace_id`
  opcional com view de escopo tenant, ou rota dedicada); (ii) gravar os eventos
  com workspace resolvível; ou (iii) aceitar e documentar explicitamente a
  limitação no runbook/specification. Adicionar teste que exercite a query real
  (não mock) para os eventos `workspace_id=""`.

### M-2 (medium) — ciphertext indescifrável único derruba a listagem inteira (500 all-or-nothing)

- **Âncoras:** `backend/app/features/ai_providers/service.py#L238`
  (`_to_response` decifra linha a linha; `list_providers#L45-51` mapeia todas);
  `backend/app/features/ai_providers/crypto.py#L46-51` (`AIKeyDecryptionError`);
  `backend/app/features/ai_providers/router.py#L55-141` (nenhum handler para
  `AIKeyDecryptionError` → 500 genérico; grep confirma ausência de mapeamento).
- **Descrição:** se um único documento de `ai_providers` tiver ciphertext
  indescifrável (edição manual, corrupção, troca de chave-mestra sem executar a
  rotação), `GET /ai-providers` falha com 500 para o tenant inteiro — incluindo
  `select` (cuja resposta também decifra, `service.py#L182`). O runbook §4.3
  orienta verificação pós-rotação, mas não há defesa em profundidade na superfície
  de leitura.
- **Impacto:** disponibilidade da gestão via UI (bloco total da aba) por um único
  registro defeituoso; diagnóstico difícil (500 genérico).
- **Ação recomendada (condição de aprovação):** fallback por linha em
  `_to_response`/`list_providers` (ex.: `api_key_masked="***"` + log de warning
  sem segredo) **ou** mapeamento tipado de `AIKeyDecryptionError` (409/503 com
  detalhe acionável "reexecute a rotação"); adicionar teste dedicado.

### L-1 (low) — corrida de unicidade de nome resulta em 500 em vez de 409

- **Âncoras:** `backend/app/features/ai_providers/service.py#L65` (check-then-insert)
  e `#L107-110` (rename); índice único `repository.py#L56-60`;
  `router.py#L71-76` (não trata `pymongo.errors.DuplicateKeyError`).
- **Descrição:** duas criações concorrentes com o mesmo nome (ou rename
  concorrente) passam no `find_by_name` e colidem no índice único; a exceção do
  driver não é mapeada → 500 em vez do 409 previsto (AC-AI-003).
- **Ação recomendada:** capturar `DuplicateKeyError` no router/serviço e
  mapear para `AIProviderDuplicateNameError` (409). Não bloqueante (janela
  estreita; piloto de equipe pequena).

### L-2 (low) — idempotência do seed depende do limite padrão de listagem (50)

- **Âncora:** `backend/scripts/seed_default_provider.py#L103-114`
  (`list_providers(tenant_id)` sem `limit`; detecção de "em uso" e de nome
  existente dentro das primeiras 50 ordenadas por `created_at`).
- **Descrição:** com mais de 50 provedores no tenant, o seed pode não enxergar o
  provedor em uso/default e tentar criar duplicado → `DuplicateKeyError` não
  tratado (traceback; ver L-1). Edge case irrelevante para o piloto, mas a
  checagem de idempotência deveria usar consulta direta
  (`find_in_use_provider_id`/`find_by_name`) em vez de varrer a listagem.
- **Ação recomendada:** consultar seleção e nome diretamente no repositório.

### I-1 (info) — `test_connection` engole erros de configuração/config no motivo genérico

- **Âncora:** `backend/app/features/ai_providers/service.py#L200-203`
  (`except Exception` → `"unavailable"`).
- **Descrição:** decisão intencional (SEC-004), porém conflaciona "provedor fora"
  com falhas internas (ex.: `config_from_document` com campo ausente). O evento de
  auditoria registra `ok/reason`, mitigando. Sugerir log de warning interno (sem
  segredo) para diagnóstico operacional.

### I-2 (info) — `_record_usage` é aguardado inline no caminho de generate

- **Âncora:** `backend/app/features/ai_gateway/service.py#L73-74`.
- **Descrição:** best-effort contra falha, mas não contra latência: Mongo lento
  atrasa a resposta da operação de IA. Considerar gravação em background/timeout
  curto. Não bloqueante.

### I-3 (info) — aviso de coleta do pytest: `TestConnectionResponse`

- **Âncora:** `backend/app/features/ai_providers/schemas/responses.py#L24`.
- **Descrição:** o nome da classe dispara `PytestCollectionWarning` (3 warnings
  na suíte). Renomear (ex.: `ConnectionTestResponse`) ou adicionar `__test__ = False`.
  Cosmético.

### I-4 (info) — rotação: janela TOCTOU entre as duas fases

- **Âncora:** `backend/scripts/rotate_ai_keys_secret.py#L114-124`.
- **Descrição:** a fase 2 redecifra e grava por `_id`; uma edição concorrente
  entre fases seria sobrescrita. Risco marginal (janela curta, operador único);
  o desenho duas-fases + dry-run está correto e documentado. Registrar como
  risco aceito no runbook, se desejado.

**Nenhum achado `blocking`.**

## 5. Riscos remanescentes (aceitos ou a aceitar)

1. **DNS rebinding/SSRF** (H-1) — vetor aberto até a condição 1 ser tratada;
   mitigantes existentes: ator ADMIN, blocklist estática robusta (SEC-001(a)),
   timeouts, paths fixos dos adapters.
2. **Blast radius da chave-mestra única (A-3)** — aceito na avaliação condicion
   rotação obrigatória; materializada (script + runbook §4 + walkthrough).
3. **Infra baseline** (mongo sem auth na URI, redis com senha fraca no compose) —
   fora do escopo desta entrega; registrada como hardening futuro na avaliação
   (§6), amplifica impacto do SSRF.
4. **Consulta de auditoria tenant-scoped** (M-1) — pendente de decisão humana.

## 6. Definition of Done (amostragem dos critérios gerais)

- ✅ Suítes verdes e reexecutadas (backend 449/20-skips; unit 446; frontend por
  amostragem — evidência do orquestrador aceita).
- ✅ Suítes imutáveis preservadas (verificação por diff).
- ✅ Sem código morto além do H-1; sem TODO/FIXME; marcadores `SDD:` completos.
- ✅ Erros tipados com status mapeado (404/409/422/503); exceções de bibliotecas
  não vazam para o cliente (H-1 é exceção de *ausência* de verificação, não de
  vazamento).
- ✅ Async correto (httpx `AsyncClient` com `aclose` em `finally`; sem bloqueio
  de event loop; `LazyAPIKeyCipher` sem falha na montagem).
- ✅ Segurança: criptografia fail-closed, masking, segredos só via env, seleção
  atômica, isolamento tenant, limites de paginação, auditoria sem segredo.
- ⚠️ Condições pendentes: H-1, M-1, M-2 (seção 4).
- ⚠️ Run: etapa `codeReview` não iniciada; este relatório é evidência — gate e
  registro são decisão humana (não executados nesta revisão).

## 7. Veredito

**APROVADO COM CONDIÇÕES.**

A entrega é sólida: conformidade ampla com a specification e o plano,
implementação segura dos controles SEC-002..SEC-010, regression safety
comprovada (suítes imutáveis intactas e verdes, contratos legados preservados),
runbook com walkthrough real e nenhum achado blocking. As condições abaixo devem
ser tratadas (código ou decisão humana registrada) antes do gate `codeReview.approved`:

1. **(H-1)** Incorporar `assert_resolved_endpoint_safe` ao caminho de conexão dos
   adapters (ou registrar aceitação humana explícita do risco residual de DNS
   rebinding e documentá-lo no runbook — remediação SEC-001(c)).
2. **(M-1)** Resolver a consultabilidade dos eventos `ai_provider` na superfície
   de auditoria F1 (decisão humana: consulta tenant-scoped, gravação com workspace
   resolvível, ou limitação documentada) — AC-AI-014.
3. **(M-2)** Proteger a listagem contra ciphertext indescifrável (fallback por
   linha ou mapeamento tipado), evitando 500 all-or-nothing da gestão.

Itens `low`/`info` (L-1, L-2, I-1..I-4) são recomendações não bloqueantes;
sugere-se incluí-los no backlog do run ou tratá-los junto às condições.

---

*Relatório gerado por revisão independente (sessão isolada) em 2026-12-23. Nenhum
código de produção alterado, nenhum commit criado, run não modificado; árvore git
limpa ao final (HEAD `062027f`).*