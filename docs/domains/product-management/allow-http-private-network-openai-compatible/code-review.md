# Code Review — `allow-http-private-network-openai-compatible`

> **Domínio:** `product-management` • **Feature:** `allow-http-private-network-openai-compatible`
> **Run SDD:** `docs/plan/sdd-runs/allow-http-private-network-openai-compatible.json`
> (etapa `codeReview` `in_progress` no momento desta revisão; `implementation` e
> `testing` `completed`; `traceability` `completed` com veredito
> **RASTREABILIDADE COMPLETA** — este relatório é evidência e **não registra
> gate nem altera o run**).
>
> **Entradas recebidas:** specification aprovada (gate 2026-12-24,
> `tiagoBarbano`), implementation-plan aprovado e validado (APTO na §10.8),
> security assessment ACEITÁVEL condicional (SEC-HN-001..005, condições 1–8
> do §5), traceability, e o diff de trabalho (`git status` / `git diff`)
> lido diretamente nas fontes — código, testes e runbook conferidos nesta
> revisão, sem aceitar resumo do implementador como evidência.
>
> Revisão independente da etapa 7 (`sdd/core/lifecycle.md`), conduzida em
> sessão nova. **Somente-leitura sobre código:** nenhum código, teste ou run
> foi alterado nesta revisão; a correção de qualquer achado bloqueante, se
> existisse, caberia a um implementador em follow-up. Não há achado bloqueante
> nesta revisão.

---

## 1. Escopo

Revisão do diff de trabalho contra:

1. **Specification aprovada** — REQ-HN-001..004, RN-HN-001..003,
   AC-HN-001..006, QO-HN-001..005.
2. **Implementation Plan** — §1.2 (regra proposta), §6.1/§6.2 corrigidas,
   §10.8 APTO (B-1/N-1/N-3 corrigidos e revalidados).
3. **Security assessment** — condições 1–8 do §5 e SEC-HN-001..005.
4. **Standards** — `sdd/standards/backend/python-coding-standards.md`,
   `sdd/standards/testing/python-pytest.md`,
   `sdd/standards/quality/code-review.md` e
   `sdd/standards/quality/definition-of-done.md`. Formato seguido do
   precedente `docs/domains/product-management/cadastro-provedores-ia/code-review.md`.

**Confirmação de escopo (diff conferido):**

- Produção: **único arquivo alterado** é
  `backend/app/features/ai_providers/validation.py` (constante
  `_RFC1918_NETWORKS`, helper `_is_rfc1918_ip_literal` e condição de scheme).
  `git diff --stat -- backend/app` confirma 1 arquivo (42 linhas: +38/−4).
- **Inalterados por `git diff`:** `service.py` (incl. revalidação
  `:214-215`), `openai_compatible.py`, `registry.py`, worker, frontend,
  compose, dependências — nenhum outro arquivo de regra de scheme foi tocado.
  Callers de `validate_base_url` são só `service.py:67`, `:124`, `:215`
  (grep reexecutado).
- Testes alterados: `test_validation.py`, `test_service.py`,
  `test_openai_compatible.py` (apenas adições — asserções vigentes
  preservadas, ver §4).
- Documentação: `runbook-ai-providers.md` §6.3 + §8 (Histórico).
- Artefatos não versionados do próprio run (specification, analysis, plan,
  security assessment, traceability, run JSON, backlog) são os documentos
  da entrega, não código.
- **Arquivo fora do escopo presente no diff:** a alteração de
  `pilar-1-fechar-piloto/specification.md` (QO-004 marcada como `resolvida`,
  entrada histórica de 2026-12-23, DOC-01 do backlog) é documental e
  pré-existente em relação a esta entrega — não é produção nem teste do run
  HN e não afeta nenhuma conclusão abaixo. Registrado aqui apenas para que
  o diff seja completo; não foi revisado como parte desta entrega.

## 2. Metodologia e evidências reexecutadas

- **Leitura integral** do diff e do estado final de `validation.py`
  (linhas 1–191), dos três arquivos de testes alterados e do runbook §6.3.
- **Suítes reexecutadas nesta revisão (2026-12-24):**
  - Escópica dos 3 arquivos da feature:
    `pytest tests/unit/features/ai_providers/test_validation.py
    tests/unit/features/ai_providers/test_service.py
    tests/unit/features/ai_gateway/test_openai_compatible.py -q`
    → **137 passed**.
  - Backend unit completo: `pytest tests/unit -q` → **503 passed,
    3 warnings** (warnings pré-existentes de `TestConnectionResponse`,
    achado I-3 do code review anterior, fora do escopo).
  - Verificação aritmética dos decimais com `ipaddress.ip_address`:
    `2130706433 → 127.0.0.1`; `167772165 → 10.0.0.5`;
    `16753920 → 0.255.165.0`; `2852039166 → 169.254.169.254` — confere com
    a revalidação §10.8 do plano e com os testes escritos.
  - `git diff --check` limpo.
- **Static checks não reexecutados nesta revisão:** `ruff`/`mypy` não
  estão instalados no `.venv` desta sessão (`No module named ruff/mypy`;
  `uv run --no-sync` falha ao spawnar). A afirmação do implementador de
  "sem novos achados (baseline comparado)" é registrada no run
  (`implementation.evidence`) e o diff a justifica por inspeção: helper
  tipado (`-> bool`), constante no mesmo estilo de `_BLOCKED_NETWORKS`,
  sem novos imports nem `# type: ignore`. Trata-se como evidência do
  implementador + inspeção do diff, não como reexecução independente
  (achado I-1, condição não bloqueante §7).
- **Não reexecutados por natureza:** frontend lint/`tsc --noEmit` (sem
  mudança de frontend nesta entrega — evidência do `testing`) e integração
  opt-in Mongo (indisponível — 1 passed/20 skipped sem flag, ressalva não
  bloqueante já registrada).

## 3. Conformidade com specification, plano e security assessment

### 3.1 Requisitos e ACs

| Item | Status | Evidência |
|---|---|---|
| REQ-HN-001 — `http` para `openai_compatible` só com **IP literal** RFC1918, criação e alteração | ✅ | `validation.py:48-52` (`_RFC1918_NETWORKS`), `:92-103` (helper sobre `_canonical_ip_or_none`), `:124-129`; callers `service.py:67` e `:124`. Novos: `test_openai_compatible_http_private_literal_is_accepted` (incl. `http://192.168.0.238:8080/v1`), `test_create_openai_compatible_http_private_literal`, `test_update_to_http_private_literal` |
| REQ-HN-001/RN-HN-001 — hostnames não contam | ✅ | Hostname → `_canonical_ip_or_none` retorna `None` → helper `False` (`:97-99`); sem resolução DNS na validação. `test_openai_compatible_http_outside_rfc1918_is_rejected` (`api.exemplo.com`, `host.docker.internal`) e `test_create_openai_compatible_http_hostname_is_rejected` |
| REQ-HN-002 — `anthropic` exige `https` em qualquer faixa (correção do desvio do plano) | ✅ | Condição final exige `kind == "openai_compatible"` (`:127`) — o snippet literal de §1.2 do plano delegava a todos os `CLOUD_KINDS` e relaxaria `anthropic`; a implementação corrigiu. `test_anthropic_http_private_literal_is_rejected` (`http://10.0.0.5`, `http://192.168.0.238:8080`) e `test_create_anthropic_http_private_literal_is_rejected` (falharam com o comportamento do snippet, passaram após a correção — registrado em traceability §7); preservado `test_cloud_kinds_require_https` |
| REQ-HN-003 — `ollama` inalterado | ✅ | `ollama` fora de `CLOUD_KINDS` (`:21`) e fora da condição (`:124-129`); caminho não alterado. Preservados `test_ollama_accepts_internal_http`, `test_https_is_accepted_for_every_kind` e a segunda parte de `test_create_cloud_provider_with_http_is_rejected` |
| REQ-HN-004 — blocklist e IP resolvido integrais | ✅ | Blocklist `:32-44`, `:137-142`; `_is_blocked_ip` `:83-89` inalterado; `assert_resolved_endpoint_safe` `:166-186` inalterado e preservado nos testes de IP resolvido. Novos: `test_blocked_addresses_remain_blocked_over_http_for_openai_compatible`, `test_ipv4_mapped_blocked_address_is_blocked`, `test_decimal_integer_metadata_is_rejected_for_openai_compatible` |
| AC-HN-001..006 | ✅ | 6/6 com testes novos ou preservados (matriz §2 da traceability, reexecutada aqui em 137/503 passed): criação/alteração RFC1918 (AC-HN-001); fora de faixa/hostname (AC-HN-002); `anthropic` (AC-HN-003); `ollama` (AC-HN-004); blocklist (AC-HN-005); criptografia/masking sem eco da chave (AC-HN-006 — `test_create_openai_compatible_http_private_keeps_masking_and_encryption`: ciphertext ≠ chave clara, `api_key_masked == "sk-***"`, chave ausente de resposta e auditoria) |
| RN-HN-001 — faixas fechadas | ✅ | Limites parametrizados: `172.15.0.1`, `172.32.0.1`, `9.0.0.1`, `100.64.0.1`, `127.0.0.1`, `[::1]`, `[::ffff:127.0.0.1]` rejeitados; decimais corretos §2 |
| RN-HN-002 — risco aceito documentado com escopo de canal inteiro | ✅ | Runbook §6.3 (`:396-448`): canal inteiro (chave, payload e resposta; confidencialidade e integridade), chave de baixa sensibilidade, formato sem `/v1`, gatilhos de reavaliação, aviso de UI adiado; entrada §8 |
| RN-HN-003 — sem reabrir run terminal | ✅ | Diff sem alteração em `cadastro-provedores-ia/specification.md`, `traceability.md`, `security-assessment.md` ou run JSON; runbook declara não registrar gate nem alterar o run |
| QO-HN-003 — test-connection sem revalidação adicional | ✅ | Revalidação defensiva preservada `service.py:214-215` com a mesma `validate_base_url` (consistência automática); QO-HN-003 não autorizava removê-la |
| QO-HN-004 — worker sem revalidação | ✅ | Diff sem alteração em `readiness_worker.py`, `registry.py` ou adapters |

### 3.2 Condições 1–8 da security assessment (§5)

| # | Condição | Status | Evidência |
|---|---|---|---|
| 1 | Ponto único sobre IP canônico, fail-closed | ✅ | Único ponto: `validate_base_url` (`:124-129`); helper reusa `_canonical_ip_or_none` com normalização `ipv4_mapped` como `_is_blocked_ip` (`:92-103`); encodings não canônicos propagam a exceção (`:95-96`, `:161-162`); sem comparação textual de prefixo |
| 2 | Ordem dos controles | ✅ | Allowlist de scheme (`:119-120`) → regra de kind com relaxação (`:124-129`) → credenciais embutidas (`:130-131`) → host (`:132-134`) → porta (`:135-136`) → blocklist (`:137-142`). Blocklist vale para `http` (teste dedicado). Micro-diferença aceite no plano §1.2: encoding não canônico é rejeitado antes das credenciais embutidas — ambas são `AIProviderValidationError` tipado (422) |
| 3 | Revalidação do test-connection preservada | ✅ | `service.py:214-215` inalterado (diff confirma) |
| 4 | Higiene de mensagens (sem eco de `api_key`/`base_url`) | ✅ | Nenhuma mensagem nova: a atual é mantida (`:129`), sem valor de `base_url` nem chave; credenciais embutidas rejeitadas (`:130-131`); teste dedicado `test_embedded_credentials_still_rejected_for_http_private`; erros do adapter genéricos (`openai_compatible.py:68-75`, inalterado) |
| 5 | Matriz de testes completa, sem perda de cobertura | ✅ | Novos + preservados conferidos (§3.1); decimais/mapped IPv6/encodings fail-closed com valores corretos §2; `test_cloud_kinds_require_https` e `test_create_cloud_provider_with_http_is_rejected` preservados com as asserções vigentes (hostname público → rejeitado) |
| 6 | Registro RN-HN-002 no runbook §6.3 com escopo de canal inteiro | ✅ | Runbook `:413-418` (canal inteiro), `:423-428` (sensibilidade), `:435-441` (gatilhos), `:442-443` (UI adiado) |
| 7 | Guards pós-piloto (backlog) | ⚠️ adiado, não bloqueante | Marcador de transporte na auditoria e aviso visual na UI (QO-HN-005, backlog P2) — registrados no runbook §6.3 como adiados por decisão do PO; fora do escopo atual |
| 8 | Code review com evidências vinculadas | ✅ (este relatório) | Evidências reexecutadas §2; nenhum outro ponto de `validate_base_url` tocado; nenhum segredo em logs/erros/auditoria (masking/criptografia testados) |

### 3.3 Qualidade e standards

- **Estilo / standards Python:** helper e constante seguem o padrão existente
  (tipos em todas as assinaturas, nomes `snake_case`/`UPPER_SNAKE_CASE`,
  imutabilidade por tupla de `ip_network`). Sem código morto, sem TODO,
  sem imports novos. Marcadores `SDD:` presentes em produção (`:1-6`, `:17-20`,
  `:46-47`, `:92-96`, `:121-123`) e em todos os testes novos
  (`REQ-HN-###`/`AC-HN-###`/`RN-HN-###`), incluindo o teste de merge.
- **Pytest:** nomes descritivos, parametrização por faixa/limite, testes
  isolados com `MockTransport` (sem DNS/POST ao vivo — `test_openai_compatible_merge_without_v1_suffix` com cliente real `httpx` verifica exatamente `http://192.168.0.238:8080/v1/chat/completions`, decisão A-6 do plano). Sem acesso a serviços externos reais nos novos testes.
- **Performance/observabilidade:** impacto desprezível — uma verificação
  `ip in network` sobre 3 redes por chamada de validação síncrona; nenhum
  log, métrica ou caminho novo introduzido (a relaxação vive no ponto de
  validação existente, sem mudança de superfície).

## 4. Achados

Severidades: `blocking` / `high` / `medium` / `low` / `info` (convenção do
precedente; classificação canônica `BLOCKER/REQUIRED/RISK/SUGGESTION/PASS`
equivalente). **Nenhum achado `blocking` ou `high`.**

### I-1 (info) — `ruff`/`mypy` não reexecutados nesta revisão

- **Âncora:** ambiente `.venv` sem `ruff`/`mypy` instalados (ver §2); run
  `implementation.evidence` registra "ruff/mypy sem novos achados (baseline
  comparado)".
- **Descrição:** a afirmação do implementador não foi reexecutada
  independentemente; o diff a justifica por inspeção (helper tipado, estilo
  existente, `git diff --check` limpo), mas inspeção não é reexecução.
- **Ação recomendada:** reexecutar `ruff check` e `mypy` sobre
  `validation.py` e os três arquivos de testes antes do gate `codeReview`
  (verificação de evidência, não correção). Não bloqueante.

### L-1 (low) — higiene de mensagens sem asserção de conteúdo nos novos testes

- **Âncora:** `test_validation.py:88-210` — os novos testes usam
  `pytest.raises(AIProviderValidationError)` sem `match=`; a mensagem atual
  (`validation.py:129`) é inalterada e não ecoa `base_url`/`api_key`, então
  a condição 4 está satisfeita por construção.
- **Ação recomendada:** adicionar `match="base_url must use https for cloud
  provider kinds"` a um dos novos testes de rejeição, fixando a higiene no
  teste. Não bloqueante.

### L-2 (low) — micro-diferença de precedência entre rejeições tipadas

- **Âncora:** `validation.py:124-129` (helper pode lançar fail-closed de
  encoding) precede a rejeição de credenciais embutidas (`:130-131`) quando
  a URL `http` tem ambos os problemas.
- **Descrição:** explicitada e aceita no plano §1.2; ambas são
  `AIProviderValidationError` (422) sem eco de valores. Não há contrato de
  precedência entre duas rejeições tipadas.
- **Ação recomendada:** nenhuma (manter conforme plano). Registrado como
  observação para a próxima revisão.

### I-2 (info) — pendências não bloqueantes herdadas da traceability

- Integração opt-in (Mongo/Redis indisponíveis) não executada; verificação
  operacional do piloto (passo 5 do plano §7: cadastrar
  `http://192.168.0.238:8080` sem `/v1` a partir do contêiner deployado e
  executar o teste de conexão) pertence à Etapa 8/operação.
- **Ação recomendada:** executar no gate/PR (Etapa 8), conforme já
  registrado; não bloqueia a revisão de código.

### PASS — itens verificados sem achado

- Desvio do plano corrigido (`kind == "openai_compatible"`, `:127`);
  asserções vigentes preservadas; decimais/mapped/encodings com valores
  corretos; runbook §6.3 com escopo de canal inteiro; nenhum segredo em
  logs/erros/auditoria (testes de masking/criptografia/eco da chave verdes).

## 5. Riscos remanescentes (aceitos ou a aceitar)

1. **Trânsito em texto plano na LAN (SEC-HN-001, MEDIUM)** — risco central
   aceito pelo PO (opção B / RN-HN-002): `api_key` e payload expostos a
   sniffer/MITM dentro da rede privada. Contido por escopo fechado (IP
   literal RFC1918 + `openai_compatible` + ADMIN), criptografia em repouso e
   masking integrais e registro no runbook §6.3 com gatilhos de
   reavaliação. Sem mitigação de transporte (opção A descartada).
2. **DNS rebinding residual (SEC-HN-003)** — aceito para o piloto
   (QO-HN-001): a relaxação vale só para IP literal; a verificação do IP
   resolvido na conexão permanece só para a blocklist.
3. **Ampliação marginal de SSRF (SEC-HN-002)** — consistente com a
   calibração §7.1/R-17 (ADMIN já tinha caminho equivalente via `ollama`);
   blocklist intacta.
4. **Guards pós-piloto (condição 7)** — adiados por decisão do PO
   (aviso visual na UI, backlog P2; marcador de transporte na auditoria).

## 6. Definition of Done (amostragem dos critérios gerais)

- ✅ Suítes verdes e reexecutadas nesta revisão (escópica 137; unit completo
  503).
- ✅ Suítes preservadas: `test_cloud_kinds_require_https`,
  `test_create_cloud_provider_with_http_is_rejected`, blocklist e IP resolvido
  verdes sem alteração.
- ✅ Sem código morto/TODO; marcadores `SDD:` completos; erros tipados
  (`AIProviderValidationError` → 422) sem eco de segredo.
- ✅ Segurança: IP canônico fail-closed, blocklist intacta, revalidação do
  test-connection preservada, criptografia/masking integrais.
- ✅ Documentação: runbook §6.3 + §8 com o risco aceito (RN-HN-002).
- ⚠️ Condições não bloqueantes: I-1 (reexecução ruff/mypy), I-2
  (integração opt-in + verificação operacional na Etapa 8).

## 7. Veredito

**APROVADO COM CONDIÇÕES (não bloqueantes).**

A implementação está limitada ao ponto único previsto (`validation.py`),
corrige o desvio do plano em favor de `anthropic` (`kind ==
"openai_compatible"`, `:127`), preserva `ollama`, blocklist, IP resolvido e
revalidação do test-connection, e cobre AC-HN-001..006 com testes reexecutados
(137 escópicos / 503 unit). As condições abaixo são de verificação e
pendência já registrada, não correção de código:

1. **(I-1)** Reexecutar `ruff check` e `mypy` sobre `validation.py` e os
   três arquivos de testes antes do gate `codeReview.approved`.
2. **(I-2)** Executar a integração opt-in e a verificação operacional do
   piloto na Etapa 8 (sem bloqueio para o gate de revisão).
3. **(Condição 7)** Manter os guards pós-piloto como backlog (aviso visual
   na UI, backlog P2; marcador de transporte na auditoria) conforme decisão
   do PO.

Itens `low`/`info` (L-1, L-2) são recomendações não bloqueantes.
Nenhum achado `blocking`; nenhuma correção de implementador é exigida.

---

*Relatório gerado por revisão independente (sessão isolada) em 2026-12-24.
Nenhum código de produção alterado, nenhum teste alterado, run não
modificado; somente este relatório foi criado.*

## 8. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-24 | Code review independente da Etapa 7 (veredito APROVADO COM CONDIÇÕES, não bloqueantes): escopo confirmado (único arquivo de produção `validation.py`), conformidade com REQ/RN/AC-HN e condições 1–8 da security assessment, decimais/mapped/encodings verificados, suítes reexecutadas (137 escópicos / 503 unit); nenhum achado bloqueante; nenhum código/teste/run alterado | Agente SDD Review (revisão independente) |
