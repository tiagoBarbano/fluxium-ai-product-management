# Implementation Plan — Permitir `http` para `openai_compatible` em rede privada (RFC1918)

> **Domínio:** `product-management` • **Feature:** `allow-http-private-network-openai-compatible`
>
> **Specification:** `docs/domains/product-management/allow-http-private-network-openai-compatible/specification.md`
> (gate `specification` `approved` em 2026-12-24 por `tiagoBarbano`)
>
> **Analysis:** `docs/domains/product-management/allow-http-private-network-openai-compatible/analysis.md`
> (gate `analysis` `approved` em 2026-12-24 por `tiagoBarbano`; Q-1 confirmada pelo PO:
> rede do piloto `192.168.0.0/24` isolada/local)
>
> **Security assessment:** `docs/domains/product-management/allow-http-private-network-openai-compatible/security-assessment.md`
> (veredito **ACEITÁVEL para o piloto interno**, condicional às condições 1–8 do §5;
> achados SEC-HN-001..005, 0 `blocking`)
>
> **Run SDD:** `docs/plan/sdd-runs/allow-http-private-network-openai-compatible.json`
>
> **Status:** `in_progress` — plano em elaboração para aprovação humana do gate
> `implementationPlan`. Não aprovado; não implementado. Este documento **não**
> registra gate, não altera o run e não cria aprovação.

O plano deriva da Specification aprovada e usa a Analysis como mapa de impactos
e evidências. Não copia nem cria requisitos; as decisões funcionais aprovadas
permanecem na Specification. Este documento decide apenas questões técnicas
(A-1..A-6 da Analysis) e a ordem de implementação. A implementação só começa
quando `implementationPlan` e `planValidation` estiverem `approved` no run.

---

## 1. Arquitetura Proposta

### 1.1 Visão geral

A relaxação é um único ponto de mudança de produção: a regra de scheme por
`kind` em `validate_base_url` (`backend/app/features/ai_providers/validation.py:94-95`).
Todos os caminhos de validação convergem para essa função:

- **Criação:** `service.py:67` — `validate_base_url(kind, request.base_url)`.
- **Alteração:** `service.py:124` — `validate_base_url(document["kind"], request.base_url)`
  (kind persistido, sem kind-swap).
- **Teste de conexão:** `service.py:214-215` — revalidação defensiva da URL
  persistida com a mesma função. **Não removida** (condição 3 da security
  assessment; Q-3 da Analysis é restrição firme: QO-HN-003 não autoriza
  removê-la). Como a relaxação vive dentro de `validate_base_url`, a
  consistência com a nova regra é automática nesse caminho.
- **Worker de produção:** `backend/app/workers/readiness_worker.py:129-146` —
  usa a configuração persistida sem revalidar scheme/faixa (QO-HN-004,
  comportamento aceito); a verificação do IP resolvido contra a blocklist
  permanece dentro do adapter (`openai_compatible.py:50-55` via `common.py`).

Nenhum outro verificador de scheme existe: schemas de request (`schemas/requests.py:12,24`)
aceitam `base_url` como string livre sem constraint de scheme; o frontend
(`provider-management.tsx:192`) usa `<input type="url">` sem checagem de scheme.
Portanto a única mudança de produção altera o domínio de valores aceitos para
`base_url` de `openai_compatible`, sem tocar banco, contratos HTTP, DTOs,
adapters, registry ou worker.

### 1.2 Regra proposta (único ponto de alteração)

`validate_base_url` passa a aceitar `http` para `openai_compatible` **somente**
quando o host é um IP literal canônico em RFC1918 (`10.0.0.0/8`, `172.16.0.0/12`,
`192.168.0.0/16`). A checagem incide sobre o IP **canônico** (condição 1 da
security assessment), não sobre comparação textual de prefixo de host:

- Nova constante `_RFC1918_NETWORKS` (três `ipaddress.ip_network`), no mesmo
  estilo de `_BLOCKED_NETWORKS` (`validation.py:33-38`).
- Novo helper `_is_rfc1918_ip_literal(host: str) -> bool` que reutiliza
  `_canonical_ip_or_none` (`validation.py:112-129`), normaliza `ipv4_mapped`
  exatamente como `_is_blocked_ip` (`validation.py:70-73`) e verifica
  pertencimento às três redes. Hostnames retornam `None` de
  `_canonical_ip_or_none` → `False` (RN-HN-001: hostnames não contam).
  Encodings ambíguos (octal/hex/leading zeros) **não são convertidos para
  `False`**: a exceção `AIProviderValidationError` de `_canonical_ip_or_none`
  se propaga (fail-closed, SEC-001(a)).
- A condição existente (`validation.py:94-95`) passa a delegar ao helper:

```python
if kind in CLOUD_KINDS and scheme != "https" and not _is_rfc1918_ip_literal(parsed.hostname or ""):
    raise AIProviderValidationError("base_url must use https for cloud provider kinds")
```

- **Ordem de controles preservada** (condição 2): allowlist de schemes
  (`:92-93`) → regra de kind com relaxação (`:94-95`) → credenciais embutidas
  (`:96-97`) → host obrigatório (`:98-100`) → faixa de porta (`:101-102`) →
  blocklist/canonicalização (`:103-108`). A blocklist continua valendo para
  URLs `http`. Micro-diferença aceita: quando um `http` de cloud tem *ambos*
  encoding não-canônico e credenciais embutidas, a rejeição por encoding
  (fail-closed) precede a de credenciais — ambas são `AIProviderValidationError`
  tipado (422), sem eco de `base_url`/`api_key` (condição 4); não há contrato
  de precedência entre duas rejeições tipadas.
- **Decisão de IPv4-mapped (IPv6 `::ffff:`):** a normalização `ipv4_mapped`
  faz o helper tratar `http://[::ffff:10.0.0.5]` como o IP canônico
  `10.0.0.5` → **aceito** para `openai_compatible` com `http`. A mesma
  normalização já existe em `_is_blocked_ip`; usar o mesmo mecanismo em
  ambos os lados mantém a canonicalização única. `http://[::ffff:169.254.169.254]`
  permanece **bloqueado** pela blocklist (169.254.0.0/16 via `ipv4_mapped`),
  independentemente da regra de scheme; `http://[::ffff:127.0.0.1]` e
  `http://[::1]` são rejeitados para o kind (loopback não é RFC1918).
- **Inteiro decimal** segue a canonicalização existente (`:120-124`): se o
  inteiro canônico cai em RFC1918, a relaxação aplica; se cai em faixa
  bloqueada, a blocklist rejeita; se excede `0xFFFFFFFF`, erro de encoding
  não suportado. O helper não introduz nova regra de parsing.
- Comentários SDD das linhas 1–3 e 14–16 são atualizados para citar
  REQ-HN-001/RN-HN-001 e a exceção `openai_compatible` + IP literal RFC1918.

### 1.3 Formato de `base_url` do Strata (A-6, concern pré-existente)

O merge do `httpx` em `openai_compatible.py:56-60` acrescenta
`/v1/chat/completions` ao `base_url` (`:31` faz `rstrip("/")`). Com sufixo
`/v1`, a URL final duplica o path (`.../v1/v1/chat/completions` → 404) —
fato verificado empiricamente em 2026-12-24 (Analysis §3.9/R-HN-8).
**Decisão deste plano (A-6(a)):** convenção documentada — cadastrar o Strata
**sem** prefixo de versão: `http://192.168.0.238:8080` (não
`http://192.168.0.238:8080/v1`). A validação **continua aceitando** a forma
com `/v1` (AC-HN-001 exige a aceitação na validação, inclusive
`http://192.168.0.238:8080/v1`), mas a operação correta do piloto usa a
forma sem `/v1`; a orientação fica no runbook (§6.3) e é coberta por teste
de merge do adapter (§6). Não há normalização nem rejeição do sufixo:
mudariam o valor persistido ou endureceriam a validação além do decidido
na spec. O teste de merge usa o cliente real `httpx` (não o fake) para
provar que, sem `/v1`, a URL final é exatamente
`http://192.168.0.238:8080/v1/chat/completions`.

### 1.4 Fluxo de dados e fronteiras

```
ADMIN (API/UI existente) → AIProviderService.create/update (validate_base_url)
  → persistência MongoDB (api_key criptografada, masking na resposta, auditoria)
  → OpenAICompatibleProvider (base_url persistido) → httpx /v1/chat/completions
```

A relaxação não altera nenhuma fronteira: criptografia em repouso
(`crypto.py`, `service.py:80-82`), masking (`service.py:247-279`), auditoria
(`service.py:281-306`), blocklist SSRF e verificação de IP resolvido na
conexão (`validation.py:132-152`) permanecem integrais (REQ-HN-004).

---

## 2. Alternativas Técnicas Consideradas (resolução de A-1..A-6 da Analysis)

| Alt. | Questão | Decisão deste plano | Justificativa |
|------|---------|---------------------|---------------|
| **A-1** | Forma de codificar a relaxação em `validation.py` | **(b) Helper dedicado** `_is_rfc1918_ip_literal`, com `CLOUD_KINDS` preservado | Ponto único testável isoladamente, clareza para revisão de segurança; `anthropic` intocado (continua exigindo `https` em qualquer faixa). (a) cresceria a condição misturando kind × faixa; (c) mudaria o significado do símbolo `CLOUD_KINDS` (comentário SDD SEC-002) e induziria a leitura de que `openai_compatible` saiu da classe de nuvem — SEC-002 permanece, só relaxada para um caso |
| **A-2** | Definição das faixas RFC1918 | **Constante de módulo** `_RFC1918_NETWORKS` (três `ipaddress.ip_network`) | Mesmo estilo de `_BLOCKED_NETWORKS` (`:33-38`); legibilidade e reuso em testes; evita tupla inline duplicada na condição |
| **A-3** | Mensagem de erro para rejeição fora de RFC1918 | **Manter a mensagem atual** (`base_url must use https for cloud provider kinds`) | Contrato 422 estável; a UI não faz parsing de mensagens; nenhuma nova mensagem é necessária (aceitação não gera mensagem). Higiene preservada: sem eco de `base_url`/`api_key` (condição 4) |
| **A-4** | Onde registrar o risco aceito RN-HN-002 | **(a)** — §6.3 do runbook + entrada em §8 (Histórico) + artefato de `traceability` do run HN | Recomendação da Analysis adotada. O runbook declara não registrar gate nem alterar run (`runbook-ai-providers.md:11-12`), então editá-lo não reabre o run terminal; o padrão §7.1 da security assessment manda registrar risco residual aceito no runbook. (b) nota no cabeçalho é menos discoverável para quem consulta operações; (c) documento standalone fragmenta a documentação operacional |
| **A-5** | Estratégia de testes | **Revisão preservando asserções vigentes + novos casos** (matriz §6) | Os testes existentes usam hostname público (`api.exemplo.com`) e permanecem verdadeiros (hostname não conta para a relaxação). Revisão é de cobertura, não de inversão de asserção (NFR-MVP-010). Cada AC-HN-001..006 tem ao menos um teste com marcadores `SDD: REQ-HN-###`/`AC-HN-###` |
| **A-6** | Formato de `base_url` para o Strata | **(a) Convenção documentada sem `/v1`** + orientação no runbook §6.3 + teste de merge do adapter | Zero mudança de código na validação (AC-HN-001 preservado); a forma sem `/v1` é a única que o merge do `httpx` trata corretamente. (b) normalização mudaria o valor persistido e o comportamento para todos os kinds; (c) rejeitar `/v1` contradiria AC-HN-001 (aceitação na validação do caso do piloto com `/v1`); (d) apenas orientação não fixa a convenção como regra operacional — (a) fixa a convenção e a prova por teste |

---

## 3. Riscos Técnicos, Modos de Falha e Limites

> R-HN-1..R-HN-8 herdados da Analysis §5 (com mitigação deste plano); condições
> 1–8 da security assessment são restrições firmes, não alternativas. Severidade:
> leitura do plano; bloqueio/aceite é decisão humana.

| # | Risco / Modo de falha | Mitigação / Controle neste plano | Responsável |
|---|--------|----------|----------|
| R-HN-1 | **Risco central (aceito):** trânsito em texto plano na LAN — `api_key` **e payload completo** (prompts/assessments) e resposta expostos a sniffer/MITM (confidencialidade **e** integridade) | Escopo fechado a IP literal RFC1918 + `openai_compatible`; ator ADMIN; cripto em repouso e masking integrais; registro RN-HN-002 com **escopo de canal inteiro** (security assessment §7) no runbook §6.3; orientação de chave de baixa sensibilidade; gatilhos de reavaliação (§6 da security assessment). Premissa de rede isolada confirmada pelo PO na etapa `analysis` (Q-1) | PO / Operação |
| R-HN-2 | Relaxação fora do escopo: hostname contando como "privado", `anthropic` relaxado, ou regressão da blocklist/IP resolvido | Helper sobre IP canônico (não textual); testes de guarda §6 (limites de faixa, hostname público e que resolve para privado, `anthropic` com IP privado); code review etapa 7 confirmando que apenas `validation.py` mudou | Implementador / Code review |
| R-HN-3 | DNS rebinding: hostname que resolve para IP privado não é contemplado pela relaxação | Regra IP-literal-apenas elimina o vetor na superfície `http`; verificação de IP resolvido permanece somente para a blocklist (`validation.py:132-152`); risco residual aceito para o piloto (QO-HN-001/002) | PO (aceite) |
| R-HN-4 | Ampliação indevida em implementações futuras (outras faixas/kinds/superfícies) | RN-HN-001 (faixas fechadas), REQ-HN-002/003; plano não cria nenhuma exceção adicional; A-6 não toca a validação | Implementador / Code review |
| R-HN-5 | Gatilho de reavaliação não observado (piloto fora de rede isolada, mais tenants, serviços sensíveis na rede) | Gatilhos de reavaliação do §6 da security assessment registrados no runbook §6.3; reavaliar com `sdd-security` antes de uso fora do piloto | PO / Operação |
| R-HN-6 | Alcance de rede verificado apenas da máquina do workspace (HTTP 401), não do contêiner do backend deployado | Verificação operacional no cadastro do piloto (passo 5 da ordem); não bloqueia código. Q-1 confirmado pelo PO | Operação |
| R-HN-7 | Ajuste documental no runbook da feature terminal interpretado como reabertura de run | §6.3 + §8 apenas; entrada de §8 referencia o run HN; nenhum arquivo de run terminal é alterado (RN-HN-003) | Implementador |
| R-HN-8 | Merge `httpx` duplica o path com sufixo `/v1` (404 na chamada) | A-6(a): convenção sem `/v1` no cadastro do Strata; runbook §6.3; teste de merge do adapter com cliente real `httpx` | Implementador / Operação |
| **Novo (plano)** | Decisão de IPv4-mapped (`::ffff:`) — comportamento não decidido na spec/analysis | Decisão explícita neste plano (§1.2): aceito quando `ipv4_mapped` é RFC1918, bloqueado quando é faixa bloqueada; testado nos dois sentidos | Implementador |
| **Novo (plano)** | Inteiro decimal canônico em RFC1918 seria aceito pela relaxação | Comportamento derivado da canonicalização existente; testado explicitamente (§6) para que a decisão não seja implícita | Implementador |

---

## 4. Componentes Envolvidos

- **`validate_base_url` / `_canonical_ip_or_none` / `_is_blocked_ip`**
  (`backend/app/features/ai_providers/validation.py`) — único ponto de
  produção da relaxação; helper novo `_is_rfc1918_ip_literal` e constante
  `_RFC1918_NETWORKS`.
- **`AIProviderService`** (`backend/app/features/ai_providers/service.py`) —
  consumidor da validação em create/update/test-connection; **inalterado**
  (incl. revalidação defensiva `:214-215`).
- **`OpenAICompatibleProvider`** (`backend/app/features/ai_gateway/providers/openai_compatible.py:56-60`)
  — merge `httpx` do path; **inalterado**; apenas novo teste de merge (A-6).
- **Runbook** (`docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`)
  — §6.3 novo + entrada §8.
- **Artefato de `traceability`** do run HN — criado na Etapa 6 (não nesta
  etapa nem na implementação), vinculando RN-HN-002 → AC-HN-006 → testes.
- **Inalterados e verificados:** `registry.py`, `workers/readiness_worker.py`,
  `common.py`, schemas, frontend, banco, compose, dependências, spec e
  traceability/security assessment de `cadastro-provedores-ia` (run terminal).

Sem novos endpoints, DTOs, entidades, serviços, repositórios, eventos ou
alterações de banco.

---

## 5. Arquivos e Classes Afetados

### 5.1 Novos

- `docs/domains/product-management/allow-http-private-network-openai-compatible/traceability.md`
  — artefato da Etapa 6 (matriz AC-HN → testes, registro RN-HN-002 como
  limite aceito com escopo de canal inteiro). **Não criado nesta etapa**;
  planejado aqui para a Etapa 6.
- Nenhuma classe nova de produção. O helper `_is_rfc1918_ip_literal` é
  função privada de módulo em `validation.py` (não arquivo novo).

### 5.2 Alterados

- `backend/app/features/ai_providers/validation.py` — constante
  `_RFC1918_NETWORKS`, helper `_is_rfc1918_ip_literal`, condição `:94-95`
  delegando ao helper, comentários SDD (`:1-3`, `:14-16`). Único arquivo de
  produção alterado.
- `backend/tests/unit/features/ai_providers/test_validation.py` — revisão
  da parametrização de `test_cloud_kinds_require_https` (manter asserção,
  novos casos) e novos testes da matriz §6 (aceitos RFC1918, limites,
  loopback, ULA, encodings, mapped IPv6, credenciais).
- `backend/tests/unit/features/ai_providers/test_service.py` — novos casos
  de criação/alteração com IP literal RFC1918 e de `anthropic` com IP
  privado; `test_create_cloud_provider_with_http_is_rejected` **preservado**
  (exercita `anthropic` com hostname + `ollama`).
- `backend/tests/unit/features/ai_gateway/test_openai_compatible.py` —
  novo teste de merge do `httpx` para o formato sem `/v1` (A-6), usando
  cliente real. Sem alteração no adapter.
- `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`
  — nova subseção §6.3 (conteúdo da security assessment §7: registro do
  risco, escopo de canal inteiro, o que não muda, orientação de chave de
  baixa sensibilidade, formato sem `/v1`, gatilhos de reavaliação, aviso
  de UI adiado, referências cruzadas) e entrada em §8 (Histórico)
  referenciando o run `allow-http-private-network-openai-compatible`.

**Não alterados:** `service.py`, `openai_compatible.py`, `registry.py`,
`readiness_worker.py`, `common.py`, `crypto.py`, schemas, frontend, compose,
dependências; spec/traceability/security assessment de `cadastro-provedores-ia`;
arquivo de run `cadastro-provedores-ia.json`.

---

## 6. Testes Previstos

> Todos unitários (pytest, conforme `sdd/standards/testing/python-pytest.md`).
> Cada teste novo traz marcadores `SDD: REQ-HN-###` e/ou `SDD: AC-HN-###` no
> cabeçalho do teste, como nos testes existentes. Preservação sem perda de
> cobertura: `test_cloud_kinds_require_https` e
> `test_create_cloud_provider_with_http_is_rejected` permanecem com as
> asserções vigentes (hostname público → rejeitado).

### 6.1 Matriz por critério de aceite

| Critério | Teste previsto (nome proposto) | Tipo | Caso |
|----------|---------|------|------|
| **AC-HN-001** | `test_openai_compatible_http_private_literal_is_accepted` (`test_validation.py`, parametrizado) | unitário | `http://10.0.0.5:8080`, `http://172.16.0.9:8080`, `http://172.31.255.255:8080`, `http://192.168.1.10:8080`, `http://192.168.0.238:8080/v1` (piloto, com `/v1`) → aceito; marcadores `REQ-HN-001`/`AC-HN-001` |
| **AC-HN-001** | `test_create_openai_compatible_http_private_literal` + `test_update_to_http_private_literal` (`test_service.py`) | unitário | Criação e alteração com IP literal RFC1918 (`openai_compatible`) → aceito, resposta com `api_key_masked` e auditoria `ai_provider.created`/`updated` |
| **AC-HN-001 (A-6)** | `test_openai_compatible_merge_without_v1_suffix` (`test_openai_compatible.py`, cliente real `httpx`) | unitário | `base_url=http://192.168.0.238:8080` → URL final `http://192.168.0.238:8080/v1/chat/completions` (sem duplicação) |
| **AC-HN-002** | `test_openai_compatible_http_outside_rfc1918_is_rejected` (`test_validation.py`, parametrizado) | unitário | `http://172.15.0.1`, `http://172.32.0.1`, `http://9.0.0.1`, `http://100.64.0.1`, `http://8.8.8.8`, `http://127.0.0.1`, `http://api.exemplo.com`, `http://host.docker.internal` → rejeitado (limites do /12, CGNAT, loopback fora das faixas, hostname público e hostname que resolveria para privado — sem DNS na validação, QO-HN-002) |
| **AC-HN-002** | `test_create_openai_compatible_http_hostname_is_rejected` (`test_service.py`) | unitário | Criação com hostname (`http://api.exemplo.com`) → rejeitado, mesmo que o hostname resolvesse para faixa privada |
| **AC-HN-003** | `test_anthropic_http_private_literal_is_rejected` (`test_validation.py`) | unitário | `http://10.0.0.5`, `http://192.168.0.238:8080` para `anthropic` → rejeitado; `https` para `anthropic` continua aceito (mantido por `test_https_is_accepted_for_every_kind`) |
| **AC-HN-003** | `test_create_anthropic_http_private_literal_is_rejected` (`test_service.py`) | unitário | Criação `anthropic` com `http` + IP privado → rejeitado (reforço do caso novo, hoje não coberto) |
| **AC-HN-004** | Preservados: `test_ollama_accepts_internal_http`, `test_https_is_accepted_for_every_kind` | unitário | `ollama` `http` aceito, `https` aceito para todos os kinds — inalterados |
| **AC-HN-005** | Preservados: `test_metadata_and_link_local_addresses_are_blocked`, `test_private_networks_remain_allowed`, `test_resolved_private_ip_is_allowed_at_connection_time`, `test_unresolvable_host_is_typed_error_at_connection_time` | unitário | Blocklist e verificação de IP resolvido sem regressão |
| **AC-HN-005** | `test_blocked_addresses_remain_blocked_over_http_for_openai_compatible` (`test_validation.py`) | unitário | `http://169.254.169.254`, `http://100.100.100.200`, `http://[fe80::1]`, `http://[fd00::1]` → rejeitado (blocklist vale para `http`) |
| **AC-HN-005** | `test_ipv4_mapped_blocked_address_is_blocked` (`test_validation.py`) | unitário | `http://[::ffff:169.254.169.254]` → rejeitado (via `ipv4_mapped` na blocklist), também com `https` e `ollama` |
| **AC-HN-006** | `test_create_openai_compatible_http_private_keeps_masking_and_encryption` (`test_service.py`) | unitário | Criação via `http` RFC1918: `api_key_masked` prefixo `***`, `api_key_ciphertext` presente, chave nunca em claro na resposta/auditoria |
| **AC-HN-006** | Preservados: testes existentes de masking/criptografia em `test_service.py` e `test_openai_compatible.py#test_openai_compatible_error_does_not_echo_credentials` | unitário | Não eco de credencial em erros/respostas — sem regressão |

### 6.2 Matriz de fail-closed e canonicalização (condição 5 da security assessment)

| Caso | Esperado | Teste |
|------|----------|-------|
| `http://[::ffff:10.0.0.5]` (`openai_compatible`) | **aceito** (decisão do plano §1.2: `ipv4_mapped` → RFC1918) | `test_ipv4_mapped_rfc1918_literal_is_accepted` |
| `http://[::ffff:127.0.0.1]` / `http://[::1]` (`openai_compatible`) | rejeitado (loopback não é RFC1918) | `test_ipv4_mapped_loopback_is_rejected` |
| `http://2852039166` (decimal de 169.254.169.254) | rejeitado (canonicalização → blocklist) | preservado de `test_alternative_ip_encodings_do_not_bypass_blocklist` + novo caso para `openai_compatible` |
| `http://2130706433` (decimal de 127.0.0.1) | rejeitado (loopback ∉ RFC1918 → regra de scheme, não blocklist) | `test_decimal_integer_loopback_is_rejected` |
| `http://0251.0376.0251.0376` (octal), `http://0xa9.0xfe.0xa9.0xfe` (hex), `http://010.0.0.5` (leading zeros) | rejeitado fail-closed (encoding não-canônico) | novo teste `test_non_canonical_encodings_fail_closed_for_openai_compatible` |
| `http://167772165` (decimal de 10.0.0.5) | aceito (canonicalização existente; decisão §3) | `test_decimal_integer_rfc1918_is_accepted` |
| `http://16753920` (decimal de 0.255.165.0) | rejeitado (fora de RFC1918) | `test_decimal_integer_outside_rfc1918_is_rejected` |
| `http://user:pass@10.0.0.5` (credenciais embutidas) | rejeitado | `test_embedded_credentials_still_rejected_for_http_private` |
| `https://api.exemplo.com` com qualquer kind | aceito (preservado) | `test_https_is_accepted_for_every_kind` |

### 6.3 Verificação

- `backend`: `pytest tests/unit/features/ai_providers/ tests/unit/features/ai_gateway/test_openai_compatible.py -q`
- `ruff check` e `mypy` sobre `backend/app/features/ai_providers/validation.py`
  (standards `sdd/standards/backend/python-coding-standards.md`).
- Diff de produção limitado a `validation.py` (verificação manual na Etapa 5/7).

---

## 7. Ordem de Implementação

> A ordem abaixo é a sequência de trabalho da Etapa 4 (após `implementationPlan`
> e `planValidation` `approved`). Cada passo tem critério de verificação.

1. **Constante + helper em `validation.py`** (`_RFC1918_NETWORKS`,
   `_is_rfc1918_ip_literal`, delegação na condição `:94-95`, comentários SDD).
   — verifica com `pytest test_validation.py` (novos casos AC-HN-001/002/003/005).
2. **Testes de `test_validation.py`** (matriz §6.1/§6.2) e de `test_service.py`
   (criação/alteração RFC1918, `anthropic` com IP privado, masking).
   — verifica com `pytest tests/unit/features/ai_providers/`.
3. **Teste de merge do adapter** (`test_openai_compatible.py`, cliente real,
   forma sem `/v1`) — sem alteração no adapter.
   — verifica com `pytest tests/unit/features/ai_gateway/test_openai_compatible.py`.
4. **Documentação RN-HN-002** — §6.3 do runbook (escopo de canal inteiro,
   chave de baixa sensibilidade, formato sem `/v1`, gatilhos) + entrada §8.
   — verifica com leitura contra security assessment §7 e diff do runbook.
5. **Verificação operacional do piloto** (Operação, não código): cadastrar
   `http://192.168.0.238:8080` (sem `/v1`) a partir do contêiner do backend
   deployado e executar o teste de conexão (R-HN-6) — evidência para a
   Etapa 5/6.
6. **Etapa 6 (traceability):** criar `traceability.md` do run HN vinculando
   AC-HN-001..006 → testes e RN-HN-002 → §6.3 do runbook.
   — verifica com a matriz §6 deste plano.

Não há passo que altere `service.py`, adapters, registry, worker ou frontend.

---

## 8. Decisões Pendentes

| Questão | Responsável | Status |
|---------|-------------|--------|
| **Q-2** — redação do registro RN-HN-002 | PO (gate `implementationPlan`) | **resolvida neste plano**: A-4(a) adotado (§6.3 + §8 + traceability do run HN, conteúdo da security assessment §7) |
| **Q-3** — revalidação defensiva do test-connection (`service.py:214-215`) | Plano / Code review | **restrição firme, sem ação**: não remover; QO-HN-003 não autoriza. Consistência automática via `validate_base_url` |
| **Q-4** — formato de `base_url` do Strata | PO + Plano | **resolvida neste plano**: A-6(a) — convenção sem `/v1` (§1.3, §6.3 runbook, teste de merge) |
| Verificação do alcance de rede a partir do contêiner do backend (R-HN-6) | Operação | **não bloqueante** para o plano; verificação operacional no passo 5 da ordem |
| Aviso visual de `http` na UI admin (QO-HN-005) | PO | **adiado** — backlog P2, fora do escopo; registro provisório no runbook §6.3 |
| Gatilhos de reavaliação (rede fora do piloto, mais tenants, serviços sensíveis) | PO / `sdd-security` | **não bloqueante** — registrado no runbook §6.3; reavaliar no gatilho |

**Nenhuma decisão bloqueante para `planValidation`**: todas as questões
técnicas da Analysis (A-1..A-6, Q-2..Q-4) estão decididas neste plano e
baseadas em decisões humanas já aprovadas (opção B, QO-HN-001..005, Q-1).

---

## 9. Critérios de Saída da Etapa 2 (Planejamento)

- Specification e Analysis confirmadas `approved` no run
  (`tiagoBarbano`, 2026-12-24), incluindo Q-1 (isolamento da rede do piloto).
- A-1..A-6 decididos com justificativa (§2); condições 1–8 da security
  assessment incorporadas como restrições firmes (§1.2, §3, §6).
- Arquivos afetados precisos com linhas (§5); ordem de implementação com
  verificação por passo (§7); matriz de testes cobrindo AC-HN-001..006,
  limites de faixa, loopback, ULA, encodings fail-closed e IPv4-mapped (§6).
- Nenhum código, teste ou run alterado nesta etapa; nenhuma aprovação
  registrada. O plano é submetido a aprovação humana do gate
  `implementationPlan` por quem controla o run; `planValidation` só inicia
  após `implementationPlan.approved`.

---

## 10. Validação Independente (planValidation, 2026-12-24)

> Seção acrescentada após a conclusão das seções 1–9 deste plano, sem alterar
> seu conteúdo. A numeração é §10 porque a §9 já é "Critérios de Saída da
> Etapa 2 (Planejamento)" neste documento — o equivalente ao precedente
> `cadastro-provedores-ia/implementation-plan.md` §9 (validação independente).
> Esta validação **não registra gate, não altera o run nem o código/testes**;
> é somente-leitura sobre specification/analysis/security assessment e código
> existente, com exceção desta seção e da entrada correspondente no Histórico.

### 10.1 Pré-condições e metodologia

| Item | Esperado | Evidência | Status |
|---|---|---|---|
| Gates `specification` e `analysis` aprovados | `approved` por `tiagoBarbano` | Run `allow-http-private-network-openai-compatible.json`: `specification` e `analysis` `approved` em 2026-12-24; Q-1 (rede do piloto `192.168.0.0/24` isolada/local) confirmada pelo PO | PASS |
| Gate `implementationPlan` aprovado | `approved` antes de `planValidation` | Run: `implementationPlan` `approved` em 2026-12-24; `planValidation` `in_progress` | PASS |
| Fontes validadas contra o código real | Âncoras verificadas diretamente | `validation.py`, `service.py`, `openai_compatible.py`, `readiness_worker.py`, `common.py`, `schemas/requests.py`, `provider-management.tsx`, `test_validation.py`, `test_service.py`, `test_openai_compatible.py` e runbook lidos na verificação | PASS |

### 10.2 Âncoras conferidas

**Total: 43 âncoras arquivo:linha distintas conferidas diretamente** (duplicidades
de citação contadas uma vez): `validation.py` 14 (`:16`, `:33-38`, `:70-73`,
`:92-93`, `:94-95`, `:96-97`, `:98-100`, `:101-102`, `:103-108`, `:112-129`,
`:120-124`, `:132-152`, `:1-3`, `:14-16`), `service.py` 6 (`:67`, `:124`,
`:214-215`, `:80-82`, `:247-279`, `:281-306`), `openai_compatible.py` 5
(`:31`, `:37-38`, `:50-55`, `:56-60`, `:68-75`), `readiness_worker.py` 1
(`:129-146`), `schemas/requests.py` 1 (`:12,24`), `provider-management.tsx` 1
(`:192`), runbook 3 (`:11-12`, §6 `:357/359/381`, §8 `:509`),
`test_validation.py` 7 (`:58-62`, `:65-67`, `:70`, `:87`, `:118`, `:148-152`,
`:155-162`), `test_service.py` 2 (`:145-154`, `:256-270`),
`test_openai_compatible.py` 2 (existência/estrutura e `:111-118`), `common.py` 1
(`:49-65`). Todas as âncoras arquivo:linha correspondem ao conteúdo descrito
no plano — regra de scheme, `_canonical_ip_or_none`, `_is_blocked_ip` com
`ipv4_mapped`, blocklist, caminhos create/update/test-connection e merge
`httpx`.

**Âncoras incorretas — numéricas, na matriz §6.2 (não arquivo:linha):**

1. `http://2130706433` anotado como "decimal de 169.254.169.254": **incorreto**.
   `2130706433` = `127.0.0.1` (loopback); o decimal de `169.254.169.254` é
   `2852039166` (existente em `test_validation.py:96`). Para
   `openai_compatible` + `http`, a rejeição esperada continua correta, mas o
   mecanismo é a regra de scheme (loopback ∉ RFC1918), não a blocklist; a
   afirmação de "preservado de `test_alternative_ip_encodings_do_not_bypass_blocklist`"
   também é incorreta para esse valor.
2. `http://16753920` anotado como "decimal de 10.0.0.5" e esperado **aceito**:
   **incorreto**. `16753920` = `0.255.165.0` (fora de RFC1918, deveria ser
   rejeitado); o decimal correto de `10.0.0.5` é `167772165`. O teste como
   escrito falharia.

### 10.3 Cobertura AC-HN-001..006 (matriz §6)

| Critério | Teste previsto | Status |
|---|---|---|
| AC-HN-001 (criação e alteração; três faixas + piloto) | `test_openai_compatible_http_private_literal_is_accepted` (parametrizado); `test_create_openai_compatible_http_private_literal` + `test_update_to_http_private_literal` | PASS no núcleo; PARTIAL pelo achado bloqueante §6.2 (decimal) |
| AC-HN-002 (limites/hostnames) | `test_openai_compatible_http_outside_rfc1918_is_rejected` (`172.15`, `172.32`, `9.x`, `100.64`, `8.8.8.8`, hostname público e `host.docker.internal`); `test_create_openai_compatible_http_hostname_is_rejected` | PASS no núcleo; PARTIAL pela anotação do decimal de loopback (§6.2) |
| AC-HN-003 (`anthropic` com IP privado) | `test_anthropic_http_private_literal_is_rejected`; `test_create_anthropic_http_private_literal_is_rejected`; `https` preservado por `test_https_is_accepted_for_every_kind` | PASS |
| AC-HN-004 (`ollama` preservado) | Preservados: `test_ollama_accepts_internal_http`, `test_https_is_accepted_for_every_kind` | PASS |
| AC-HN-005 (blocklist + IP resolvido) | Preservados: `test_metadata_and_link_local_addresses_are_blocked`, `test_private_networks_remain_allowed`, `test_resolved_private_ip_is_allowed_at_connection_time`, `test_unresolvable_host_is_typed_error_at_connection_time`; novos: `test_blocked_addresses_remain_blocked_over_http_for_openai_compatible`, `test_ipv4_mapped_blocked_address_is_blocked` | PASS |
| AC-HN-006 (masking/criptografia) | Novo: `test_create_openai_compatible_http_private_keeps_masking_and_encryption`; preservados de masking/criptografia e `test_openai_compatible_error_does_not_echo_credentials` | PASS |

### 10.4 Coerência com condições 1–8 da security assessment e QO-HN-001..005

| Condição | Status | Evidência |
|---|---|---|
| 1 — ponto único em `validation.py`, IP canônico, `ipv4_mapped` consistente, fail-closed | PASS | §1.2: helper `_is_rfc1918_ip_literal` sobre `_canonical_ip_or_none` (`:112-129`), normalização como `_is_blocked_ip` (`:70-73`), exceção de encoding não canônico propagada |
| 2 — ordem dos controles preservada | PASS | §1.2: allowlist → regra de kind → credenciais → host → porta → blocklist; micro-diferença (encoding antes de credenciais) explicitada |
| 3 — revalidação do test-connection não removida | PASS | §1.1/§4/§8 Q-3: `service.py:214-215` inalterado; consistência automática via `validate_base_url` |
| 4 — higiene de mensagens | PARTIAL | §1.2/§2 A-3: mensagem atual mantida, sem eco de `base_url`/`api_key`; sem teste explícito de não-eco para as novas rejeições (não bloqueante — nenhuma mensagem nova) |
| 5 — matriz de testes completa (fail-closed, mapped IPv6, limites) | PARTIAL | Matriz presente, mas com os dois erros numéricos da §6.2 (achado bloqueante B-1) |
| 6 — registro RN-HN-002 no runbook, escopo de canal inteiro | PASS | §2 A-4(a), §5.2 e §7 passo 4: §6.3 + §8 do runbook + traceability do run HN, com conteúdo da security assessment §7 |
| 7 — guards pós-piloto (backlog) | PARTIAL | §8 registra aviso de UI adiado e gatilhos; os guards (a) marcador de transporte na auditoria e (c) allowlist/TLS da condição 7 não são enumerados (não bloqueante: pós-piloto/backlog) |
| 8 — code review com evidências vinculadas | PARTIAL | §3 R-HN-2 menciona code review etapa 7; §7 não tem passo explícito de vinculação das evidências AC-HN ao run (não bloqueante: tratado na Etapa 7 do lifecycle) |

QO-HN-001..005 estão refletidas: IP literal apenas, hostnames não contam,
test-connection sem revalidação adicional, worker sem revalidação de
scheme/faixa, aviso de UI adiado — todas preservadas pelo plano.

### 10.5 Ordem de implementação (§7), decisões (§8) e riscos (§3)

- **Ordem §7: PASS** — passos 1–6 verificáveis com critério de verificação por
  passo; nenhum passo altera `service.py`, adapters, registry, worker ou
  frontend. Observação não bloqueante: a verificação do passo 1 depende dos
  testes criados no passo 2 (sequência de trabalho a alinhar na implementação).
- **Decisões §8: PASS** — Q-2 resolvida (A-4(a)), Q-3 firme (sem remoção),
  Q-4 resolvida (A-6(a)); nenhuma decisão bloqueante para a implementação.
- **Riscos: PASS** — R-HN-1..R-HN-8 com responsável em §3, além dos riscos
  novos de IPv4-mapped e inteiro decimal. O risco novo do inteiro decimal
  depende da correção do número da §6.2 (B-1).

### 10.6 Achados

| # | Severidade | Achado | Evidência | Recomendação |
|---|---|---|---|---|
| B-1 | **Bloqueante** | §6.2: `http://16753920` esperado aceito como decimal de `10.0.0.5` | `16753920` = `0.255.165.0` (fora de RFC1918); decimal correto de `10.0.0.5` é `167772165` | Corrigir o caso para `http://167772165` (aceito) e, se desejado, acrescentar `http://16753920` como rejeitado fora de RFC1918; revalidar a §6.2 antes de implementar |
| N-1 | Não bloqueante | §6.2: `http://2130706433` anotado como decimal de `169.254.169.254` e "preservado" | `2130706433` = `127.0.0.1`; decimal de `169.254.169.254` é `2852039166` (`test_validation.py:96`) | Corrigir a anotação/mecanismo (loopback ∉ RFC1918 → rejeição por scheme) ou usar `2852039166` para o caso de blocklist |
| N-2 | Não bloqueante | Teste de merge (A-6) com "cliente real `httpx`" não especifica o mecanismo | `test_openai_compatible.py` atual usa `FakeAsyncClient` (URL relativa); cliente sem injeção dispara verificação de IP resolvido e POST real | Especificar `httpx` via `build_request`/`MockTransport` (sem DNS/POST ao vivo) na implementação |
| N-3 | Não bloqueante | §6.1 AC-HN-002 menciona "loopback" no comentário sem caso de loopback na lista | Loopback é coberto separadamente na §6.2 | Cosmeticamente alinhar lista/comentário |
| N-4 | Não bloqueante | Condições 7–8 e marcadores `SDD:` de §6.2 não totalmente explicitadas | §8/§6 cabecalho vs. linhas da matriz | Registrar guards pós-piloto na §8 e aplicar marcadores `SDD: REQ-HN-###/AC-HN-###` a todos os testes novos |

### 10.7 Veredito e conclusão

**Veredito: NÃO APTO** — o desenho central (ponto único em `validation.py`,
helper sobre IP canônico, preservação dos controles e cobertura AC-HN-001..006)
está correto e as âncoras arquivo:linha conferidas são consistentes, mas a
matriz §6.2 contém um caso de teste com expectativa incorreta (B-1: decimal
`16753920` esperado aceito), que deve ser corrigido antes da implementação.
Sem essa correção, a implementação seguindo o plano literalmente produziria
um teste que falha. Não há achado bloqueante além de B-1.

- **Validação concluída:** sim — §10 acima.
- **Pendências:** correção de B-1 (e correção não bloqueante N-1) na §6.2.
- **Bloqueios:** B-1 bloqueia a implementação até a correção da §6.2.
- **Próximo passo:** corrigir a §6.2; nova validação da correção e, somente
  então, pedido de aprovação humana do gate `planValidation`. Nenhum gate foi
  registrado nesta validação.

### 10.8 Revalidação da correção (2026-12-24)

Revalidação apenas da matriz §6.2 e da lista §6.1 (AC-HN-002), após a
correção do orquestrador. Verificação aritmética por `ipaddress.ip_address`
contra `validation.py` atual (`_canonical_ip_or_none`: `:112-129`, inteiro
decimal `:120-124`; blocklist `:103-108`/`_is_blocked_ip` `:70-73`;
`_BLOCKED_NETWORKS` `:33-38`) e `test_validation.py:96`.

| Valor corrigido | IP correspondente | Mecanismo esperado | Conferência |
|---|---|---|---|
| `http://2852039166` | `169.254.169.254` (`int` = `2852039166`) | rejeitado — canonicalização do inteiro decimal para `169.254.0.0/16` (blocklist no caso preservado `ollama`, `test_validation.py:96`); para `openai_compatible`/`http`, a rejeição ocorre já na regra de scheme delegada (§1.2, `:94-95`), pois o IP canônico não é RFC1918 — a blocklist também o rejeitaria se alcançada | **CORRETO** (numérico; resultado rejeitado em ambos os caminhos; teste só exige `AIProviderValidationError`) |
| `http://2130706433` | `127.0.0.1` (`int` = `2130706433`) | rejeitado — loopback ∉ RFC1918 → regra de scheme, não blocklist | **CORRETO** (N-1 resolvido) |
| `http://167772165` | `10.0.0.5` (`int` = `167772165`) | aceito — canonicalização do inteiro decimal para `10.0.0.0/8` (RFC1918) | **CORRETO** (B-1 resolvido) |
| `http://16753920` | `0.255.165.0` (`int` = `16753920`) | rejeitado — fora de RFC1918 (`0.255.165.0` ∉ `10/8`, `172.16/12`, `192.168/16`) → regra de scheme | **CORRETO** (B-1 resolvido) |
| `http://127.0.0.1` (§6.1) | `127.0.0.1` | rejeitado — loopback ∉ RFC1918 → regra de scheme | **CORRETO** (N-3 resolvido) |

Demais linhas de §6.2 conferidas sem alteração: encodings octal/hex/leading
zeros propagam a exceção fail-closed de `_canonical_ip_or_none`
(`:127-128`) antes da regra de scheme; `::ffff:10.0.0.5` aceito via
`ipv4_mapped` → RFC1918; `::ffff:127.0.0.1`/`[::1]` rejeitados por scheme.
Nenhum erro numérico ou de mecanismo remanescente nos valores corrigidos.

**Veredito atualizado: APTO** — B-1, N-1 e N-3 corrigidos e confirmados.
Os achados N-2 e N-4 da §10.6 permanecem não bloqueantes (não
reabertos nesta revalidação). Nenhum gate, código, teste ou run alterado.

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-24 | Criação do plano a partir da Specification e da Analysis aprovadas (gates `specification`/`analysis` por `tiagoBarbano`, Q-1 confirmada), da security assessment ACEITÁVEL condicional (condições 1–8) e da leitura direta de `validation.py`, `service.py`, `openai_compatible.py`, `readiness_worker.py`, `test_validation.py`, `test_service.py`, `test_openai_compatible.py` e do runbook. Decisões: A-1(b) helper dedicado, A-2 constante `_RFC1918_NETWORKS`, A-3 mensagem atual mantida, A-4(a) runbook §6.3 + §8 + traceability do run HN, A-5 matriz preservando asserções vigentes, A-6(a) convenção sem `/v1`; IPv4-mapped RFC1918 aceito via `ipv4_mapped`, `::ffff:169.254.169.254` bloqueado. Nenhum código, teste ou run alterado | SDD Implementation Agent (Etapa 2) |
| 2026-12-24 | Validação independente (§10): 43 âncoras arquivo:linha conferidas diretamente no repositório (todas consistentes); cobertura AC-HN-001..006 conferida; veredito **NÃO APTO** por achado bloqueante B-1 na matriz §6.2 (`http://16753920` esperado aceito como decimal de `10.0.0.5` — correto é `167772165`; `16753920` = `0.255.165.0`), mais achados não bloqueantes N-1..N-4. Nenhum gate, código, teste ou run alterado | sdd-validation (agente) |
| 2026-12-24 | Revalidação da correção (§10.8): matriz §6.2 e lista §6.1 revalidadas com verificação aritmética (`2852039166` → `169.254.169.254` rejeitado; `2130706433` → `127.0.0.1` rejeitado por scheme; `167772165` → `10.0.0.5` aceito; `16753920` → `0.255.165.0` rejeitado fora de RFC1918; `http://127.0.0.1` acrescentado em §6.1); B-1, N-1 e N-3 resolvidos; veredito atualizado **APTO**. N-2/N-4 permanecem não bloqueantes. Nenhum gate, código, teste ou run alterado | sdd-validation (agente) |
