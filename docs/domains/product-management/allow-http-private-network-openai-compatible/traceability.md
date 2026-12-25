# Traceability — Permitir `http` para `openai_compatible` em rede privada (RFC1918)

> **Domínio:** `product-management` • **Feature:** `allow-http-private-network-openai-compatible`
>
> **Specification:** `docs/domains/product-management/allow-http-private-network-openai-compatible/specification.md`
> (aprovada em 2026-12-24 por `tiagoBarbano`; REQ-HN-001..004, RN-HN-001..003,
> AC-HN-001..006, QO-HN-001..005 resolvidas)
>
> **Analysis:** `docs/domains/product-management/allow-http-private-network-openai-compatible/analysis.md`
> (aprovada em 2026-12-24 por `tiagoBarbano`; Q-1 confirmada: rede do piloto
> `192.168.0.0/24` isolada/local)
>
> **Implementation Plan:** `docs/domains/product-management/allow-http-private-network-openai-compatible/implementation-plan.md`
> (aprovado em 2026-12-24 por `tiagoBarbano`; decisões A-1..A-6, matriz §6,
> ordem §7; `planValidation` APTO na §10.8 — 43 âncoras conferidas e correção
> da §6.2 revalidada)
>
> **Security assessment:** `docs/domains/product-management/allow-http-private-network-openai-compatible/security-assessment.md`
> (veredito ACEITÁVEL para o piloto interno, condicional às condições 1–8 do §5;
> SEC-HN-001..005, 0 `blocking`)
>
> **Run SDD:** `docs/plan/sdd-runs/allow-http-private-network-openai-compatible.json`
> (etapa `traceability` `in_progress`; `implementation` e `testing` `completed`;
> gates anteriores aprovados por `tiagoBarbano`)
>
> **Status:** rascunho (aguarda revisão humana; este documento não registra
> gate nem altera o run)
>
> **Fonte original:** decisão do PO (`tiagoBarbano`) — opção B, conversa
> 2026-12-23/24 — registrada em
> `docs/domains/product-management/allow-http-private-network-openai-compatible/sources/decisao-po-allow-http-rede-privada.md`
> e no backlog AI-06.

---

## 1. Método de verificação

- Verificação **direta** de código e testes reais (não apenas declarativa):
  `backend/app/features/ai_providers/validation.py`,
  `backend/app/features/ai_providers/service.py`,
  `backend/app/features/ai_gateway/providers/openai_compatible.py`,
  `backend/tests/unit/features/ai_providers/test_validation.py`,
  `backend/tests/unit/features/ai_providers/test_service.py` e
  `backend/tests/unit/features/ai_gateway/test_openai_compatible.py`, além do
  runbook `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`
  §6.3 e §8.
- **Suíte unit reexecutada nesta etapa (2026-12-24):**
  `cd backend && python3 -m pytest tests/unit -q` → **503 passed, 0 failed**.
  Subconjunto dos 3 arquivos desta feature reexecutado: **137 passed**
  (`test_validation.py` + `test_service.py` + `test_openai_compatible.py`).
- **Evidência da etapa `testing` do run:** backend unit completo
  **503 passed/0 failed/0 skipped**; escópica
  `ai_providers` + `ai_gateway/test_openai_compatible.py` **193 passed**;
  frontend **lint + `tsc --noEmit` limpos** (sem mudança de frontend nesta
  entrega — diff de produção limitado a `validation.py`).
- **Integração opt-in (Mongo): não executada nesta etapa** — Mongo/Redis
  indisponíveis; sem flag, 1 passed/20 skipped na evidência do `testing`
  (gate opt-in funcionando). Ressalva não bloqueante (§9).
- **Ressalva do validador de IDs:** `sdd/scripts/check_traceability.py`
  reconhece apenas `REQ-\d{3}`/`AC-\d{3}`; os IDs desta entrega são
  `REQ-HN-###`/`AC-HN-###`/`RN-HN-###` (precedente `cadastro-provedores-ia`
  e `pilar-1-fechar-piloto`). A verificação de marcadores `SDD:` foi feita
  **manualmente** por conferência nominal dos arquivos/testes acima.
- **Diff de produção conferido:** único arquivo de produção alterado é
  `backend/app/features/ai_providers/validation.py` (constante, helper e
  condição de scheme); demais arquivos alterados são testes e o ajuste
  documental do runbook §6.3/§8. `service.py`, adapters, `registry.py`,
  worker, frontend e banco não foram alterados.

Convenção de status: `verde (unit)` = reexecutado nesta etapa (503 passed);
`verde (testing)` = evidência registrada na etapa `testing` do run.

## 2. Critérios de aceite → implementação → testes → evidência (AC-HN-001..006)

| AC | Critério (resumo, specification §14) | Implementação (arquivo:linha) | Testes reais verificados (arquivo + nome) | Evidência |
|----|--------------------------------------|--------------------------------|----------------------------------------------|-----------|
| AC-HN-001 | Criação e alteração de `openai_compatible` com `http` e IP literal RFC1918 aceitas, incluindo `http://192.168.0.238:8080/v1`; criptografia, masking e auditoria | `validation.py:48-52` (`_RFC1918_NETWORKS`), `:92-103` (`_is_rfc1918_ip_literal`), `:124-129` (condição com exceção restrita); criação `service.py:67`, alteração `service.py:124` | `test_validation.py#test_openai_compatible_http_private_literal_is_accepted` (parametrizado: `10.0.0.5`, `172.16.0.9`, `172.31.255.255`, `192.168.1.10`, `http://192.168.0.238:8080/v1`); `test_service.py#test_create_openai_compatible_http_private_literal`, `#test_update_to_http_private_literal`; A-6: `test_openai_compatible.py#test_openai_compatible_merge_without_v1_suffix` (cliente real `httpx` + `MockTransport`: `http://192.168.0.238:8080` → `.../v1/chat/completions`) | verde (unit) — 503 passed; 137 passed no subconjunto |
| AC-HN-002 | `http` fora de IP literal RFC1918 rejeitado, incluindo hostname público e hostname que resolva para faixa privada | `validation.py:92-103` (hostname → `_canonical_ip_or_none` retorna `None` → `False`); `:124-129` (rejeição pela mesma condição) | `test_validation.py#test_openai_compatible_http_outside_rfc1918_is_rejected` (parametrizado: `172.15.0.1`, `172.32.0.1`, `9.0.0.1`, `100.64.0.1`, `8.8.8.8`, `127.0.0.1`, `api.exemplo.com`, `host.docker.internal`); `#test_decimal_integer_loopback_is_rejected`, `#test_decimal_integer_outside_rfc1918_is_rejected`, `#test_ipv4_mapped_loopback_is_rejected`, `#test_non_canonical_encodings_fail_closed_for_openai_compatible`; `test_service.py#test_create_openai_compatible_http_hostname_is_rejected` | verde (unit) |
| AC-HN-003 | `http` continua rejeitado para `anthropic` em qualquer faixa; `https` continua aceito | `validation.py:124-129` (exceção só com `kind == "openai_compatible"`); `CLOUD_KINDS` preservado `:21` | Novos: `test_validation.py#test_anthropic_http_private_literal_is_rejected` (`http://10.0.0.5`, `http://192.168.0.238:8080`); `test_service.py#test_create_anthropic_http_private_literal_is_rejected`; Preservados: `test_validation.py#test_cloud_kinds_require_https`, `#test_https_is_accepted_for_every_kind` | verde (unit) |
| AC-HN-004 | `ollama` inalterado: `http` e `https` aceitos, validação idêntica | `validation.py:124-129` (condição só aplica a `CLOUD_KINDS`; `ollama` fora do conjunto) — sem alteração do caminho `ollama` | Preservados: `test_validation.py#test_ollama_accepts_internal_http`, `#test_https_is_accepted_for_every_kind`, `#test_private_networks_remain_allowed`; `test_service.py#test_create_cloud_provider_with_http_is_rejected` (segunda parte: `ollama` `http://ollama:11434` aceito) | verde (unit) |
| AC-HN-005 | Metadata/link-local continuam bloqueados, inclusive via `http`; blocklist e verificação do IP resolvido sem regressão | Blocklist preservada `validation.py:32-44`, `:137-142`; `_is_blocked_ip` `:83-89`; verificação do IP resolvido `validation.py:166-186` (`assert_resolved_endpoint_safe`) inalterada | Novos: `test_validation.py#test_blocked_addresses_remain_blocked_over_http_for_openai_compatible` (`169.254.169.254`, `100.100.100.200`, `[fe80::1]`, `[fd00::1]`), `#test_ipv4_mapped_blocked_address_is_blocked`, `#test_decimal_integer_metadata_is_rejected_for_openai_compatible`; Preservados: `#test_metadata_and_link_local_addresses_are_blocked`, `#test_alternative_ip_encodings_do_not_bypass_blocklist`, `#test_resolved_metadata_ip_is_blocked_at_connection_time`, `#test_resolved_private_ip_is_allowed_at_connection_time`, `#test_unresolvable_host_is_typed_error_at_connection_time` | verde (unit) |
| AC-HN-006 | `api_key` via `http` RFC1918 permanece criptografada em repouso, mascarada e nunca em texto claro em respostas/logs/erros | Preservados: criptografia/masking em `service.py` e `crypto.py` (fora do caminho de scheme); mensagem de erro genérica do adapter `openai_compatible.py:68-75` (SEC-004) | Novo: `test_service.py#test_create_openai_compatible_http_private_keeps_masking_and_encryption` (ciphertext ≠ chave clara, `api_key_masked == "sk-***"`, chave ausente da resposta e da auditoria); Preservados: `#test_create_valid_provider_is_listed_encrypted_and_audited`, `#test_test_connection_failure_does_not_echo_key`; `test_openai_compatible.py#test_openai_compatible_error_does_not_echo_credentials` | verde (unit) |

Cobertura: **6/6 ACs** com pelo menos um teste novo ou preservado confirmado
e reexecutado. Nenhuma célula da semente §19.1 da specification permanece
`pendente`.

## 3. Requisitos funcionais → implementação (REQ-HN-001..004)

| Req | Implementação verificada | Testes / evidência |
|-----|---------------------------|--------------------|
| **REQ-HN-001** — relaxação de scheme para `openai_compatible` em IP literal RFC1918, na criação e alteração | `validation.py:48-52` (`_RFC1918_NETWORKS`), `:92-103` (`_is_rfc1918_ip_literal` sobre `_canonical_ip_or_none`, com normalização `ipv4_mapped`), `:124-129` (condição delegando ao helper); criação `service.py:67`, alteração `service.py:124`, mesma função `validate_base_url` | §2 AC-HN-001/002 (novos parametrizados + service create/update); verde (unit) |
| **REQ-HN-002** — `anthropic` permanece com `https` obrigatório em qualquer faixa | `validation.py:124-129`: a exceção exige `kind == "openai_compatible"`; `anthropic` segue rejeitado | §2 AC-HN-003 (novos validation + service; preservado `test_cloud_kinds_require_https`); verde (unit) |
| **REQ-HN-003** — `ollama` inalterado | `ollama` fora de `CLOUD_KINDS` (`:21`) e fora da condição `:124-129`; caminho não alterado | §2 AC-HN-004 (preservados); verde (unit) |
| **REQ-HN-004** — controles existentes integrais: blocklist, IP resolvido, criptografia, masking, auditoria | Blocklist `:32-44`/`:137-142` e IP resolvido `:166-186` preservados; criptografia/masking/auditoria fora do diff (único arquivo de produção alterado: `validation.py`) | §2 AC-HN-005/006 (novos + preservados); verde (unit) |

## 4. Regras de negócio (RN-HN-001..003)

| ID | Regra | Implementação / verificação | Testes / evidência |
|----|-------|-------------------------------|--------------------|
| **RN-HN-001** — faixas RFC1918 exclusivamente (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), IP literal apenas | `validation.py:48-52` (`_RFC1918_NETWORKS`); `:92-103` (`_is_rfc1918_ip_literal`: hostnames → `None` → `False`; encodings não canônicos propagam exceção fail-closed de `_canonical_ip_or_none` `:146-163`) | Limites/hostnames/decimais/mapped IPv6: `test_openai_compatible_http_outside_rfc1918_is_rejected` (`172.15.x`, `172.32.x`, `100.64.x`, loopback, `host.docker.internal`, hostname público); `test_ipv4_mapped_rfc1918_literal_is_accepted` (`[::ffff:10.0.0.5]`); `test_ipv4_mapped_loopback_is_rejected`; `test_decimal_integer_rfc1918_is_accepted` (`167772165` → `10.0.0.5`); `test_decimal_integer_loopback_is_rejected` (`2130706433`); `test_decimal_integer_outside_rfc1918_is_rejected` (`16753920` → `0.255.165.0`); `test_non_canonical_encodings_fail_closed_for_openai_compatible` (octal/hex/leading zeros); verde (unit) |
| **RN-HN-002** — risco aceito e documentado: `api_key` em texto plano na rede privada; registro com escopo de canal inteiro | Runbook §6.3 (`runbook-ai-providers.md:396-448`): risco aceito (IP literal RFC1918, PO opção B), **escopo de canal inteiro** (chave, payload de generation e resposta; confidencialidade **e** integridade), o que não muda, chave de baixa sensibilidade, formato sem `/v1`, gatilhos de reavaliação e aviso de UI adiado; entrada em §8 Histórico (`:569-574`) | Documental verificado; preservado em código: criptografia/masking via `test_create_openai_compatible_http_private_keeps_masking_and_encryption` (§2 AC-HN-006) |
| **RN-HN-003** — referência sem reabrir o run terminal `cadastro-provedores-ia` | Confirmação por `git diff --stat` nesta etapa: **não tocados** `cadastro-provedores-ia/specification.md`, `traceability.md`, `security-assessment.md` e `docs/plan/sdd-runs/cadastro-provedores-ia.json`; único arquivo de `cadastro-provedores-ia` alterado é o runbook (ajuste documental §6.3/§8, que declara não registrar gate nem alterar o run) | Verificação direta de diff; sem gate registrado por este documento |

## 5. Achados de segurança (security-assessment.md, SEC-HN-001..005)

| ID | Achado | Controle implementado/preservado + teste de guarda |
|----|--------|----------------------------------------------------|
| **SEC-HN-001** (MEDIUM) — trânsito em texto plano na LAN: `api_key` e payload completo expostos a sniffer/MITM; registro com escopo de canal inteiro | Runbook §6.3 (`:413-418`) registra canal inteiro (chave, payload, resposta; confidencialidade e integridade) + orientação de chave de baixa sensibilidade (`:423-428`) e gatilhos (`:435-441`); criptografia/masking preservados | `test_service.py#test_create_openai_compatible_http_private_keeps_masking_and_encryption`; verde (unit). Sem mitigação de transporte (opção A descartada pelo PO) — risco aceito RN-HN-002 |
| **SEC-HN-002** (LOW) — ampliação marginal de SSRF via `openai_compatible` http a qualquer host RFC1918:porta | Blocklist intacta `validation.py:32-44`/`:137-142` (metadata/link-local/ULA/`0.0.0.0`); condição `:124-129` só relaxa scheme, não a blocklist | `test_validation.py#test_blocked_addresses_remain_blocked_over_http_for_openai_compatible`, `#test_ipv4_mapped_blocked_address_is_blocked`, `#test_decimal_integer_metadata_is_rejected_for_openai_compatible`; preservados `#test_metadata_and_link_local_addresses_are_blocked` e `#test_alternative_ip_encodings_do_not_bypass_blocklist`; verde (unit) |
| **SEC-HN-003** (INFO) — DNS rebinding/TOCTOU: regra IP-literal-apenas elimina o vetor na superfície `http`; normalização `ipv4_mapped` consistente | Helper sobre IP canônico `validation.py:92-103` reutilizando `_canonical_ip_or_none` e normalização `ipv4_mapped` como `_is_blocked_ip` (`:83-89`); verificação do IP resolvido permanece só para blocklist (`:166-186`) | `test_ipv4_mapped_rfc1918_literal_is_accepted`, `#test_ipv4_mapped_blocked_address_is_blocked`, `#test_ipv4_mapped_loopback_is_rejected`; decimais: `#test_decimal_integer_rfc1918_is_accepted`, `#test_decimal_integer_loopback_is_rejected`, `#test_decimal_integer_outside_rfc1918_is_rejected`, `#test_decimal_integer_metadata_is_rejected_for_openai_compatible`; `#test_non_canonical_encodings_fail_closed_for_openai_compatible`; verde (unit) |
| **SEC-HN-004** (LOW) — scope creep: kinds/faixas/superfícies além do decidido; preservar revalidação do test-connection | Restrição `kind == "openai_compatible"` em `validation.py:127` (desvio do plano corrigido, §7); revalidação defensiva preservada `service.py:214-215` (não removida); worker sem revalidação (diff sem alteração em worker/`registry.py`) | `test_validation.py#test_anthropic_http_private_literal_is_rejected`, `test_service.py#test_create_anthropic_http_private_literal_is_rejected`; limites de faixa em `#test_openai_compatible_http_outside_rfc1918_is_rejected`; preservados `test_ollama_accepts_internal_http`/`test_https_is_accepted_for_every_kind`; verde (unit) |
| **SEC-HN-005** (INFO) — logs/erros/auditoria: higiene de mensagens (sem eco de `api_key` nem de `base_url`) | Mensagem atual mantida em `validation.py:129` (A-3, sem nova mensagem); credenciais embutidas rejeitadas `:130-131`; erros do adapter genéricos `openai_compatible.py:68-75` (SEC-004 preservado) | `test_validation.py#test_embedded_credentials_still_rejected_for_http_private`; `test_openai_compatible.py#test_openai_compatible_error_does_not_echo_credentials`; `test_service.py#test_test_connection_failure_does_not_echo_key`, `#test_create_openai_compatible_http_private_keeps_masking_and_encryption`; verde (unit) |

Todos os 5 achados possuem controle implementado/preservado e teste de guarda
nominal. Condições 1–8 da security assessment estão rastreadas: 1–5 na
implementação/testes acima, 6 no runbook §6.3, 7 (guards pós-piloto/backlog)
como pendência não bloqueante (§9), 8 para a Etapa 7 (code review, ainda
não iniciada).

## 6. Questões em aberto resolvidas (QO-HN-001..005)

| Questão | Decisão do PO | Como foi implementada / verificada |
|---------|---------------|------------------------------------|
| **QO-HN-001** — checagem apenas no IP literal do `base_url`; IP resolvido só para blocklist | IP literal apenas; rebinding residual aceito para o piloto | `_is_rfc1918_ip_literal` sobre `_canonical_ip_or_none` (`validation.py:92-103`); `assert_resolved_endpoint_safe` (`:166-186`) preservado só para blocklist; testes mapped/decimal/hostname (§2, §4) |
| **QO-HN-002** — apenas IP literal RFC1918; hostnames não contam | Hostnames exigem `https` | Hostname → `None` → `False` (`validation.py:97-99`); `test_openai_compatible_http_outside_rfc1918_is_rejected` (`api.exemplo.com`, `host.docker.internal`) e `test_create_openai_compatible_http_hostname_is_rejected` |
| **QO-HN-003** — teste de conexão sem revalidação adicional | Usa o `base_url` já validado/persistido | `service.py:214-215` preservado com a mesma `validate_base_url` (consistência automática, sem regra mais estrita); nenhum arquivo de teste de conexão alterado além do preservado `test_openai_compatible_test_connection` |
| **QO-HN-004** — regra só na validação de cadastro/alteração; worker sem revalidação | Worker usa configuração persistida | Diff sem alteração em `workers/readiness_worker.py`, `registry.py` ou adapters; caminhos de produção (`openai_compatible.py:50-55`) só verificam IP resolvido contra blocklist. Verificado por diff + suíte unit 503 passed |
| **QO-HN-005** — aviso visual na UI adiado | Por ora só runbook; UI para depois do piloto (backlog P2) | Runbook §6.3 (`:442-443`) e §8 (`:569-574`) registram o adiamento; sem mudança de frontend nesta entrega |

## 7. Desvio do plano registrado (correção na implementação)

O snippet literal de §1.2 do Implementation Plan (linhas 77–80) delegava a
exceção a `_is_rfc1918_ip_literal` para **todos** os `CLOUD_KINDS`:

```python
if kind in CLOUD_KINDS and scheme != "https" and not _is_rfc1918_ip_literal(parsed.hostname or ""):
```

Essa forma relaxaria também `anthropic` em faixa RFC1918, contradizendo
REQ-HN-002/AC-HN-003. A implementação corrigiu a condição final
(`validation.py:124-129`) para exigir `kind == "openai_compatible"`:

```python
if (
    kind in CLOUD_KINDS
    and scheme != "https"
    and not (kind == "openai_compatible" and _is_rfc1918_ip_literal(parsed.hostname or ""))
):
```

Evidência: conforme registrado na etapa `implementation`, os testes de
`anthropic` (`test_anthropic_http_private_literal_is_rejected` e
`test_create_anthropic_http_private_literal_is_rejected`) **falharam
inicialmente** com o comportamento do snippet literal e **passaram após a
correção** — reexecutados nesta etapa dentro da suíte unit de 503 passed.
O plano aprovado não foi reaberto para essa correção; ela é registrada aqui
como desvio corrigido, não como alteração do artefato de plano.

## 8. Decisões do plano (A-1..A-6) — rastreio breve

| Decisão | Implementação verificada |
|---------|---------------------------|
| A-1(b) — helper dedicado `_is_rfc1918_ip_literal`, `CLOUD_KINDS` preservado | `validation.py:92-103`, `:21`, `:124-129` |
| A-2 — constante `_RFC1918_NETWORKS` no estilo de `_BLOCKED_NETWORKS` | `validation.py:48-52` |
| A-3 — mensagem de erro atual mantida | `validation.py:129` (sem nova mensagem; higiene SEC-HN-005) |
| A-4(a) — runbook §6.3 + §8 + traceability do run HN | `runbook-ai-providers.md:396-448`, `:569-574`; este documento |
| A-5 — revisão preservando asserções vigentes + novos casos | Preservados: `test_cloud_kinds_require_https`, `test_create_cloud_provider_with_http_is_rejected`; novos: §2 |
| A-6(a) — convenção sem `/v1` no cadastro do Strata | Runbook §6.3 (`:429-434`); `test_openai_compatible_merge_without_v1_suffix` (URL final sem duplicação); validação continua aceitando a forma com `/v1` (`test_openai_compatible_http_private_literal_is_accepted`) |

## 9. Lacunas e pendências explícitas

1. **Integração opt-in (Mongo) não executada** — Mongo/Redis indisponíveis
   nesta sessão; sem flag, 1 passed/20 skipped (gate opt-in funcionando,
   evidência da etapa `testing`). Não bloqueante; não há mudança de banco
   nesta entrega.
2. **Verificação operacional do piloto pendente (passo 5 do plano §7)** —
   cadastrar `http://192.168.0.238:8080` (sem `/v1`) a partir do contêiner
   do backend deployado e executar o teste de conexão (R-HN-6). Não é
   código nem teste; pertence à Etapa 8/operação, não bloqueia a
   rastreabilidade.
3. **Guards pós-piloto (condição 7 da security assessment)** — marcador de
   transporte na auditoria e aviso visual na UI (QO-HN-005, backlog P2):
   adiados por decisão do PO, registrados no runbook §6.3. Não bloqueantes.
4. **Ressalva do validador de IDs** (`REQ-HN-###`/`AC-HN-###` não reconhecidos
   por `check_traceability.py`/`validate_run.py`) — precedente aceito,
   verificação manual nesta etapa (§1).
5. **Etapa 7 (code review) ainda não iniciada** — a condição 8 da security
   assessment (revisão com evidências vinculadas) depende dessa etapa; este
   documento não a antecipa.

Nenhuma lacuna bloqueante de rastreabilidade: todos os ACs, REQs, RNs, SECs
e QOs possuem implementação e verificação nominal.

## 10. Veredito

**RASTREABILIDADE COMPLETA**, com as ressalvas não bloqueantes listadas na §9
(integração opt-in não executada; verificação operacional do piloto pendente
para a Etapa 8; guards pós-piloto adiados; ressalva do validador de IDs).

- 6/6 AC-HN → testes reais nominais (§2);
- 4/4 REQ-HN → implementação em `validation.py` (§3);
- 3/3 RN-HN (§4), incluindo o registro RN-HN-002 no runbook §6.3/§8 e a
  não edição dos artefatos do run terminal (RN-HN-003);
- 5/5 SEC-HN com controle e teste de guarda (§5);
- 5/5 QO-HN resolvidas e implementadas (§6);
- desvio do plano (relaxação de `anthropic`) corrigido e evidenciado (§7);
- planValidation §10.8 APTO, com a matriz §6.2 corrigida e revalidada.

## 11. Evidências

- Reexecução nesta etapa (2026-12-24): `cd backend && python3 -m pytest
  tests/unit -q` → **503 passed, 0 failed**; subconjunto
  `test_validation.py` + `test_service.py` + `test_openai_compatible.py` →
  **137 passed**.
- Run `allow-http-private-network-openai-compatible`, etapas `implementation`
  e `testing` (`completed`, aprovadas por `tiagoBarbano`): escópica
  **193 passed**; frontend lint + `tsc --noEmit` limpos; integração opt-in
  não executada (Mongo/Redis indisponíveis).
- Artefatos verificados por leitura direta: specification (aprovada),
  analysis, implementation-plan (§10/§10.8 APTO), security-assessment,
  `validation.py`, os três arquivos de testes e runbook §6.3/§8.

## 12. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-24 | Criação da matriz de rastreabilidade (Etapa 6) com verificação direta de código/testes; suíte unit reexecutada (503 passed); desvio do plano (snippet §1.2 relaxando `anthropic`) registrado como corrigido na implementação; nenhuma alteração em código, run JSON ou gates | Agente SDD (traceability) |
