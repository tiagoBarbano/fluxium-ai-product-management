# Analysis — Permitir `http` para `openai_compatible` em rede privada (RFC1918)

> **Domínio:** `product-management` • **Feature:** `allow-http-private-network-openai-compatible`
>
> **Specification:** `docs/domains/product-management/allow-http-private-network-openai-compatible/specification.md`
> (gate `specification` `approved` em 2026-12-24 por `tiagoBarbano`; fonte
> normativa: decisão do PO — opção B, conversa 2026-12-23/24 —
> `sources/decisao-po-allow-http-rede-privada.md`; QO-HN-001..005 resolvidas)
>
> **Run SDD:** `docs/plan/sdd-runs/allow-http-private-network-openai-compatible.json`
> (etapa `analysis` `in_progress`; este documento não registra gate nem altera
> o run)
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
>
> **Baseline afetada (não reaberta):** `cadastro-provedores-ia` — run terminal
> (`deployment: deployed`, 2026-12-23); RN-HN-003. A relaxation de SEC-002 é
> registrada por esta feature própria, que referencia a spec/security
> assessment existentes sem editá-las.
>
> **Avaliação de segurança própria (materializada):**
> `docs/domains/product-management/allow-http-private-network-openai-compatible/security-assessment.md`
> (agente `sdd-security`; envelope `WARNING`; veredito **ACEITÁVEL para o
> piloto interno**, condicional às condições §5; achados SEC-HN-001..005 —
> 1 MEDIUM, 2 LOW, 2 INFO; **0 blocking**; `human_review_required: true`).
> Não é fonte de requisito; suas condições (seção 5 do relatório) e gatilhos
> (seção 6) são restrições registradas nas seções 4–7 desta análise.

---

## 1. Referência à Specification

Critérios e requisitos aprovados mapeados por esta análise:

- **Requisitos:** REQ-HN-001 (relaxação de scheme para `openai_compatible` em
  IP literal RFC1918), REQ-HN-002 (`anthropic` permanece `https` obrigatório),
  REQ-HN-003 (`ollama` inalterado), REQ-HN-004 (controles de segurança
  existentes permanecem integrais).
- **Regras de negócio:** RN-HN-001 (faixas RFC1918 exclusivamente; hostnames
  não contam — QO-HN-002), RN-HN-002 (risco aceito e documentado — registro no
  runbook/entrega), RN-HN-003 (referencia e complementa a spec
  `cadastro-provedores-ia` sem reabrir seu run).
- **Critérios de aceite:** AC-HN-001..AC-HN-006.
- **NFRs aplicados por referência (nenhum NFR novo):** NFR-AI-001 (criptografia
  em repouso), NFR-AI-002 (masking), NFR-MVP-010 (testes/revisão da regressão
  da regra de scheme).
- **Decisões resolvidas incorporadas:** QO-HN-001 (checagem apenas no IP
  literal; rebinding aceito para o piloto), QO-HN-002 (apenas IP literal
  RFC1918), QO-HN-003 (teste de conexão sem revalidação adicional), QO-HN-004
  (worker sem revalidação de scheme/faixa), QO-HN-005 (aviso de UI adiado —
  backlog P2; por ora apenas registro do risco aceito no runbook).

## 2. Mapa de Impactos

> Critério aprovado → áreas, componentes e contratos afetados. Componentes
> verificados **sem** impacto ficam listados na seção 4 (restrições), não aqui.

| Critério | Área/Componente afetado | Tipo de impacto |
|----------|-------------------------|-----------------|
| AC-HN-001 | `backend/app/features/ai_providers/validation.py` — regra de scheme por kind (linhas 94-95) e detecção de IP literal RFC1918 (canonização existente, linhas 103-129) | alterado (único ponto de mudança de código) |
| AC-HN-001 | `backend/tests/unit/features/ai_providers/test_validation.py` e `test_service.py` — novos casos de aceitação (IP literal RFC1918 nas três faixas + caso do piloto `http://192.168.0.238:8080/v1`) | novo (testes) |
| AC-HN-002 | `validation.py` — regra `https` permanece integral para hostnames e para IP fora de RFC1918 (mesma linha 94-95, sem relaxação) | inalterado (verificado); cobertura de teste reforçada |
| AC-HN-003 | `validation.py` — `anthropic` fora da relaxação (continua em `CLOUD_KINDS` sem exceção); `test_validation.py#test_cloud_kinds_require_https` revisado (parametrização hoje cobre os dois kinds de nuvem com hostname público) | alterado (revisão de teste); código inalterado para `anthropic` |
| AC-HN-004 | `validation.py` — caminho `ollama` (não é cloud kind) inalterado; testes `#test_ollama_accepts_internal_http`, `#test_https_is_accepted_for_every_kind` preservados | inalterado (verificado) |
| AC-HN-005 | `validation.py` — blocklist SSRF (linhas 27-39, 103-108) e `assert_resolved_endpoint_safe` (linhas 132-152) sem alteração; testes `#test_metadata_and_link_local_addresses_are_blocked`, `#test_private_networks_remain_allowed`, `#test_resolved_private_ip_is_allowed_at_connection_time` preservados | inalterado (verificado); regressão coberta por manutenção dos testes |
| AC-HN-006 | `backend/app/features/ai_providers/crypto.py`, masking em `service.py`/schemas de resposta, erros sem eco (`openai_compatible.py:68-75`) — inalterados pela entrega | inalterado (verificado) |
| RN-HN-002 | `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md` (ajuste documental — ver A-4 e seção 7) + registro de risco aceito nos artefatos de entrega do run `allow-http-private-network-openai-compatible` (etapa `traceability`) | documental |
| RN-HN-003 | Runs/specs/traceability de `cadastro-provedores-ia` — **não** editados; referência cruzada apenas | inalterado (restrição de processo) |

Superfícies verificadas e **sem** impacto (seção 4): `service.py` (chamadas de
validação), `registry.py` (factory/resolver), adapters (`openai_compatible.py`,
`common.py`), schemas de request, frontend, dependências, banco de dados.

## 3. Comportamento Atual

> Fatos com evidência verificável (caminho#line). Implementação e evidência,
> nunca regra de negócio.

### 3.1 Regra de scheme por kind (ponto de alteração esperado)

- `CLOUD_KINDS = ("anthropic", "openai_compatible")` — evidência:
  `backend/app/features/ai_providers/validation.py:16` (comentário SDD
  SEC-002 nas linhas 14-15). `CLOUD_KINDS` é usado **somente** na regra de
  scheme (verificado por grep no repositório: definição linha 16 + uso linha
  94).
- Rejeição de `http` para kinds de nuvem: `validation.py:94-95` —
  `if kind in CLOUD_KINDS and scheme != "https": raise
  AIProviderValidationError("base_url must use https for cloud provider
  kinds")`. A regra vale para **qualquer** host do kind (IP literal ou
  hostname): hoje não existe qualquer exceção por faixa de rede.
- Allowlist de schemes `http`/`https` — `validation.py:21` e `92-93`.
- Proibição de credenciais embutidas na URL — `validation.py:96-97`; host
  obrigatório — `98-100`; faixa de porta — `101-102`.

### 3.2 Blocklist SSRF e verificação de IP resolvido (REQ-HN-004 — inalterados)

- Blocklist de cadastro — `validation.py:27-39`: hostnames de metadata
  (`metadata.google.internal`, `metadata.goog`, linhas 27-32), redes
  `169.254.0.0/16`, `100.100.100.200/32`, `fe80::/10`, `fd00::/8` (linhas
  33-38) e endereço `0.0.0.0` (linha 39). O comentário das linhas 23-26
  registra explicitamente que redes privadas (10/8, 172.16/12, 192.168/16,
  loopback) **permanecem permitidas** — calibração aceita na §7.1 da security
  assessment (R-17). **A relaxação desta entrega não tem papel na blocklist:**
  o único bloqueio atual contra o cenário do piloto é a exigência de `https`
  por kind (3.1).
- Canonicalização fail-closed — `validation.py:112-129` (`_canonical_ip_or_none`):
  converte formas não canônicas de IP (inteiro decimal, IPv4-mapped via
  `ipv4_mapped` em `_is_blocked_ip`, linhas 70-76) e **rejeita** formas
  ambíguas (octal/hex/leading zeros, linhas 41-44 e 120-128). Este é o ponto
  de apoio natural para a checagem de "IP literal RFC1918" (RN-HN-001) —
  hostnames retornam `None` e seguem a regra atual.
- Verificação do IP resolvido na conexão — `validation.py:132-152`
  (`assert_resolved_endpoint_safe`, SDD SEC-001(b)): todo IP devolvido pelo DNS
  passa **somente pela blocklist** (linhas 149-152); **não há** regra de scheme
  nem de faixa privada nesse caminho. Chamado pelos adapters no caminho de
  produção (`providers/common.py:49-65` →
  `providers/openai_compatible.py:50-55`, executado quando `client` não é
  injetado).

### 3.3 Caminhos de chamada da validação (criação, alteração, teste de conexão, worker)

- **Criação:** `service.py:60-67` — `create_provider` chama
  `validate_base_url(kind, request.base_url)` (linha 67) antes de qualquer
  escrita.
- **Alteração:** `service.py:108-124` — `update_provider` revalida
  `base_url` quando informado (linha 124:
  `updates["base_url"] = validate_base_url(document["kind"], request.base_url)`).
  REQ-HN-001 cobre criação e alteração pela **mesma** função — uma única
  mudança em `validation.py` atende às duas superfícies.
- **Teste de conexão:** `service.py:205-230` — `test_connection` faz
  revalidação defensiva da URL persistida antes da chamada
  (`service.py:214-215`: "SDD: SEC-001 — revalidação defensiva da URL antes da
  chamada" → `validate_base_url(config.kind, config.base_url)`). **Observação
  de coerência com QO-HN-003:** a decisão do PO foi "sem revalidação
  adicional nessa superfície"; o código já chama exatamente a mesma função de
  validação do cadastro — após a relaxação (que vive dentro de
  `validate_base_url`), `http` + IP literal RFC1918 passa também aí, e
  nenhuma regra mais estrita existe nesse caminho. **Nenhuma mudança é
  necessária** e não há conflito com a decisão (ver também seção 7, Q-3).
- **Worker (caminho de produção):** `workers/readiness_worker.py:112-133` — o
  worker resolve o provedor pelo cadastro por job via `TenantProviderResolver`
  (sem env); `registry.py:60-70` (`resolve`) → `registry.py:20-41`
  (`build_provider`) → `OpenAICompatibleProvider(config.base_url, ...)`
  (`registry.py:39-40`). **Nenhuma revalidação de scheme/faixa** ocorre nesse
  caminho — apenas a verificação do IP resolvido contra a blocklist dentro do
  adapter (`openai_compatible.py:50-55`; 3.2). Coerente com QO-HN-004.
- **Schemas de request:** `schemas/requests.py:12,24` — `base_url` é string
  livre (máx. 2048), **sem** constraint de scheme no framework; toda regra de
  scheme está em `validation.py` (confirmado na leitura do schema).

### 3.4 Trânsito da `api_key` e controles de credencial (RN-HN-002 / AC-HN-006)

- A `api_key` de `openai_compatible` viaja no header `Authorization: Bearer`
  — evidência: `providers/openai_compatible.py:37-38` (`_headers()`). Este é o
  fato que sustenta o risco aceito de RN-HN-002 (texto plano em trânsito com
  `http`).
- Erros HTTP são genéricos e não ecoam headers/credencial —
  `openai_compatible.py:68-75` (SDD REQ-AI-008/SEC-004); teste de conexão
  devolve motivo sem credencial (`service.py:218-221`).
- Criptografia em repouso e masking permanecem fora do caminho de scheme
  (`service.py:247-254` e `crypto.py`; REQ-AI-007/REQ-AI-008) — a entrega não
  toca esses componentes (REQ-HN-004).

### 3.5 Testes existentes sobre a regra de scheme (base de regressão — NFR-MVP-010)

- `backend/tests/unit/features/ai_providers/test_validation.py`:
  - `test_cloud_kinds_require_https` (linhas 58-62): parametrizado
    `["anthropic", "openai_compatible"]`, usa `http://api.exemplo.com`
    (**hostname público**) e espera rejeição. Fato relevante: sob a nova
    regra, esse caso **permanece válido/rejeitado** (hostname não conta para a
    relaxação — RN-HN-001), portanto o teste não quebra; a revisão pedida por
    NFR-MVP-010 é de **cobertura** (novos casos), não de inversão de
    asserção.
  - `test_https_is_accepted_for_every_kind` (linhas 65-67) e
    `test_ollama_accepts_internal_http` (linha 70): inalterados pela entrega.
  - `test_metadata_and_link_local_addresses_are_blocked` (linha 87) e
    `test_private_networks_remain_allowed` (linha 118): base de não
    regressão da blocklist (AC-HN-005).
  - `test_resolved_private_ip_is_allowed_at_connection_time` (linhas
    148-152) e `test_unresolvable_host_is_typed_error_at_connection_time`
    (linhas 155-162): cobrem a verificação de IP resolvido (SEC-001(b)) — a
    entrega não a altera.
- `backend/tests/unit/features/ai_providers/test_service.py`:
  - `test_create_cloud_provider_with_http_is_rejected` (linhas 256-270): usa
    `_create_request(base_url="http://api.exemplo.com")`, cujo kind default é
    `anthropic` (helper `_create_request`, linhas 145-154) — ou seja, hoje
    exercita **`anthropic` com hostname**; permanece correto após a entrega
    (REQ-HN-002). A segunda parte do teste (ollama `http://ollama:11434`
    aceito) também permanece (REQ-HN-003).
- Vinculação documental: `cadastro-provedores-ia/traceability.md:152` (linha
  SEC-002 — regra implementada em `validation.py` e testada nos quatro
  testes acima). Esse documento **não é editado** nesta entrega (RN-HN-003).

### 3.6 Documentação e processo (SEC-002, §7.1, backlog, runbook)

- **SEC-002** (`cadastro-provedores-ia/security-assessment.md:251-278`):
  MEDIUM, não bloqueante, tratada "antes do código"; a remediação recomendada
  (linhas 270-275) prevê que, se a equipe quiser permitir `http://` para
  gateway interno compatível-OpenAI, deve **registrar decisão explícita no
  runbook/entrega** ("precisa ser decisão, não default"). Esta entrega é
  exatamente esse registro, com decisão humana do PO (spec §2.2 e §16).
- **Calibração SSRF §7.1** (`security-assessment.md:533-566`): redes privadas
  permanecem alcançáveis (item 3, linhas 549-556); o risco residual aceito
  "deve constar do runbook/relatório de entrega como limite aceito" (linhas
  560-563); **gatilho de reavaliação** no item 5 (linhas 564-566): piloto
  fora de rede isolada / mais tenants / serviços sensíveis na mesma rede →
  reavaliar (espelhado na spec §17).
- **Backlog AI-06** (`docs/plan/backlog.md:45`): decisão registrada como
  "**Decidido** (PO 2026-12-24: opção B — permitir `http` para
  `openai_compatible` em IP literal RFC1918; SDD run
  `allow-http-private-network-openai-compatible`, spec aprovada, análise em
  andamento)". O item já referencia `validation.py:94` como restrição atual.
- **Runbook** (`cadastro-provedores-ia/runbook-ai-providers.md`): declara no
  cabeçalho (linhas 11-12) que "este documento não registra gate nem altera o
  run" — editá-lo **não reabre** o run terminal. Estrutura atual: §1 objetivo,
  §2 pré-requisitos, §3 seed, §4 rotação, §5 corte D10, §6 operações
  rotineiras (6.1 API — tabela de endpoints com 422 para `base_url` inválida,
  linhas 365-372; 6.2 tabela de preços), §7 evidência, §8 histórico (linha
  509). **Não existe** hoje uma seção de "limites aceitos"/"risco aceito".
- **Run atual:** `docs/plan/sdd-runs/allow-http-private-network-openai-compatible.json`
  — `artifacts` registra apenas a specification; etapa `analysis`
  `in_progress`. A vinculação deste artefato e a transição de etapa cabem ao
  orquestrador (registro de governança no fim deste documento).

### 3.7 Alcance de rede do alvo do piloto (pré-condição §5 da spec)

- Verificação executada nesta análise (2026-12-24, a partir da máquina do
  workspace): `curl http://192.168.0.238:8080/v1/models` → **HTTP 401** — o
  serviço Strata local está **ativo e respondendo** na rede privada, com o
  endpoint protegido por autenticação (401 =alive, não conexão recusada).
- **Ressalva factual:** a verificação foi feita da máquina de desenvolvimento,
  **não de dentro do contêiner do backend deployado** (topologia de rede do
  piloto pode diferir). A confirmação de alcance a partir do backend permanece
  como verificação operacional no cadastro do piloto (seção 7, Q-1; risco
  R-HN-6). A avaliação de segurança própria desta feature (3.8) eleva essa
  confirmação a **condição de gate da etapa `analysis`**: o isolamento real da
  rede do piloto (`192.168.0.0/24`) é fato não verificável no repositório e a
  aceitação do SEC-HN-001 depende dessa premissa.

### 3.8 Avaliação de segurança própria desta feature (materializada — `sdd-security`)

- Documento: `security-assessment.md` desta feature (complementa a assessment
  de `cadastro-provedores-ia`; IDs `SEC-HN-*` sem colisão; run terminal de
  `cadastro-provedores-ia` não reaberto). Veredito **ACEITÁVEL para o piloto
  interno** sob condições de implementação (§5 do relatório); 5 achados
  (SEC-HN-001 MEDIUM, SEC-HN-002/004 LOW, SEC-HN-003/005 INFO; 0 blocking);
  `human_review_required: true`.
- **SEC-HN-001 (MEDIUM):** o risco aceito RN-HN-002, tal como registrado na
  spec, tem foco só na `api_key`; a avaliação registra que o risco cobre **o
  canal inteiro** — `api_key`, payload de generation (prompts, `context`,
  `manual_content`, output schema — `common.py:12-31`) e resposta do modelo —
  abrangendo **confidencialidade e integridade** (um ator na LAN pode forjar a
  resposta e corromper resultados de readiness; `http` não autentica o servidor
  Strata). Recomendação: o runbook registra o escopo de canal inteiro +
  orientação de uso de chave de baixa sensibilidade (evidência:
  `security-assessment.md` SEC-HN-001 e §7, conteúdo pronto da seção do
  runbook).
- **Condições para o Implementation Plan (§5 do relatório, itens 1–8):**
  (1) ponto de alteração único em `validation.py::validate_base_url`, com a
  checagem RFC1918 sobre o **IP canônico** — reusar `_canonical_ip_or_none`
  (`validation.py:112-129`) com normalização `ipv4_mapped` consistente com
  `_is_blocked_ip` (`validation.py:70-76`); **proibida** comparação textual de
  prefixo de host; fail-closed mantido para encodings não canônicos.
  (2) preservar a ordem dos controles (scheme allowlist → regra de kind →
  credenciais embutidas → host obrigatório → blocklist); blocklist continua
  valendo para URL `http` (`http://169.254.169.254` e `http://100.100.100.200`
  rejeitados). (3) **não remover** a revalidação defensiva do test-connection
  (`service.py:214-215`) — QO-HN-003 não autoriza removê-la. (4) higiene de
  mensagens: nunca ecoar `api_key` nem o valor de `base_url`. (5) matriz de
  testes completa (limites de faixa `172.15.x`/`172.32.x`, `100.64.x`,
  loopback, ULA `fd00::/8`, hostnames, fail-closed de encodings não canônicos
  — `http://2130706433`, `http://0251.0376.0251.0376`, `http://0xa9.0xfe.0xa9.0xfe`
  — e mapped IPv6 `http://[::ffff:10.0.0.5]`/`http://[::ffff:169.254.169.254]`:
  comportamento a decidir e testar). (6) registro RN-HN-002 no runbook com o
  conteúdo do §7 do relatório (escopo de canal inteiro). (7) guards opcionais
  pós-piloto (backlog). (8) code review com evidências vinculadas.
- **Gatilhos de reavaliação (§6 do relatório):** piloto fora de rede isolada;
  mais tenants reais (gatilho duplo — também aciona HKDF do SEC-003 da
  assessment anterior); serviços sensíveis na mesma rede; cadastro de chave
  real de nuvem em endpoint `http`; uso fora do piloto/produção.
- **Condição externa ao Implementation Plan (gate `analysis`):** confirmar o
  **isolamento real da rede do piloto (`192.168.0.0/24`)** — fato não
  verificável no repositório; a spec (§5) já atribui essa confirmação à
  Analysis; a aceitação do SEC-HN-001 depende dessa premissa (seção 7, Q-1).

### 3.9 Merge `httpx`/`base_url` — duplicação do path `/v1` (concern funcional pré-existente)

- **Fato verificado empiricamente (2026-12-24, `httpx` no venv do backend;
  registrado também na nota complementar do §5 da security assessment):** o
  adapter monta a requisição como `httpx.AsyncClient(base_url=<base_url>)` +
  `post("/v1/chat/completions")` — evidência:
  `backend/app/features/ai_gateway/providers/openai_compatible.py:56-60`. O
  merge do `httpx` **duplica o path** quando o `base_url` termina em `/v1`:
  - `base_url = http://192.168.0.238:8080/v1` → requisição para
    `http://192.168.0.238:8080/v1/v1/chat/completions` → **404**;
  - `base_url = http://192.168.0.238:8080` (sem `/v1`) → requisição para
    `http://192.168.0.238:8080/v1/chat/completions` → correto.
- **Caráter:** concern **funcional pré-existente** — não é introduzido pela
  relaxação de scheme e não é tratado por REQ-HN-001..004 (a validação de
  `base_url` não inspeciona o path hoje — `validation.py:79-109`). porém, o
  caso de uso do piloto — a spec §9.1/AC-HN-001 citam
  `http://192.168.0.238:8080/v1` — seria cadastrado com validação **aceita** e
  falharia na chamada de geração e no teste de conexão.
- **Fronteiras de faixa confirmadas pela avaliação (restrições para o plano —
  SEC-HN-003/004):** limites do /12 (`172.15.x` e `172.32.x` **fora** da
  faixa), `100.64.0.0/10` (CGNAT, fora de RFC1918), loopback (`127.0.0.1`,
  `[::1]` — não é RFC1918 → `http://127.0.0.1` continua rejeitado para este
  kind), ULA (`fd00::/8` — blocklist) e mapped IPv6
  (`http://[::ffff:10.0.0.5]` — comportamento a decidir e testar;
  `http://[::ffff:169.254.169.254]` permanece bloqueado pela blocklist
  independentemente da regra de scheme).
- A specification **não foi alterada** por este fato; eventual mudança de
  comportamento (normalização/rejeição de sufixo `/v1` ou orientação ao
  operador) é decisão humana posterior, com alternativas mapeadas na seção 6
  (A-6) — ponto que o Implementation Plan precisa cobrir **com teste**.

## 4. Impactos Técnicos, Dependências e Restrições

- **Mudança de código concentrada em um único ponto:** a regra de scheme
  (`validation.py:94-95`) é o único ponto de alteração esperado de código —
  criação (`service.py:67`), alteração (`service.py:124`) e até o teste de
  conexão (`service.py:215`) convergem para `validate_base_url`. Não há outro
  verificador de scheme no repositório (schemas sem constraint — 3.3; frontend
  sem validação de scheme — abaixo). — evidência: `validation.py`,
  `service.py`, `schemas/requests.py`.
- **Detecção de IP literal:** a canonização existente
  (`_canonical_ip_or_none`, `validation.py:112-129`) já diferencia IP literal
  (canônico ou decimal inteiro) de hostname (retorna `None`) e rejeita formas
  ambíguas fail-closed (SEC-001(a)). RN-HN-001 ("apenas IP literal") é
  implementável reaproveitando esse mecanismo, sem nova regra de parsing —
  formas não canônicas permanecem rejeitadas (não "resolvem" para RFC1918).
- **Faixas RFC1918 são IPv4-only:** a relaxação não cria exceção para IPv6;
  `fd00::/8` (ULA) permanece na blocklist (`validation.py:37`) e demais
  IPv6 seguem exigindo `https` (RN-HN-001: "IPv6 fora dessas faixas" segue a
  regra atual). Consistente com a spec §9.2.
- **Frontend sem mudança:** o campo `base_url` da UI usa `<input type="url">`
  sem checagem de scheme (`frontend/src/features/admin/components/
  provider-management.tsx:192`; placeholder `http://ollama:11434`), e os
  tipos de request aceitam string (`frontend/src/types/api.ts:57-58`). O aviso
  visual de `http` foi adiado pelo PO (QO-HN-005 — backlog P2). Nenhuma
  mudança de UI é exigida por AC-HN-001..006.
- **Adapters, registry, worker e gateway inalterados:** `build_provider`/
  `TenantProviderResolver` não validam scheme (`registry.py:20-70`); o adapter
  `openai_compatible` consome `base_url` persistido e mantém apenas a
  verificação de IP resolvido (blocklist) — coerente com QO-HN-004 e
  REQ-HN-004. — evidência: 3.3.
- **Sem novas dependências, sem mudança de banco, sem mudança de contrato de
  API:** o domínio de valores aceitos de `base_url` se amplia (spec §10); o
  contrato HTTP existente (422 tipado `AIProviderValidationError`) permanece —
  apenas o conjunto de URLs aceitas muda. — evidência: spec §10/§13.
- **Revisão de testes (NFR-MVP-010):** os testes da regra de scheme citados na
  spec §15 (`test_cloud_kinds_require_https`,
  `test_create_cloud_provider_with_http_is_rejected`) usam **hostname
  público** e permanecem verdadeiros após a relaxação (3.5); a revisão exige
  **novos casos** (aceitação RFC1918 literal; rejeição de `anthropic` http
  mesmo em faixa privada; manutenção da blocklist) em vez de inversão de
  asserções. Detalhamento de casos pertence ao Implementation Plan.
- **Registro do risco aceito (RN-HN-002) tem dois destinos documentais sem
  reabrir run terminal:** (a) runbook `runbook-ai-providers.md` — que já
  declara não registrar gate nem alterar run (linhas 11-12); (b) artefatos de
  entrega do próprio run HN (etapa `traceability`/entrega). Padrão exigido
  pela security assessment §7.1 (linhas 560-563) e pela própria remediação
  SEC-002 (linhas 272-275). **Escopo do registro, corrigido pela avaliação
  própria (SEC-HN-001):** o risco aceito cobre **o canal inteiro** — `api_key`,
  payload de generation (prompts/`context`/`manual_content`/output schema) e
  resposta do modelo — abrangendo **confidencialidade e integridade** (não só a
  chave); o conteúdo pronto da seção do runbook está no §7 da security
  assessment desta feature. Forma recomendada na seção 6, A-4 — decisão final
  de redação no Implementation Plan.
- **Restrições técnicas da avaliação de segurança própria (condições §5,
  itens 1-3/5):** a checagem RFC1918 incide sobre o **IP canônico** (reuso de
  `_canonical_ip_or_none` com normalização `ipv4_mapped` consistente com
  `_is_blocked_ip`); comparação textual de prefixo de host está **proibida**;
  fail-closed para encodings não canônicos mantido; ordem dos controles
  preservada (blocklist continua valendo para URL `http`); a revalidação
  defensiva do test-connection (`service.py:214-215`) **não deve ser removida**
  (condição 3 — QO-HN-003 não autoriza); fronteiras de faixa a guardar nos
  testes: `172.15`/`172.32` (limites do /12), `100.64.0.0/10`, loopback, ULA
  `fd00::/8`, mapped IPv6 (seção 3.9).
- **Concern funcional pré-existente a cobrir no plano (seção 3.9):** o merge
  `httpx` duplica o path quando `base_url` termina em `/v1`
  (`openai_compatible.py:56-60`) — o caso de uso citado na spec
  (`http://192.168.0.238:8080/v1`) seria aceito na validação e falharia na
  chamada. A decisão sobre o formato de `base_url` a cadastrar (alternativas
  A-6) e o teste correspondente são pendências do Implementation Plan; a
  specification não foi alterada.

## 5. Riscos

> Riscos herdados da specification §17 (com evidência quando aplicável) +
> riscos novos identificados nesta análise. Severidade: leitura do analista;
> bloqueio/aceite é decisão humana (`sdd/docs/security-process.md`).

| # | Risco | Evidência | Severidade |
|---|-------|-----------|------------|
| R-HN-1 | **Risco central (aceito):** trânsito em texto plano na LAN do piloto — `api_key` **e payload completo** (prompts/assessments) e resposta expostos a sniffer/MITM (confidencialidade **e** integridade; MITM pode forjar a resposta e corromper scores de readiness; `http` não autentica o servidor Strata) | `openai_compatible.py:37-38,56-60`; `common.py:12-31`; security assessment SEC-HN-001 (escopo de canal inteiro); spec RN-HN-002/§17; contido por faixas fechadas (RN-HN-001), ator ADMIN, cripto em repouso/masking intactos (REQ-HN-004), premissa de rede isolada (Q-1) | media (aceito como limite do piloto; registro obrigatório RN-HN-002 com escopo de canal inteiro) |
| R-HN-2 | Implementação da relaxação fora do escopo: hostname acabar contando como "privado", `anthropic` ser relaxado, ou blocklist/verificação de IP resolvido regredirem | regra atual concentrada em `validation.py:94-95` + blocklist `27-39`/`132-152`; testes de não regressão existentes (3.5); AC-HN-002/003/005 | media (mitigação: escopo da mudança em `validation.py` + suíte de testes da seção 6 A-5) |
| R-HN-3 | DNS rebinding: hostname que resolve para IP privado não é contemplado pela relaxação, mas a validação de cadastro não resolve DNS — ameaça aceita para o piloto | QO-HN-001/QO-HN-002 (spec §18); verificação de IP resolvido permanece **somente** blocklist (`validation.py:132-152`); spec §17 | baixa/media (aceite humano explícito; rede privada + somente ADMIN) |
| R-HN-4 | Ampliação indevida do escopo (outras faixas, kinds ou superfícies) em implementações futuras | RN-HN-001 (faixas fechadas); REQ-HN-002/003 (kinds não-alvo); spec §17 | baixa |
| R-HN-5 | Gatilho de reavaliação não observado: piloto sair de rede isolada, receber mais tenants reais ou expor serviços sensíveis na mesma rede | `security-assessment.md:564-566` (§7.1 item 5); spec §17 (gatilho espelhado) | media (futuro; decisão PO/infra no gatilho) |
| R-HN-6 | Alcance de rede verificado apenas da máquina do workspace, não do contêiner do backend deployado — cadastro do piloto pode falhar por rede, não por validação | verificação 3.7 (HTTP 401 da máquina de dev); topologia de deploy do piloto não inspecionada nesta etapa | baixa (verificação operacional no cadastro; não bloqueia código) |
| R-HN-7 | Ajuste documental no runbook da feature terminal ser interpretado como reabertura de run | cabeçalho do runbook declara "não registra gate nem altera o run" (`runbook-ai-providers.md:11-12`); RN-HN-003; regra de runs terminais (backlog) | baixa (mitigação: entrada de histórico §8 referenciando o run HN; nenhuma alteração no arquivo de run terminal) |
| R-HN-8 | **Concern funcional pré-existente:** merge `httpx` duplica o path quando `base_url` termina em `/v1` — o caso de uso citado na spec (`http://192.168.0.238:8080/v1`) seria aceito na validação e falharia (404) na chamada/teste de conexão; não é introduzido pela relaxação, mas bloqueia a aceitação funcional do piloto se não tratado | `openai_compatible.py:56-60`; verificação empírica 2026-12-24 (`httpx.build_request`, venv do backend); nota complementar do §5 da security assessment; spec §9.1/AC-HN-001 citam o sufixo `/v1` | media (funcional — o plano deve decidir o formato de `base_url` (A-6) e cobrir com teste; a spec não foi alterada) |

## 6. Alternativas Técnicas Relevantes

> A serem avaliadas na etapa `implementationPlan` — **nenhuma arquitetura é
> escolhida nesta análise**. As leituras abaixo se limitam a mapear trade-offs
> dentro dos limites já decididos pelo PO (opção B + QO-HN-001..005).

- **A-1 — Forma de codificar a relaxação em `validation.py`:**
  - (a) **Exceção na condição existente:** manter `CLOUD_KINDS` e alterar a
    condição da linha 94 para aceitar `http` quando
    `kind == "openai_compatible"` **e** o host canônico for IP literal
    RFC1918. Pró: diff mínimo, `anthropic` intocado; contra: a condição cresce
    e mistura dois conceitos (kind × faixa).
  - (b) **Helper dedicado:** extrair a regra de scheme por kind para uma
    função (ex.: `_scheme_allowed_for_kind(kind, parsed)`) que encapsula
    "cloud exige https, exceto openai_compatible com IP literal RFC1918".
    Pró: ponto único testável isoladamente e clareza para revisão de
    segurança; contra: refatoração slightly maior do que o diff mínimo.
  - (c) **Revisitar `CLOUD_KINDS`:** remover `openai_compatible` do
    conjunto e criar conjunto próprio de "kinds que exigem https sempre".
    Pró: separa semânticas; contra: muda o significado de um símbolo com
    comentário SDD SEC-002 e pode induzir leitura errada de que
    `openai_compatible` saiu da classe de nuvem (SEC-002 permanece, só
    relaxada para um caso).
  Leitura não decisória: as três atendem REQ-HN-001..004; o peso está em
  testabilidade (b) vs diff mínimo (a). Decisão de plano.
- **A-2 — Definição das faixas RFC1918:** constante de módulo com os três
  `ipaddress.ip_network` (seguindo o estilo de `_BLOCKED_NETWORKS`,
  `validation.py:33-38`) vs tupla inline na condição. Critério: legibilidade,
  reuso em testes e alinhamento com o padrão já estabelecido na blocklist.
- **A-3 — Mensagem de erro para rejeição fora de RFC1918:** manter a mensagem
  atual (`base_url must use https for cloud provider kinds`, linha 95) vs
  mensagem nova distinguindo o motivo. Critério: contrato 422 estável (a UI
  exibe erros da API sem parsing específico — `provider-management.tsx`) vs
  clareza operacional. Manter a mensagem = zero mudança de contrato.
- **A-4 — Onde e como registrar o risco aceito RN-HN-002 (questão específica
  da spec §15):**
  - (a) **Recomendação desta análise — ajuste documental em dois pontos, sem
    reabrir run:**
    1. **Runbook `runbook-ai-providers.md`:** nova subseção em §6 (operações
       rotineiras), Candidata "6.3 Limite aceito — `http` para
       `openai_compatible` em rede privada (RN-HN-002)", com: escopo da
       relaxação (faixas RFC1918, IP literal, kind), o risco — **com o escopo
       de canal inteiro exigido pela SEC-HN-001** (chave, prompts/dados de
       assessment e resposta; confidencialidade **e** integridade — não só a
       `api_key`), orientação operacional de **chave de baixa sensibilidade**
       para provedores via `http` (chave real de nuvem em endpoint `http` só
       com ciência explícita), quem aceitou (PO, opção B, 2026-12-24),
       referências (run HN, SEC-HN-001, SEC-002/§7.1 da assessment anterior) e
       os gatilhos de reavaliação (§6 da security assessment própria); mais
       entrada em §8 (Histórico) referenciando o run
       `allow-http-private-network-openai-compatible`. **Conteúdo pronto da
       seção está no §7 da security assessment própria** (itens 1-7: registro
       do risco, escopo de canal inteiro, o que não muda, orientação
       operacional, gatilhos, aviso de UI adiado, referências cruzadas).
       Justificativa de caber no runbook da feature anterior sem reabri-lo: o
       próprio documento declara que não registra gate nem altera run (linhas
       11-12), e o padrão §7.1 da security assessment manda registrar risco
       residual aceito no runbook (linhas 560-563); a condição 6 do §5 da
       assessment própria atribui à Analysis a decisão de **onde** materializar
       (spec §15) — esta é essa decisão.
    2. **Run HN:** o registro definitivo como limite aceito consta dos
       artefatos de entrega do run próprio (etapa `traceability`/entrega —
       arquivo ainda inexistente, criado nessa etapa), vinculando RN-HN-002 →
       AC-HN-006 → teste.
  - (b) **Apenas nota no cabeçalho do runbook** (bloco "Achados
     materializados"): menor atrito, porém menos discoverable para o operador
     que consulta a seção de operações — leitura não decisória, registrada
     como opção.
  - (c) **Documento standalone novo:** descarto como tendência — fragmenta a
     documentação operacional que o runbook já consolida (leitura do analista).
- **A-5 — Estratégia de testes (NFR-MVP-010):** revisar os testes citados na
  spec §15 mantendo as asserções vigentes (hostname público permanece
  rejeitado — 3.5) e acrescentar casos novos: (i) aceitação de
  `http://192.168.0.238:8080/v1` e dos três intervalos RFC1918 em
  `validate_base_url` (kind `openai_compatible`); (ii) criação/alteração via
  service com IP literal RFC1918 (AC-HN-001); (iii) `http` para `anthropic`
  **mesmo com IP em faixa privada** rejeitado (AC-HN-003 — caso novo, hoje não
  coberto: os testes de anthropic usam hostname); (iv) hostname que **não** é
  IP literal rejeitado mesmo parecendo interno (AC-HN-002); (v) não regressão
  da blocklist e da verificação de IP resolvido (manutenção dos testes
  existentes, 3.5). Critério de encerramento: cada AC-HN-001..006 com ao
  menos um teste, vinculável na etapa `traceability`. **A matriz mínima da
  condição 5 do §5 da security assessment própria deve ser incorporada**
  (limites de faixa `172.15`/`172.32`/`100.64`, loopback, ULA, encodings não
  canônicos fail-closed — `http://2130706433`, `http://0251.0376.0251.0376`,
  `http://0xa9.0xfe.0xa9.0xfe` — e mapped IPv6 a decidir/testar;
  `http://[::ffff:169.254.169.254]` bloqueado), além de cobrir o formato de
  `base_url` decidido em A-6.
- **A-6 — Formato de `base_url` para o servidor Strata (concern funcional
  pré-existente — seção 3.9/R-HN-8):** o merge `httpx` duplica o path quando o
  `base_url` termina em `/v1` (`openai_compatible.py:56-60`); o caso de uso da
  spec (`http://192.168.0.238:8080/v1`) seria aceito na validação e falharia
  (404) na chamada. Alternativas a avaliar no Implementation Plan — **nenhuma
  é escolhida aqui**:
  - (a) **Convenção documentada:** `base_url` sempre **sem** prefixo de versão
    (`http://192.168.0.238:8080`); o adapter já acrescenta `/v1/chat/completions`.
    Pró: zero mudança de código; contra: dependência de orientação operacional
    (runbook) e fricção para quem cola a URL com `/v1`.
  - (b) **Normalização na validação:** remover sufixo `/v1` (ou normalizar o
    path) em `validate_base_url`. Pró: URL colada com `/v1` funciona; contra:
    muda o valor persistido e o comportamento de validação para todos os kinds
    (ou só para `openai_compatible`?) — escopo maior que a relaxação e
    possível atrito com REQ-HN-004 ("controles existentes permanecem
    integrais"); exigiria decisão explícita e testes.
  - (c) **Rejeição explícita do sufixo:** `validate_base_url` rejeita
    `base_url` terminando em `/v1` para `openai_compatible` com mensagem
    orientando o formato correto. Pró: falha visível no cadastro em vez de 404
    na conexão; contra: endurece a validação além do decidido na spec (nova
    regra — exigiria decisão humana, pois a spec não menciona o path).
  - (d) **Manter como está e orientar o operador:** nada de código; o runbook
    (A-4) registra o formato correto. Pró: escopo mínimo; contra: o erro só
    aparece em runtime (404 no teste de conexão), e a spec §9.1/AC-HN-001
    continuam citando a URL com `/v1` (possível atualização futura da spec é
    decisão humana).
  Leitura não decisória: qualquer alternativa atende à relaxação (que não
  toca o path); o que as distingue é onde o erro aparece (cadastro vs runtime)
  e o tamanho do escopo. **O plano precisa decidir e cobrir com teste** (a
  security assessment própria registra o mesmo pedido na nota complementar do
  §5). A specification não foi alterada por este fato.

## 7. Questões em Aberto — Análise

> Nenhuma questão **revela comportamento esperado ausente, contraditório ou
> ambíguo na specification aprovada** que exija interrupção das etapas
> dependentes por conflito documental. As questões abaixo são pendências
> registradas com responsável. **Q-1 é condição de gate humano desta etapa**
> (confirmar o isolamento real da rede do piloto — fato não verificável no
> repositório, exigido pela security assessment própria); não impede a
> elaboração desta análise, mas o gate `analysis` só pode ser aprovado com essa
> confirmação humana. A specification só é atualizada se alguma questão virar
> decisão nova (não é o caso — QO-HN-001..005 estão resolvidas; o formato de
> `base_url` de Q-4 é concern funcional pré-existente, fora do escopo da spec).

| Questão | Quem resolve | Bloqueia |
|---------|--------------|----------|
| Q-1 — **Confirmar o isolamento real da rede do piloto (`192.168.0.0/24`)** — fato não verificável no repositório; a spec §5 atribui essa confirmação à Analysis e a security assessment própria (§5, "condição externa ao Implementation Plan (gate `analysis`)") a torna **condição de gate desta etapa**: a aceitação do SEC-HN-001 depende dessa premissa. Alcance de rede do backend até `http://192.168.0.238:8080` verificado apenas da máquina do workspace (3.7/R-HN-6) | PO/Operação (confirmação humana do isolamento da LAN do piloto) | **Condição de gate da etapa `analysis`** (confirmação humana); não bloqueia o implementationPlan em si |
| Q-2 — Redação final do registro RN-HN-002 (localização e texto; recomendação A-4(a); conteúdo pronto no §7 da security assessment própria, com escopo de canal inteiro) | PO, no gate do Implementation Plan | Não bloqueia a análise; condiciona apenas a redação documental do plano |
| Q-3 — **Restrição firme (sem ação):** a revalidação defensiva do test-connection (`service.py:214-215`) **não deve ser removida** — a condição 3 do §5 da security assessment própria é explícita ("QO-HN-003 **não** autoriza removê-la"); como usa a mesma função, a consistência com a nova regra é automática. Registrar no plano para que não seja "removida/corrigida" como redundância | Implementation Plan (registro/code review — condição 8) | Não bloqueia |
| Q-4 — **Formato de `base_url` para o Strata (concern funcional pré-existente — 3.9/R-HN-8):** o caso de uso citado na spec (`http://192.168.0.238:8080/v1`) seria aceito na validação e falharia (404) na chamada por duplicação de path no merge `httpx`. Alternativas A-6(a)-(d); **o Implementation Plan precisa decidir e cobrir com teste**. A specification não foi alterada; eventual mudança de comportamento é decisão humana posterior | PO + Implementation Plan | Não bloqueia a análise; condiciona a **aceitação funcional do piloto** (AC-HN-001 cita a URL com `/v1`) — o plano deve tratá-la |

## 8. Superfície de Identificação e Arquivos Previstos

> Lista **preliminar** para o Implementation Plan (nomes e organização finais
> pertencem à etapa `implementationPlan`; nada aqui é decisão de arquitetura).

### 8.1 Backend — alterados

- `backend/app/features/ai_providers/validation.py` — regra de scheme por kind
  (linhas 94-95) + apoio à detecção de IP literal RFC1918 (canonização
  existente, linhas 103-129, com normalização `ipv4_mapped` consistente —
  condição 1 do §5 da security assessment própria); atualização dos comentários
  SDD (linhas 1-3, 14-16) para referenciar REQ-HN-001/RN-HN-001. **Único
  arquivo de código esperado para a relaxação** (seção 4); **exceto se** o
  Implementation Plan escolher a alternativa A-6(b) ou A-6(c) para o formato de
  `base_url`/sufixo `/v1` (concern funcional pré-existente — 3.9/Q-4), que
  poderia tocar também `validation.py` (rejeição/normalização) ou
  `openai_compatible.py` (normalização no adapter) — decisão de plano.

### 8.2 Backend — testes (novos e preservados)

- `backend/tests/unit/features/ai_providers/test_validation.py` — revisão da
  parametrização de `test_cloud_kinds_require_https` + novos casos de A-5(i)/(iii)/(iv),
  incorporando a matriz mínima da condição 5 do §5 da security assessment
  própria (limites de faixa `172.15`/`172.32`/`100.64`, loopback, ULA,
  encodings não canônicos fail-closed, mapped IPv6 a decidir/testar) e o caso
  de formato de `base_url` decidido em A-6.
- `backend/tests/unit/features/ai_providers/test_service.py` — novos casos de
  criação/alteração com IP literal RFC1918 (A-5(ii));
  `test_create_cloud_provider_with_http_is_rejected` preservado (verificado —
  3.5).
- Preservados sem alteração (não regressão — AC-HN-004/005):
  `test_ollama_accepts_internal_http`, `test_https_is_accepted_for_every_kind`,
  `test_metadata_and_link_local_addresses_are_blocked`,
  `test_private_networks_remain_allowed`,
  `test_resolved_private_ip_is_allowed_at_connection_time`,
  `test_unresolvable_host_is_typed_error_at_connection_time`.

### 8.3 Documentação

- `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`
  — ajuste documental RN-HN-002 (A-4(a)(1)): nova subseção em §6 com o
  conteúdo do §7 da security assessment própria (risco de **canal inteiro**,
  orientação de sensibilidade da chave, gatilhos) + entrada em §8 Histórico.
  **Não** reabre o run terminal (declarado no próprio cabeçalho, linhas
  11-12; RN-HN-003; condição 6 do §5 da assessment própria).
- `docs/domains/product-management/allow-http-private-network-openai-compatible/security-assessment.md`
  — **já existe** (materializada pelo orquestrador; veredito ACEITÁVEL
  condicional, 0 blocking); nenhuma alteração por esta análise — suas
  condições (seção 5) e gatilhos (seção 6) são vinculadas às seções 4-7 acima.
- Artefatos de entrega do run `allow-http-private-network-openai-compatible`
  (etapa `traceability`): registro de RN-HN-002 como limite aceito (canal
  inteiro) + matriz de rastreabilidade AC-HN → testes (A-4(a)(2)).
- `docs/plan/backlog.md` — item AI-06: atualização de status pelo orquestrador
  após os gates (já consta "análise em andamento"; nenhuma edição por esta
  etapa além do registro).
- **Não alterados:** spec/traceability/security assessment de
  `cadastro-provedores-ia` (RN-HN-003), arquivo de run
  `cadastro-provedores-ia.json` (terminal), adapters, schemas, frontend,
  compose, dependências. A specification desta feature **não foi alterada**
  pela incorporação do concern funcional de `base_url`/`/v1` (Q-4/A-6) —
  eventual mudança é decisão humana posterior.

## 9. Interpretações (separadas dos fatos)

> Inferências e leituras do analista — não confirmadas por evidência direta de
> decisão humana ou requisito.

- **"Um único ponto de mudança de código" é leitura de código desta análise:**
  decorre de `CLOUD_KINDS` ser usado só na linha 94 (grep) e de todos os
  caminhos (create/update/test-connection) convergirem para
  `validate_base_url`; schemas e frontend não têm verificador de scheme
  (verificado). O Implementation Plan pode confirmar ou refutar.
- **Os testes existentes não quebram com a relaxação** é inferência a partir de
  os casos usarem hostname público (`api.exemplo.com`, 3.5) — RN-HN-001 exclui
  hostnames da relaxação. A confirmação é a própria suíte após a mudança.
- **A-4(a) (runbook §6.3 + entrega do run HN) é recomendação, não decisão:** a
  spec §15 manda decidir o ajuste documental "na Analysis", mas a redação e o
  aceite final pertencem ao Implementation Plan/PO (Q-2). A alternativa de nota
  no cabeçalho (A-4(b)) permanece válida.
- **Severidades da seção 5 são leituras do analista;** bloqueio/aceite é
  decisão humana (`sdd/docs/security-process.md`). O aceite de R-HN-1 e R-HN-3
  já foi dado pelo PO (opção B; QO-HN-001/002) — as severidades listadas
  registram o limite aceito, não um novo risco.
- **A verificação de alcance (3.7) é factível mas parcial:** HTTP 401 prova que
  o serviço existe e responde na rede do workspace; a assertiva de que o backend
  deployado alcançará o mesmo endereço é hipótese operacional (Q-1).
- **Reaproveitar `_canonical_ip_or_none` para a checagem RFC1918 é candidato
  natural, não requisito:** a spec exige "IP literal" (RN-HN-001) sem prescrever
  mecanismo; a canonização existente atende e mantém o fail-closed de formas
  ambíguas (SEC-001(a)), mas o plano pode escolher outra forma desde que o
  comportamento de RN-HN-001 seja preservado.
- A sugestão de nomes de subseção ("6.3 Limite aceito…") e de testes é
  candidata; a organização final pertence ao plano.
- **O concern funcional de `base_url`/`/v1` (3.9/R-HN-8) é fato empírico, mas a
  escolha do formato correto é do plano:** a duplicação de path foi verificada
  empiricamente (2026-12-24) e registrada na security assessment própria; porém
  qual alternativa (A-6(a)-(d)) adotar — convenção, normalização, rejeição ou
  orientação ao operador — é decisão do Implementation Plan/PO, não desta
  análise. A spec não foi alterada; a URL com `/v1` citada em §9.1/AC-HN-001
  permanece como está até decisão humana.
- **O escopo "canal inteiro" do risco RN-HN-002 (SEC-HN-001) é recomendação da
  avaliação de segurança, incorporada como fato documentado:** a spec RN-HN-002
  foca na `api_key`; a assessment própria recomenda registrar também payload e
  resposta (confidencialidade e integridade). Esta análise registra a
  recomendação e a vincula ao conteúdo do runbook (§7 da assessment), mas a
  redação final e o aceite são do Implementation Plan/PO (Q-2/A-4).
- **A condição de gate de Q-1 (isolamento real da rede do piloto) é pré-existente
  à relaxação e externa ao repositório:** não é um risco novo introduzido pela
  entrega; é a premissa que sustenta a aceitação do SEC-HN-001 e que a spec §5
  já atribuía à Analysis. A confirmação é humana.

---

## Registro de governança desta etapa

- Esta análise **não registra gates nem aprovações** e não altera o run
  `allow-http-private-network-openai-compatible` (a vinculação do artefato e a
  transição de etapa cabem ao orquestrador). Nenhum arquivo de run ou spec de
  outra feature foi alterado (RN-HN-003); a specification desta feature também
  não foi alterada pela incorporação do concern funcional de `base_url`/`/v1`.
- **Condição de gate humano desta etapa (Q-1):** confirmar o **isolamento real
  da rede do piloto (`192.168.0.0/24`)** — fato não verificável no repositório,
  exigido pela security assessment própria (§5, "condição externa ao
  Implementation Plan (gate `analysis`)") e já atribuído à Analysis pela spec
  §5. A aceitação do SEC-HN-001 depende dessa premissa; o gate `analysis` só
  deve ser marcado `approved` com essa confirmação humana. As demais pendências
  (Q-2..Q-4) têm responsável e não condicionam o gate desta etapa.
- **Avaliação de segurança própria já materializada** (`sdd-security`,
  `security-assessment.md` desta feature; veredito ACEITÁVEL condicional,
  SEC-HN-001..005, 0 blocking, `human_review_required: true`): suas condições
  (§5, itens 1-8) e gatilhos (§6) estão vinculadas às seções 4-7 desta análise.
  A relaxação de SEC-002 já foi decidida humana e documentalmente (opção B); a
  assessment própria confirma que não há achado blocking. Caso o Implementation
  Plan amplie superfície (novas faixas, kind, superfície de UI) ou adote A-6(b)/
  A-6(c), reavaliar com `sdd-security` (condição 8 / gatilho 5).
- Ao concluir, a etapa `analysis` **aguarda pedido de aprovação humana**
  (`control.py request allow-http-private-network-openai-compatible analysis`);
  somente uma confirmação humana — incluindo a de Q-1 — permite marcar
  `approved`.

## Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-24 | Criação da análise (rascunho) a partir da specification aprovada (`REQ-HN-001..004`, `RN-HN-001..003`, `AC-HN-001..006`, QO-HN-001..005 resolvidas), da baseline `cadastro-provedores-ia` (spec/security assessment/traceability/runbook — run terminal, não reaberto) e da verificação direta do código (`validation.py`, `service.py`, `registry.py`, adapters, schemas, worker) e testes existentes; verificação de alcance do alvo do piloto (HTTP 401 da máquina do workspace, com ressalva de topologia); riscos herdados da spec §17 + novos (R-HN-2, R-HN-6, R-HN-7); alternativas A-1..A-5 não decisórias, incluindo a recomendação de registro do risco RN-HN-002 (A-4); nenhuma questão bloqueante; nenhum gate criado; run não alterado | sdd-analysis (agente) via sessão orquestradora |
| 2026-12-24 | Repasse incorporado (sem reiniciar o trabalho): (1) concern funcional pré-existente — merge `httpx`/`base_url` duplica o path com sufixo `/v1` (verificado empiricamente 2026-12-24; `openai_compatible.py:56-60`) — registrado como fato (3.9), risco R-HN-8, alternativas A-6(a)-(d) não decisórias e Q-4 (plano deve decidir + cobrir com teste); specification **não** alterada. (2) Avaliação de segurança própria materializada (`security-assessment.md` desta feature; ACEITÁVEL condicional, SEC-HN-001..005, 0 blocking) integrada: escopo de canal inteiro do risco RN-HN-002 (R-HN-1/A-4/§7 da assessment), condições 1-8 do §5 como restrições técnicas (seção 4), fronteiras de faixa + canonicalização (3.9/seção 4), preservação da revalidação defensiva do test-connection (Q-3), condição de gate de isolamento da rede do piloto (Q-1, registro de governança), gatilhos (§6 da assessment). Nenhum gate criado; run não alterado | sdd-analysis (agente) via sessão orquestradora |