# Security assessment — Permitir `http` para `openai_compatible` em rede privada (RFC1918)

> **Domínio:** `product-management` • **Feature:** `allow-http-private-network-openai-compatible`
>
> **Natureza:** avaliação de segurança **independente** (somente-leitura) da
> relaxação do controle **SEC-002** (spec de `cadastro-provedores-ia`) pela
> decisão do PO (opção B, 2026-12-24). Produzida pelo agente standalone
> `sdd-security`; relatório **materializado pelo orquestrador** a partir da
> resposta do agente (envelope + anexo de detalhamento), sem reavaliação.
>
> **Run SDD:** `docs/plan/sdd-runs/allow-http-private-network-openai-compatible.json`
> (este documento não registra gate nem altera o run)
>
> **Specification:** `specification.md` (aprovada em 2026-12-24 por
> `tiagoBarbano`; REQ-HN-001..004, RN-HN-001..003, AC-HN-001..006;
> QO-HN-001..005 resolvidas)
>
> **Relacionamento:** complementa
> `docs/domains/product-management/cadastro-provedores-ia/security-assessment.md`
> (SEC-001..SEC-010; calibração SSRF §7.1 / risco R-17). **Não reabre** o run
> `cadastro-provedores-ia` (terminal). IDs `SEC-HN-*` não colidem com
> `SEC-001..SEC-010` (verificado por varredura pelo agente).
>
> **Status do envelope:** `WARNING` — veredito **ACEITÁVEL para o piloto
> interno**, condicional às condições do §5; 5 achados (`SEC-HN-001..005`:
> 1 MEDIUM, 2 LOW, 2 INFO; **0 `blocking`**); `human_review_required: true`.

---

## 1. Veredito

**ACEITÁVEL para o piloto interno**, sob condições de implementação (§5):
canonicalização de IP no ponto único de validação, controles intactos,
testes de guarda, runbook (RN-HN-002) com escopo do risco de **canal
inteiro** e gatilhos de reavaliação (§6). A regra "IP literal apenas"
elimina o vetor DNS/rebinding na nova superfície `http`; SSRF ampliado é
marginal (ator `ADMIN` já tinha caminho equivalente via `ollama`).

Sem testes dinâmicos (nenhum alvo autorizado). O isolamento real da rede do
piloto e a premissa atribuída à Analysis são condições externas (§8).

## 2. Escopo

- **Alvo:** relaxação de scheme `http` para kind `openai_compatible` em IP
  literal RFC1918 (spec aprovada) + código baseline atual.
- **Incluído:** regra de scheme por kind e ponto de alteração em
  `validation.py`; blocklist SSRF, canonicalização e verificação de IP
  resolvido na conexão; criptografia em repouso, masking/não-eco, auditoria,
  ADMIN-only/tenant-scoped; caminhos de uso (test-connection, worker
  readiness, adapters); superfície frontend (`base_url`/`api_key_masked`);
  runbook e processo de segurança SDD.
- **Excluído:** testes dinâmicos; isolamento real da rede do piloto
  (premissa); segurança do servidor Strata local (fora do repo); cadeia de
  suprimentos (`sdd-vulnerability`); LGPD formal (`sdd-lgpd`); reabertura da
  assessment/traceability de `cadastro-provedores-ia`; TLS browser-backend no
  piloto (pré-existente).
- **Cobertura:** 13/13 requisitos analisados; áreas: exposição de
  credenciais/dados em trânsito, SSRF/exposição de saída, criptografia em
  repouso e masking, autorização ADMIN/tenant-scoped (não-regressão),
  auditoria/repúdio, validação de entrada e fronteiras de faixa, caminhos de
  uso (test-connection, worker), logs/erros e higiene de mensagens.

## 3. Achados (resumo)

| ID | Título | Severidade | Confidence | Blocking |
|----|--------|-----------|------------|----------|
| SEC-HN-001 | Trânsito em texto plano na LAN do piloto: `api_key` **e payload completo** (prompts/assessments) expostos a sniffer/MITM — risco aceito RN-HN-002; registrar escopo do canal inteiro no runbook | MEDIUM | HIGH | não |
| SEC-HN-002 | Ampliação marginal de SSRF: POST a qualquer host RFC1918:porta via `openai_compatible` http — contido (ADMIN, blocklist intacta, path fixo, sem follow_redirects); consistente com calibração §7.1/R-17 | LOW | HIGH | não |
| SEC-HN-003 | DNS rebinding/TOCTOU: regra IP-literal-apenas elimina o vetor na nova superfície http; rebinding residual é pré-existente (hostname https) e aceito (QO-HN-001); exigir normalização ipv4_mapped consistente e testes | INFO | HIGH | não |
| SEC-HN-004 | Scope creep da implementação: kinds/faixas/superfícies além do decidido (limites 172.15/172.32, 100.64/10, loopback, ULA, mapped IPv6); preservar revalidação defensiva do test-connection; worker sem revalidação é consequência aceita (QO-HN-004) | LOW | HIGH | não |
| SEC-HN-005 | Logs/erros/auditoria: nenhum vetor novo de eco da chave identificado (controles SEC-004 verificados); novas mensagens devem seguir a higiene atual (sem valor de base_url/api_key) e a varredura AC-AI-009 deve cobrir o fluxo http | INFO | HIGH | não |

## 4. Achados em detalhe (evidência e mitigação)

### SEC-HN-001 — MEDIUM — exposure — não blocking

**Título:** Trânsito em texto plano na LAN do piloto: `api_key` e payload
completo (prompts/assessments) expostos a sniffer/MITM — risco aceito
(RN-HN-002), exige registro de escopo correto no runbook.

| Fato | Evidência (arquivo:linha) |
|---|---|
| `api_key` viaja em header `Authorization: Bearer` | `backend/app/features/ai_gateway/providers/openai_compatible.py:37-38` |
| Payload completo (prompt estruturado com `context`, `manual_content`, output schema) viaja no corpo | `backend/app/features/ai_gateway/providers/common.py:12-31`; `openai_compatible.py:41-45,58-60` |
| Risco aceito registrado, com foco só na `api_key` | spec RN-HN-002 e §17 |
| Criptografia em repouso intacta (não protege o trânsito) | `backend/app/features/ai_providers/crypto.py:35-51`; `service.py:80-82` |
| Masking/não-eco intactos | `service.py:247-279`; `crypto.py:25-32` |
| Precedente: SEC-002 já previa "decisão explícita, não default" para gateway interno | `cadastro-provedores-ia/security-assessment.md:270-275` |

- **Mitigação existente:** escopo restrito a IP literal RFC1918 + kind
  `openai_compatible` (RN-HN-001); ator ADMIN-only (`router.py:26-28`);
  criptografia em repouso e masking intactos; piloto de equipe pequena/rede
  isolada (**premissa não verificada** neste relatório); risco documentado
  como RN-HN-002 + gatilho de reavaliação (spec §17).
- **Mitigação recomendada:** (a) runbook registra que o risco aceito cobre
  **o canal inteiro** — chave, prompts/dados de assessment, respostas;
  confidencialidade **e** integridade (MITM pode forjar a resposta do modelo
  e corromper scores de readiness; `http` não autentica o servidor Strata);
  (b) orientação operacional: provedores via `http` usam chave de **baixa
  sensibilidade** (chave local do Strata); chave real de nuvem em endpoint
  `http` só com ciência explícita; (c) manter gatilhos (§6). Sem mitigação
  de transporte nesta entrega (opção A descartada pelo PO — não reabrir).
- **Verificação:** seção RN-HN-002 no runbook/entrega; walkthrough do
  cadastro do piloto com chave de baixa sensibilidade.

### SEC-HN-002 — LOW — injection/exposure (SSRF) — não blocking

**Título:** Ampliação marginal de SSRF: POST em texto plano a qualquer host
RFC1918:porta arbitrária via kind `openai_compatible`.

| Fato | Evidência |
|---|---|
| Antes: `openai_compatible` exigia `https` | `validation.py:16,94-95` |
| Depois: ADMIN pode dirigir o backend a `POST /v1/chat/completions` (path fixo) a qualquer host:porta RFC1918 | ponto de alteração `validation.py:94-95`; adapter `openai_compatible.py:56-60` |
| Ator já tinha SSRF equivalente via kind `ollama` (`http` a qualquer host privado) — calibração aceita | assessment §7.1; `validation.py:23-26` |
| Blocklist metadata/link-local/ULA/`0.0.0.0` intacta | `validation.py:27-39,103-108` |
| Canonicalização fail-closed de encodings | `validation.py:43-44,112-129` |
| Sem `follow_redirects` (nenhuma ocorrência no backend) | varredura `backend/` |
| Loopback não é RFC1918 → `http://127.0.0.1` continua rejeitado para este kind | RN-HN-001 |
| Timeouts 10 s (teste) / 120 s (produção) < lease 300 s | `service.py:23-24`; `registry.py:15-17`; `openai_compatible.py:28,106` |

- **Mitigação existente:** ator ADMIN já privilegiado (não é escalada);
  blocklist intacta; path fixo; sem redirecionamento; timeouts; calibração
  §7.1/R-17 já aceita redes privadas alcançáveis por ADMIN.
- **Mitigação recomendada:** nenhum controle novo no piloto; manter o
  gatilho "serviços sensíveis na mesma rede" (mongo/redis já registrados como
  amplificadores — assessment §6). Testes de guarda: `openai_compatible` +
  `http://169.254.169.254` e `http://100.100.100.200` → rejeitado.
- **Verificação:** suíte de blocklist/encoding preservada + casos novos (§5,
  item 5).

### SEC-HN-003 — INFO — architecture/exposure — não blocking

**Título:** DNS rebinding/TOCTOU — a regra "IP literal apenas" **elimina** o
vetor na nova superfície `http`; rebinding residual é pré-existente
(hostname+`https`) e aceito (QO-HN-001).

| Fato | Evidência |
|---|---|
| Relaxação vale só para IP literal; hostname exige `https` | spec RN-HN-001; QO-HN-001/002 |
| Com IP literal não há resolução DNS na nova superfície | `validation.py:103-106`; `openai_compatible.py:50-55` |
| Verificação do IP resolvido na conexão permanece (blocklist) | `validation.py:132-152`; `common.py:49-78`; `openai_compatible.py:50-55,104-105` |
| Normalização `ipv4_mapped` existe na blocklist — deve ser consistente na nova checagem | `validation.py:70-73` |
| Rebinding residual (hostname `https`) é pré-existente | assessment SEC-001(b) |

- **Mitigação existente:** regra IP-literal-apenas (por construção, sem
  caminho DNS para `http`); verificação de IP resolvido na conexão; aceite
  humano do rebinding residual (QO-HN-001).
- **Mitigação recomendada:** nenhuma além dos testes de guarda — escolher e
  **testar** o comportamento de IPv4-mapped (`http://[::ffff:10.0.0.5]`
  aceito ou rejeitado fail-closed; ambos seguros) e garantir que
  `http://[::ffff:169.254.169.254]` permaneça bloqueado pela blocklist
  independentemente da regra de scheme.
- **Verificação:** testes na matriz (§5, item 5c).

### SEC-HN-004 — LOW — architecture — não blocking

**Título:** Scope creep da implementação — kinds/faixas/superfícies além do
decidido; worker sem revalidação (QO-HN-004) é consequência aceita, não
brecha.

| Fato | Evidência |
|---|---|
| Create e update validam via `validate_base_url`; update revalida com o kind persistido (sem kind-swap) | `service.py:67,124` |
| test-connection já revalida defensivamente (mesma regra) | `service.py:214-215` |
| Worker usa configuração persistida sem revalidar scheme/faixa (aceito) | `backend/app/workers/readiness_worker.py:129-146`; QO-HN-004 |
| Mitigante do worker: blocklist de IP resolvido permanece na conexão | `openai_compatible.py:50-55`; `common.py:64-78` |
| Fronteiras de faixa a guardar: `172.15`/`172.32` (limites do /12), `100.64.0.0/10`, loopback, ULA | RN-HN-001; `validation.py:33-38` |
| `anthropic`/`ollama` não podem mudar | REQ-HN-002/003; `validation.py:16`; `anthropic.py:39-43`; `ollama.py:66-75` |

- **Mitigação existente:** decisão fechada na spec (faixas/kinds/superfícies);
  ADMIN-only; controles de conexão intactos.
- **Mitigação recomendada:** implementação concentrada em `validation.py`
  (item 1); matriz de testes com limites de faixa (item 5); code review
  confirmando que nenhum outro arquivo de regra mudou (item 8). **Não
  remover** a revalidação do test-connection (item 3).
- **Verificação:** suíte do §5, item 5 + revisão etapa 7.

### SEC-HN-005 — INFO — logging/exposure — não blocking

**Título:** Logs/erros/auditoria — nenhum vetor novo de eco da chave
identificado; preservar SEC-004 e manter higiene nas novas mensagens.

| Fato | Evidência |
|---|---|
| Erros httpx mapeados para mensagem genérica sem headers/payload | `openai_compatible.py:62-75`; `anthropic.py:71-78`; `ollama.py:83-90` |
| `test_connection` retorna só `reason` e engloba qualquer exceção como `unavailable` | `service.py:213-221` |
| Auditoria sem material de credencial (`created/updated/tested`) | `service.py:281-306` |
| Masking `prefixo***` com fallback seguro (`unavailable`) | `service.py:247-279`; `crypto.py:25-32` |
| Decrypt não ecoa ciphertext/chave | `crypto.py:46-51` |
| Log de falha de resolved-IP só com nome do provider | `common.py:69-73` |
| Log de falha de uso best-effort sem segredo | `ai_gateway/service.py:139-145` |
| `base_url` nunca contém credencial (rejeição) e é exibido na UI por design | `validation.py:96-97`; `frontend/src/features/admin/components/provider-management.tsx:231,244` |
| Mensagens atuais de validação não incluem o valor de `base_url`; `detail=str(exc)` vai ao cliente | `router.py:75-76,95-96` |

- **Mitigação existente:** controles SEC-004 verificados no código cobrem o
  novo fluxo (nenhum caminho novo ecoa a chave).
- **Mitigação recomendada:** (a) novas mensagens tipadas sem eco da `api_key`
  nem do valor de `base_url`; (b) estender a varredura por substring
  AC-AI-009 às novas mensagens de validação e ao fluxo de cadastro `http`
  RFC1918; (c) não logar payload/requisição.
- **Verificação:** testes de varredura existentes + novos casos; revisão
  etapa 7.

## 5. Condições/recomendações para o Implementation Plan (itens 1–8)

Itens 1–6 são **condições** para o veredito valer na implementação; 7–8 são
verificação/evolução.

| # | Condição/recomendação | Ação concreta | Achados |
|---|---|---|---|
| 1 | **Ponto de alteração único, sobre IP canônico** | Implementar a relaxação exclusivamente em `validation.py::validate_base_url` (linhas 94-95), aplicando a checagem RFC1918 sobre o IP **canônico** — reusar `_canonical_ip_or_none` (linhas 112-129) com normalização `ipv4_mapped` consistente com `_is_blocked_ip` (linhas 70-76). **Proibido** comparação textual de prefixo de host (falha em formas canônicas alternativas). Manter fail-closed para encodings não canônicos (octal/hex/leading zeros). | SEC-HN-003, SEC-HN-004 |
| 2 | **Preservar a ordem dos controles** | Relaxação não pode pular blocklist nem canonicalização. Ordem: scheme allowlist → regra de kind (com relaxação) → credenciais embutidas (`validation.py:96-97`) → host obrigatório → blocklist (`validation.py:103-108`). Blocklist continua valendo para URL `http` (`http://169.254.169.254`, `http://100.100.100.200` rejeitados). | SEC-HN-002, SEC-HN-003 |
| 3 | **Não remover a revalidação defensiva do test-connection** | Manter `service.py:214-215` (`validate_base_url(config.kind, config.base_url)` antes da chamada). QO-HN-003 **não** autoriza removê-la; como usa a mesma função, a consistência com a nova regra é automática. | SEC-HN-004 |
| 4 | **Higiene de mensagens de erro** | Novas mensagens tipadas (`AIProviderValidationError` → 422 via `router.py:75-76,95-96`), **nunca** ecoar a `api_key`; manter a higiene atual de **não incluir o valor de `base_url`** no `detail`. | SEC-HN-005 |
| 5 | **Matriz de testes completa** | Novos testes + revisão dos dois existentes **sem perda de cobertura** (NFR-MVP-010): `test_validation.py#test_cloud_kinds_require_https` (58-62) e `test_service.py#test_create_cloud_provider_with_http_is_rejected` (256-270). Matriz mínima: (a) aceitos — `http` nas três faixas, incluindo `http://192.168.0.238:8080/v1`, em criação **e** alteração; (b) rejeitados — limites de faixa (`172.15.x`, `172.32.x`, `9.x`, `100.64.x`), loopback (`127.0.0.1`, `[::1]`), ULA (`fd00::/8`), hostname público, hostname que resolva para privado (sem DNS na validação — QO-HN-002); (c) fail-closed — `http://2130706433`, `http://0251.0376.0251.0376`, `http://0xa9.0xfe.0xa9.0xfe`, `http://[::ffff:10.0.0.5]` (decidir e testar mapped IPv6), `http://[::ffff:169.254.169.254]` (bloqueado); (d) credenciais embutidas rejeitadas. Marcadores `SDD: REQ-HN-###`/`AC-HN-###`. | SEC-HN-004; AC-HN-001..006 |
| 6 | **Registro RN-HN-002 no runbook** | Nova seção no runbook de provedores de IA registrando o risco aceito com **escopo de canal inteiro** (não só a `api_key`), orientação de sensibilidade da chave e gatilhos de reavaliação (§7 deste documento). A avaliação de **onde** materializar (runbook existente do run terminal vs. artefato deste run) pertence à Analysis (spec §15). | SEC-HN-001 |
| 7 | **Guards opcionais pós-piloto (backlog, fora do escopo atual)** | (a) marcador de transporte (`http`) nos metadados de auditoria `ai_provider.created/updated` (sem segredo); (b) aviso visual na UI admin (QO-HN-005, backlog P2); (c) evolução futura: allowlist de hosts de saída e TLS no Strata (opção A) — fora do escopo da spec (§3.2). | SEC-HN-001 (evolução) |
| 8 | **Code review (etapa 7) com evidências vinculadas** | Conferir: `anthropic` e `ollama` inalterados; blocklist/canonicalização inalteradas; nenhum outro ponto de chamada de `validate_base_url` tocado; nenhum segredo em logs/erros/auditoria; vincular evidências dos AC-HN-001..006 ao run. | SEC-HN-004, SEC-HN-005 |

**Nota complementar (não-segurança):** o caso do piloto usa `base_url`
terminando em `/v1`, e o adapter monta a requisição como `base_url` +
`/v1/chat/completions` (`openai_compatible.py:56-60`) — o merge do `httpx`
duplica o path (`http://192.168.0.238:8080/v1` →
`http://192.168.0.238:8080/v1/v1/chat/completions`; verificado empiricamente
em 2026-12-24 com `httpx.build_request`). É concern **funcional
pré-existente** (não introduzido pela relaxação); o Implementation Plan deve
decidir o formato de `base_url` a cadastrar (o formato correto para o Strata
é `http://192.168.0.238:8080`, sem `/v1`) e cobri-lo com teste.

**Condição externa ao Implementation Plan (gate `analysis`):** confirmar o
**isolamento real da rede do piloto** (`192.168.0.0/24`) — fato não
verificável no repositório; a spec (§5) já atribui essa confirmação à
Analysis. A aceitação do SEC-HN-001 depende dessa premissa.

## 6. Gatilhos de reavaliação

A relaxação deve ser **reavaliada** (decisão futura/PO, com `sdd-security`)
quando ocorrer qualquer um:

1. **O piloto sair de rede isolada** — passagem para rede
   corporativa/compartilhada, ou aumento do número de hosts com acesso à
   mesma LAN (`192.168.0.0/24`). Precedente: assessment §7.1 item 5;
   spec §17.
2. **Mais tenants reais** — gatilho **duplo**: (a) reavaliar a relaxação;
   (b) acionar o gatilho HKDF do SEC-003 (runbook §4.5; assessment §7.2).
3. **Serviços sensíveis na mesma rede** — exposição de serviços internos
   sensíveis na LAN do piloto (mongo sem auth/redis com senha fraca já
   registrados como amplificadores na assessment §6).
4. **Cadastro de chave real de nuvem em endpoint `http`** — impacto
   financeiro direto; acionar a orientação de sensibilidade do SEC-HN-001 e
   reavaliar.
5. **Uso fora do piloto / produção** — reabrir a decisão com `sdd-security`
   antes de qualquer uso além do piloto interno.

## 7. Conteúdo do runbook para RN-HN-002 (registro do risco aceito)

Seção a incluir no runbook de provedores de IA (materialização exata —
runbook do run terminal vs. artefato deste run — é decisão da Analysis,
spec §15):

1. **Registro do risco aceito:** para provedores `openai_compatible` com
   `base_url` `http` em IP literal RFC1918, a `api_key` (header
   `Authorization: Bearer`) trafega em **texto plano** dentro da rede privada
   do piloto. Aceitação é decisão humana do PO (opção B, 2026-12-24;
   `sources/decisao-po-allow-http-rede-privada.md`).
2. **Escopo correto do risco (correção ao foco só na chave):** o risco
   aceito cobre **o canal inteiro** — a `api_key`, o payload de generation
   (prompts, `context`, `manual_content`, output schema — `common.py:12-31`)
   e a resposta do modelo; abrange **confidencialidade e integridade** (um
   ator na LAN pode interceptar, forjar a resposta e corromper resultados de
   readiness; `http` não autentica o servidor Strata).
3. **O que NÃO muda:** criptografia em repouso da `api_key` (REQ-AI-007/
   NFR-AI-001), masking/não-eco (REQ-AI-008/NFR-AI-002), blocklist SSRF e
   verificação de IP resolvido na conexão (REQ-HN-004), auditoria
   (REQ-AI-013).
4. **Orientação operacional:** provedores cadastrados via `http` devem usar
   chave de **baixa sensibilidade** (chave local do Strata); cadastrar chave
   real de nuvem em endpoint `http` somente com ciência explícita do
   operador (gatilho 4). Em suspeita de exposição da chave, tratar como
   vencida e rotacionar a chave do provedor de origem (decisão de incidente;
   padrão do runbook §4.4 para a chave-mestra).
5. **Gatilhos de reavaliação:** lista do §6.
6. **Aviso visual na UI:** adiado por decisão do PO (QO-HN-005; backlog P2)
   — este registro no runbook é o registro provisório até a UI.
7. **Referências cruzadas:** spec `allow-http-private-network-openai-compatible`
   (RN-HN-002, §17); security assessment de `cadastro-provedores-ia`
   (SEC-002; calibração §7.1); este relatório (SEC-HN-001).

## 8. Limitações

- Isolamento da rede do piloto não verificável no repositório — premissa que
  sustenta a aceitação; confirmar na Analysis (condição de gate).
- Relaxação ainda não implementada — verificação final caberá à code review
  (etapa 7) e testes (etapa 5).
- Sem testes dinâmicos (nenhum alvo autorizado); nenhum segredo real lido ou
  exposto.
- Postura de segurança do servidor Strata local não verificada (fora do
  repositório).

## 9. Envelope (resposta do agente)

```json
{
  "agent_id": "sdd-security",
  "agent_name": "Security Assessment",
  "status": "WARNING",
  "summary": "Avaliacao independente da relaxacao de SEC-002 (http permitido para openai_compatible com IP literal RFC1918, spec aprovada, decisao do PO opcao B). Veredito: ACEITAVEL para o piloto interno sob condicoes de implementacao (canonicalizacao de IP no ponto unico de validacao, controles intactos, testes de guarda, runbook RN-HN-002 com escopo do risco de canal inteiro, gatilhos de reavaliacao). 5 achados SEC-HN-001..005 (1 MEDIUM, 2 LOW, 2 INFO; 0 blocking). A regra IP-literal-apenas elimina o vetor DNS/rebinding na nova superficie http; SSRF ampliado e marginal (ator ADMIN ja tinha caminho equivalente via ollama). Sem teste dinamico; isolamento real da rede do piloto e premissa atribuida a Analysis.",
  "findings": [
    {"id": "SEC-HN-001", "title": "Transito em texto plano na LAN do piloto: api_key e payload completo (prompts/assessments) expostos a sniffer/MITM — risco aceito RN-HN-002; registrar escopo do canal inteiro no runbook", "category": "exposure", "severity": "MEDIUM", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-HN-002", "title": "Ampliacao marginal de SSRF: POST a qualquer host RFC1918:porta via openai_compatible http — contido (ADMIN, blocklist intacta, path fixo, sem follow_redirects); consistente com calibracao 7.1/R-17", "category": "injection", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-HN-003", "title": "DNS rebinding/TOCTOU: regra IP-literal-apenas elimina o vetor na nova superficie http; rebinding residual e pre-existente (hostname https) e aceito (QO-HN-001); exigir normalizacao ipv4_mapped consistente e testes", "category": "architecture", "severity": "INFO", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-HN-004", "title": "Scope creep da implementacao: kinds/faixas/superfícies alem do decidido (limites 172.15/172.32, 100.64/10, loopback, ULA, mapped IPv6); preservar revalidacao defensiva do test-connection; worker sem revalidacao e consequencia aceita (QO-HN-004)", "category": "architecture", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-HN-005", "title": "Logs/erros/auditoria: nenhum vetor novo de eco da chave identificado (controles SEC-004 verificados); novas mensagens devem seguir a higiene atual (sem valor de base_url/api_key) e a varredura AC-AI-009 deve cobrir o fluxo http", "category": "logging", "severity": "INFO", "confidence": "HIGH", "blocking": false}
  ],
  "coverage": {
    "requirements_analyzed": 13,
    "requirements_total": 13
  },
  "limitations": [
    "isolamento da rede do piloto nao verificavel no repositorio — premissa que sustenta a aceitacao; confirmar na Analysis (condicao de gate)",
    "relaxacao ainda nao implementada — verificacao final cab a code review (etapa 7) e testes (etapa 5)",
    "sem testes dinamicos (nenhum alvo autorizado); nenhum segredo real lido ou exposto",
    "postura de seguranca do servidor Strata local nao verificada (fora do repositorio)"
  ],
  "human_review_required": true
}
```

## 10. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-24 | Avaliação independente produzida pelo agente `sdd-security` (envelope `WARNING`, veredito ACEITÁVEL condicional); anexo de detalhamento solicitado pelo orquestrador; documento materializado pelo orquestrador a partir das respostas do agente, sem reavaliação; nota funcional do merge `httpx`/`base_url` com `/v1` verificada empiricamente em 2026-12-24 | sdd-security (agente) + orquestrador |