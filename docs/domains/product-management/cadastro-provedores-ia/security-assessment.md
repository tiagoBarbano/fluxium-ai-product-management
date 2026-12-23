# Security Assessment — `cadastro-provedores-ia` (passo 1 da ordem de implementação)

> **Domínio:** `product-management` • **Feature:** `cadastro-provedores-ia`
>
> **Run SDD:** `docs/plan/sdd-runs/cadastro-provedores-ia.json` (etapa
> `implementation` em `in_progress`; este relatório **não** registra gate nem
> altera o run)
>
> **Avaliador:** agente standalone `sdd-security` (independente, somente-leitura)
>
> **Data:** 2026-12-23 • **Baseline do código:** commit `258d9a1`
>
> **Entradas:** specification aprovada (`specification.md`, gate aprovado
> 2026-12-23 por `tiagoBarbano`; REQ-AI-001..014, RN-AI-001..007,
> NFR-AI-001/002, D1–D15), implementation plan aprovado (§1.1–§1.11,
> alternativas A-1..A-10, riscos R-1..R-18, §7 passo 1 bloqueante), analysis
> aprovada, discovery brief v0.3 (`APPROVED_FOR_DELIVERY`), standards
> (`sdd/docs/security-process.md`, `sdd/agents/sdd-security.agent.md`),
> código real em `backend/app/features/ai_gateway/`,
> `backend/app/config/settings.py`, `backend/app/shared/auth/`,
> `backend/app/shared/audit/`, `backend/app/workers/readiness_worker.py`,
> `backend/app/features/readiness/router.py`, `docker/docker-compose.infra.yml`.
>
> **Natureza:** avaliação de **desenho** (pré-implementação — nada de
> `cadastro-provedores-ia` está codificado; passos 2–10 ainda não iniciados)
> complementada por verificação direta dos âncoras de código baseline citados
> no plano. Nenhum código de produção, registro de run ou histórico do git foi
> alterado. Nenhum teste dinâmico foi executado (não há alvo em execução
> autorizado — ver §8).

---

## 1. Resumo executivo e veredito

O desenho proposto — cadastro tenant-scoped de provedores de IA
(`/api/v1/ai-providers`, ADMIN-only), criptografia Fernet da `api_key` com
chave-mestra via env `FLUXIUM_AI_KEYS_SECRET` (D12/A-3), masking
não-eco (REQ-AI-008/NFR-AI-002), adapters por `kind` sobre `httpx` puro
(A-2), migração total do worker/router por resolução dinâmica (D10/A-9),
observabilidade de uso best-effort (D9/A-7) e auditoria via `AuditService`
existente — foi avaliado contra ameaças de SSRF, vazamento de credencial,
isolamento cross-tenant, escalação de privilégio, repúdio e disponibilidade.

**Não foi identificado nenhum achado `blocking`.** Os controles estruturais
centrais do desenho estão corretos e ancorados em padrões já verificados no
baseline: `require_roles(UserRole.ADMIN)` (`shared/auth/authorization.py:10-18`),
tenant sempre extraído dos claims e nunca de parâmetro de cliente (plano §1.1,
linhas 106-108), repositórios tenant-scoped, fail-closed sem chave-mestra
(plano §1.4, linhas 196-198), masking com varredura por substring já
planejada (AC-AI-009), mapeamento de exceções httpx para mensagens genéricas
(já implementado no baseline — `providers/ollama.py:37-48`), seleção atômica
por tenant (A-4, R-16) e corte de migração sem janela de falha (A-9).

A qualificação solicitada explicitamente pelo plano (R-10/R-17 — SSRF via
`base_url` editável por ADMIN × Ollama em rede interna) está na §7.1: a
calibração proposta (**bloquear somente metadata/link-local; manter redes
privadas permitidas**) é **aceita para o piloto**, condicionada a quatro
restrições de design incorporadas a `validation.py` **antes do código**
(canonicalização de IPs, verificação do IP resolvido na conexão, expansão da
blocklist e regra de scheme por kind — SEC-001/SEC-002).

**Veredito: APTO para prosseguir com os passos 2–10**, com a condição de que
as restrições marcadas "tratar antes do código" (SEC-001, SEC-002) sejam
incorporadas ao desenho de `validation.py`/schemas antes do passo 4, e as
restrições "durante" (SEC-004..SEC-010) sejam implementadas e verificadas na
revisão de código (etapa 7). A condição do gate do passo 1 ("relatório sem
achado blocking não tratado") está atendida: **zero achados com
`blocking: true`**. Conforme `sdd/docs/security-process.md` §4, a decisão
formal de aprovação do gate é humana — este relatório é recomendação baseada
em evidência.

**Status geral (envelope comum): `WARNING`** — achados existem, mas nenhum
problema confirmado que bloquee a entrega foi estabelecido.

## 2. Escopo e metodologia

### 2.1 Escopo incluído

- Criptografia da credencial: Fernet + chave-mestra única via env
  `FLUXIUM_AI_KEYS_SECRET` (plano §1.4, A-3, D12; spec REQ-AI-007,
  NFR-AI-001) — fail-closed, rotação, blast radius.
- Masking e não-eco da chave: `api_key_masked`, superfícies de API/UI/logs/
  erros/auditoria (REQ-AI-008, NFR-AI-002; plano §1.4/§1.9; R-18).
- SSRF via `base_url` administrável: `validation.py` (plano §1.1, linhas
  112-119; R-10/R-17), incluindo teste de conexão (REQ-AI-009, §1.5).
- Superfície administrativa: autorização (`require_roles`), isolamento
  tenant (R-11, NFR-MVP-001), paginação/limite da listagem (REQ-AI-001),
  concorrência na seleção (R-16, A-4), desativação sem exclusão (RN-AI-007).
- Auditoria das operações de cadastro (REQ-AI-013; plano §1.9).
- Migração total worker/router (REQ-AI-011, D10/A-9; pontos de corte
  `readiness_worker.py:102-117` e `readiness/router.py:46-51`), seed do
  provedor default (REQ-AI-012, D14/A-6) e passagem de segredo no compose.
- Observabilidade de uso (REQ-AI-010, D9/A-7; `ai_usage_records` +
  `ai_model_prices`).
- Adapters de nuvem (A-1/A-2/A-5/A-10): `OllamaProvider` parameterizado,
  `AnthropicProvider`, `OpenAICompatibleProvider` sobre `httpx` puro;
  placeholder `local-not-required`.
- Superfície de identidade: apenas o existente (Bearer/JWT) — não há nova
  superfície de autenticação; verificado passivamente como base.

### 2.2 Escopo excluído / não avaliado

- **Testes dinâmicos (DAST):** não executados — não há aplicação em execução
  com janela autorizada (`sdd/docs/security-process.md` §1/§7). Nenhum
  ataque, fuzzing ou teste de negação de serviço foi realizado.
- Código de `cadastro-provedores-ia` (não existe); conclusões sobre ele são
  condicionais ao plano aprovado.
- Cadeia de suprimentos/dependências (atribuição do `sdd-vulnerability`; o
  plano A-2 dispensa nova dependência — registrado, mas a validação de
  dependências pertence àquele agente).
- LGPD formal (atribuição do `sdd-lgpd`); criptografia de transporte e
  hardening de infra Docker baseline; prompt injection em contextos de
  readiness (fora do escopo desta feature).
- Segredos reais de ambiente: nenhum material de credencial foi lido de
  configuração real (apenas defaults de código versionado).

### 2.3 Metodologia

1. Leitura integral das entradas obrigatórias (instruções do workspace, papel
   canônico `sdd/agents/sdd-security.agent.md`, specification/plan/analysis
   aprovados, brief, security-process).
2. Modelagem de ameaças com STRIDE como apoio (§4.2 do papel canônico) sobre
   a superfície desenhada; OWASP API Security Top 10 como checklist (quebra
   de controle de acesso — API1, quebra de autenticação — API2, exposição de
   dados — API3, má configuração de autorização — API5, SSRF/injeção).
3. Verificação direta dos âncoras de código citados no plano (todos conferidos
   em `258d9a1`; §6), distinguindo controles implementados (baseline) de
   controles planejados (esta entrega).
4. Classificação de severidade conforme papel canônico §5; `blocking` é
   decisão de política separada — nenhum achado viola política
   explicitamente fornecida nem cria risco crítico para o release; portanto
   nenhum foi marcado `blocking: true`. A qualificação SSRF (R-17) e o
   blast radius (A-3), que o plano submete explicitamente a esta avaliação,
   recebem análise dedicada na §7.

## 3. Componentes, interfaces e fronteiras de confiança

| Componente/Interface | Fronteira | Papel na avaliação |
|---|---|---|
| `GET/POST /api/v1/ai-providers` (novos) | externa → API; ADMIN via Bearer | listagem/criação (REQ-AI-001/002) |
| `PATCH /ai-providers/{id}`, `POST .../deactivate`, `.../select` (novos) | externa → API; ADMIN | alteração/desativação/seleção (REQ-AI-003..005) |
| `POST /ai-providers/{id}/test-connection` (novo) | externa → API; ADMIN; **saída para URL arbitrária** | vetor SSRF administrável (REQ-AI-009, §1.5) |
| `ai_providers` / `ai_provider_selections` (Mongo) | serviço → banco | `api_key_ciphertext` em repouso; unicidade tenant+nome; seleção única por tenant |
| `crypto.py` (novo) + `FLUXIUM_AI_KEYS_SECRET` (env) | segredo → aplicação | blast radius da chave-mestra (A-3/D12) |
| `ProviderResolver` / registry (novo) | gateway → cadastro | resolução por operação, por tenant (A-1) |
| `AnthropicProvider` / `OpenAICompatibleProvider` (novos) | aplicação → internet | `api_key` em trânsito (header); exceções httpx (R-18) |
| `OllamaProvider` (reaproveitado) | aplicação → rede interna | `http://ollama:11434` (`docker-compose.infra.yml:37`); tensiona SSRF (R-17) |
| `worker`/`router` readiness (existentes, cortados) | job → gateway | migração D10/A-9; payload já carrega `tenant_id` (`async_service.py:45`) |
| `AuditService` (`audit_events`, existente) | serviço → banco | trilha `ai_provider.*` (REQ-AI-013) |
| `ai_usage_records` / `ai_model_prices` (novos) | serviço → banco | dado operacional sem credencial (D9/A-7) |
| UI `/admin` aba "Provedores de IA" (nova) | frontend → API | tenant-scoped, ignora workspace (QO-002); chave nunca chega ao frontend |

Ativos cujo comprometimento causa dano: `api_key` de provedores de nuvem
(credencial paga, uso indevido/faturamento), chave-mestra Fernet (decrypta
todas as chaves de todos os tenants), integridade do provedor em uso do
tenant (todos os assessments passam por ele — tráfego/prompts direcionáveis
a servidor malicioso), disponibilidade do pipeline readiness (falha tipada
com fallback manual — NFR-MVP-004/REQ-MVP-010).

## 4. Modelagem de ameaças (STRIDE — síntese)

- **Spoofing:** chave-mestra ou `api_key` vazadas → acesso a provedores de
  nuvem. Superfície de autenticação inalterada (Bearer/JWT existente; nenhuma
  rota pública nova). Vazamento endereçado por masking + não-eco
  (SEC-004) e por segredos fora do banco/compose versionado (D12).
- **Tampering:** alteração não autorizada de cadastro/seleção. Mitigado:
  ADMIN-only (`require_roles`), tenant dos claims (nunca do cliente), índice
  único tenant+nome (409), seleção atômica por tenant (A-4 — R-16 contido).
  Risco residual: ADMIN malicioso/comprometido redireciona o provedor em uso
  (by design — é a superfície administrativa; auditada — REQ-AI-013).
- **Repudiation:** operações administrativas sem trilha — o plano cobre
  created/updated/selected/deactivated; **test-connection** (dispara
  requisição de saída com a chave) não tem evento previsto — lacuna leve
  (SEC-005).
- **Information disclosure:** três vetores — (a) chave em respostas/logs/
  erros (AC-AI-009 + R-18; SEC-004); (b) decrypt massivo via vazamento da
  chave-mestra (A-3 — blast radius, SEC-003); (c) SSRF como canal de
  sondagem da rede interna (SEC-001). Listagem sem chave em claro
  (`api_key_masked` apenas) e cross-tenant → 404/erro padrão NFR-MVP-001.
- **Denial of service:** test-connection sem rate limit (contido — ADMIN,
  timeout 10 s, §1.5); timeout 120 s por chamada < lease 300 s (R-8);
  best-effort de uso não derruba operação (§1.6); listagem sem limite
  explícito (SEC-006 — materialidade baixa no piloto).
- **Elevation of privilege:** não foi encontrado caminho para não-ADMIN:
  todas as 6 rotas exigem `ADMIN` (plano §1.10); papel vem de claims assinados
  (`security.py` baseline); tenant do principal; repositórios filtram
  `tenant_id`. A superfície não cria papéis nem toca identidade.

## 5. Achados

> Formato: ID, título, categoria, severidade, confiança, `blocking`,
> momento de tratamento (**antes do código** = restrição de design imposta
> agora; **durante/depois** = implementação/operacional/futuro).

### SEC-001 — SSRF via `base_url`: lacunas de canonicalização/encoding de IP e DNS rebinding no desenho de `validation.py`

- **Categoria:** injection / exposure (SSRF) • **Severidade:** MEDIUM •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** **antes do
  código** — ajustar o desenho de `validation.py` (plano §1.1) antes do passo
  4; a qualificação R-17 (calibração aceitar/rejeitar) está na §7.1
- **Descrição:** o desenho (plano §1.1, linhas 112-119) define scheme
  allowlist (`http`/`https`), host obrigatório e bloqueio de
  metadata/link-local (`169.254.0.0/16`, `fe80::/10`, `100.100.100.200`
  Aliyun, `metadata.google.internal`), mantendo redes privadas permitidas
  (Ollama interno). O vetor é real: ADMIN edita `base_url` via `POST`/`PATCH`
  (§1.10) e o `test-connection` (§1.5) e o adapter em uso executam
  requisições de saída para essa URL. Lacunas do desenho como descrito:
  1. **Encodings alternativos de IP não cobertos:** `http://2130706433/`,
     `http://0x7f.0.0.1`, `http://0177.0.0.1` (decimal/octal/hex) resolvem
     para 127.0.0.1 sem casar com as regras textuais; IPv4-mapped IPv6
     (`::ffff:169.254.169.254`) também escapa de comparações textuais.
  2. **DNS rebinding/TOCTOU:** a validação ocorre no cadastro/teste, mas a
     requisição resolve o hostname **depois** (`httpx` em `ollama.py:30-33`
     resolve via DNS); um hostname legítimo pode resolver para IP de metadata
     no momento da conexão.
  3. **Blocklist incompleta:** além dos hosts citados, cobrir `metadata.goog`,
     `169.254.169.254` explicitamente (ja está em /16 — ok) e rejeitar
     `0.0.0.0`/host vazio após parse; considerar `fd00::/8` (ULA) se não for
     usado na infra do piloto (não usado hoje — verificar).
  4. **Sem rate limit no test-connection** (contido: timeout 10 s, §1.5).
- **Cenário de ataque:** ADMIN (ou conta ADMIN comprometida) cadastra
  `base_url` apontando para metadata de cloud ou serviços internos frios
  (rede `fluxium-network` compartilha backend/mongo/redis — `mongo` sem
  autenticação e `redis` com senha fraca versionada no compose,
  `docker-compose.infra.yml:36`) e usa o erro/resposta como canal de
  sondagem; ou cadastra hostname próprio que rebinda para IP interno.
- **Impacto:** sondagem/acesso a serviços internos a partir do backend;
  amplificado pela postura de credenciais da infra baseline (ver §6, linha
  compose). Contido por: ator é ADMIN (privilégio já alto), piloto de equipe
  pequena, adapters só falam HTTP JSON para paths fixos (`/v1/messages`,
  `/v1/chat/completions`, `/api/generate`).
- **Controles existentes:** desenho de `validation.py` (planejado) — scheme
  allowlist + blocklist parcial; fail-closed genérico. Insuficientes contra
  encodings/rebinding conforme acima.
- **Remediação recomendada (restrições de design para o passo 4):**
  (a) parsear a URL com `urllib.parse` e **canonicalizar** o host: rejeitar
  inteiros decimais/octal/hex, leading zeros e formas IPv4-mapped não
  canônicas, ou convertê-las para IP e aplicar as regras sobre o IP;
  (b) na conexão, **verificar o IP resolvido** antes de enviar (hook de
  transporte httpx ou `httpx` com resolver custom que rejeita IPs de
  metadata/link-local) — elimina o rebinding na prática;
  (c) manter a calibração aceita na §7.1 (privado permitido) e documentar no
  runbook o risco residual aceito (ADMIN confiável, piloto);
  (d) teste dedicado (já planejado no passo 4 — R-17) cobrindo: metadata
  blockada, encoding alternativo blockado, privado permitido, rebinding
  blockado (mock de resolver).
- **Verificação:** testes unitários de `validation.py` (casos (a)-(b)) +
  teste de integração com hostname mockado (passo 4/5).
- **Requisitos afetados:** REQ-AI-002/003/009; riscos R-10/R-17 do plano.

### SEC-002 — Scheme `http://` permitido para kinds de nuvem expõe a `api_key` em trânsito sem criptografia

- **Categoria:** exposure (credentials in transit) • **Severidade:** MEDIUM •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** **antes do
  código** — regra de scheme por kind no desenho de `validation.py`/schemas
  (passo 2/4)
- **Descrição:** a allowlist de schemes (`http`/`https`, §1.1) vale para
  **todos** os kinds. Para `anthropic`/`openai_compatible`, a chave real viaja
  em header (`x-api-key` / `Authorization: Bearer` — §1.3, linhas 172-183);
  com `base_url` `http://`, a credencial trafega em texto plano pela rede.
  Não há regra no desenho restringindo `http` a `ollama` (rede interna).
- **Cenário de ataque:** cadastro acidental (ou malicioso) de
  `http://api.exemplo.com` para um provedor de nuvem → interceptação de
  tráfego (MITM na rede/Proxy corporativo) captura a chave.
- **Impacto:** comprometimento da chave de provedor de nuvem (uso indevido,
  faturamento); atinge NFR-AI-001 por contiguidade (a criptografia em repouso
  não protege o trânsito).
- **Controles existentes:** nenhum no desenho para esse caso; timeout/erros
  não ajudam.
- **Remediação recomendada:** `anthropic` e `openai_compatible` exigem
  `https` (erro 422 tipado); `http` permitido apenas para `ollama`
  (explicitamente rede interna do piloto). Se a equipe quiser permitir
  `http://` para gateway interno compatível-OpenAI, registrar decisão
  explícita no runbook/entrega (não é bloqueante, mas precisa ser decisão,
  não default).
- **Verificação:** teste unitário: kind de nuvem com `http://` → 422;
  `ollama` com `http://` → aceito.
- **Requisitos afetados:** REQ-AI-002/006; NFR-AI-001 (contexto).

### SEC-003 — Chave-mestra única (A-3): blast radius de decrypt cobre todos os tenants; rotação precisa de procedimento obrigatório

- **Categoria:** secrets / cryptography • **Severidade:** LOW •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante/depois
  (runbook — passo 8; gatilho de reavaliação HKDF registrado)
- **Descrição:** A-3 (plano §1.1, linhas 79-83; §2, linha 351) adota
  chave-mestra **única** Fernet via env, com derivação por tenant (HKDF)
  registrada como evolução **"caso `sdd-security` exija isolamento de blast
  radius"** — esta avaliação é o evento que dispara essa cláusula. O risco é
  real: comprometimento de `FLUXIUM_AI_KEYS_SECRET` (env do processo,
  `docker inspect`, shell history, backup não protegido) decrypta
  `api_key_ciphertext` de **todos** os tenants (R-2). Mitigantes já no
  desenho: chave fora do banco e do compose versionado (D12, §1.8 linhas
  290-292 — precedente JWT linha 40), fail-closed sem a chave (§1.4),
  masking reduz valor de vazamento indireto, auditoria de criação.
- **Cenário de ataque:** vazamento do env do container → decrypt massivo das
  chaves → uso das credenciais de nuvem de todos os tenants.
- **Impacto:** comprometimento de todas as credenciais de IA do piloto;
  contém-se em escopo "piloto, poucos tenants, equipe confiável" (premissa
  H1/D12 — decisão humana aprovada, não reaberta aqui).
- **Controles existentes:** D12 (chave via env, fora do repo), fail-closed,
  masking. **Avaliação:** para o piloto, aceitável — **não** exijo HKDF agora
  (a complexidade de rotação não se justifica com 1 tenant semeado, A-6);
  a condição é que a rotação seja **procedimento obrigatório documentado**:
- **Remediação recomendada:** (a) o runbook (passo 8) deve conter
  procedimento de rotação **executável e verificado** (gerar nova chave,
  re-criptografar ciphertexts, validar decrypt, revogar chave antiga) —
  `scripts/rotate_ai_keys.py` é recomendado, mas opcional na 1ª entrega
  somente se o procedimento manual for testado no walkthrough; (b) a chave
  deve ter entropia Fernet completa (32 bytes urlsafe-base64), nunca ser
  reutilizada de outras envs, e não aparecer em logs/saída de diagnóstico;
  (c) registrar gatilho de reavaliação: **aumenta-se para HKDF por tenant
  quando houver mais de um tenant real ou exigência de isolamento de blast
  radius** (decisão futura/PO); (d) gerar a chave com `Fernet.generate_key()`
  ou `secrets.token_urlsafe(32)` documentado no runbook.
- **Verificação:** walkthrough do runbook de rotação (passo 8); teste de
  decrypt pós-rotação.
- **Requisitos afetados:** REQ-AI-007; NFR-AI-001; riscos R-2/R-11.

### SEC-004 — R-18: exceções do `httpx` nos adapters novos não podem vazar headers/payload com a chave (restrição de implementação sobre baseline já correto)

- **Categoria:** logging / exposure • **Severidade:** LOW • **Confiança:**
  HIGH • **blocking:** `false` • **Tratar:** durante a implementação (passo 4
  — adapters novos; revisão na etapa 7)
- **Descrição:** o baseline do `OllamaProvider` já mapeia exceções para
  mensagens genéricas **sem** ecoar headers/payload
  (`providers/ollama.py:37-48`: `AIProviderTimeoutError`/`AIProviderError`
  com mensagem fixa; `errors.py:4-12` não transporta a requisição) — padrão a
  preservar. O risco é introdução regressiva nos adapters **novos**
  (`AnthropicProvider`, `OpenAICompatibleProvider`): `httpx` pode expor a URL
  e, em logging de debug/traceback, references ao request; se um handler
  logar `exc` com `repr(request)` ou serializar a cadeia `from exc`, a chave
  (header `x-api-key`/`Authorization`) pode escapar para logs estruturados ou
  respostas de erro — inclusive no `test-connection` (§1.5, que retorna
  `reason` sem credencial).
- **Cenário de ataque/impacto:** chamadas falhas a provedores de nuvem
  geram log/erro contendo a chave → vazamento por acesso a logs (ops),
  agregadores ou respostas de API; viola REQ-AI-008/NFR-AI-002 e AC-AI-009.
- **Controles existentes:** mapeamento genérico no baseline (bom); varredura
  por substring da chave planejada (AC-AI-009 — §6 linha 560 do plano).
- **Remediação recomendada (restrições de implementação):** (a) adapters
  novos mapeiam **todas** as exceções httpx para `AIProviderError`/
  `AIProviderTimeoutError` com mensagem fixa, **sem** `request.headers`,
  URL com query sensível ou body; (b) não logar `repr` do request nem a
  cadeia de exceção em nível que capture headers; (c) o `test-connection`
  retorna `reason ∈ {ok, unavailable, auth_failed}` sem material de
  credencial (§1.5 já desenha); (d) estender a varredura AC-AI-009 para
  cobrir logs estruturados **e** as mensagens do test-connection (R-18);
  (e) `mask` nunca retorna a chave (já planejado em `test_crypto.py`).
- **Verificação:** teste de varredura por substring da chave em: resposta
  das 6 rotas, mensagens de erro (inclusive test-connection) e saída de log
  (handler capado) — AC-AI-009.
- **Requisitos afetados:** REQ-AI-008/009; NFR-AI-002; risco R-18.

### SEC-005 — Auditoria: incluir evento para `test-connection` e garantir que metadados não carreguem segredo

- **Categoria:** logging / repudiation • **Severidade:** LOW • **Confiança:**
  HIGH • **blocking:** `false` • **Tratar:** durante a implementação (passos
  2/5 — revisão de código)
- **Descrição:** o plano §1.9 (linhas 296-301) cobre `ai_provider.
created/updated/selected/deactivated` via `AuditService` (baseline aceita
provider/model/correlation/metadata — `shared/audit/service.py:17-36`).
**Lacuna:** `test-connection` dispara uma requisição de saída com a chave
cadastrada para a URL configurada, mas não há evento de auditoria previsto —
é a operação administrativa mais sensível (usa credencial + alcance rede) e
mais ausente da trilha.
- **Cenário de ataque/impacto:** ADMIN dispara testes contra múltiplos
  destinos sem rastro (repúdio); em investigação de uso indevido de chave não
  há evidência de quando/quem acionou.
- **Controles existentes:** `AuditService` com actor/versões/correlation
  (baseline); os 4 eventos planejados.
- **Remediação recomendada:** (a) adicionar evento `ai_provider.tested`
  (com `provider`/`model`/resultado `ok|unavailable|auth_failed` — sem a
  chave nem a URL completa se sensível); (b) exigir que **nenhum** metadado
  de auditoria (nem os 4 eventos nem o novo) contenha `api_key`,
  `api_key_ciphertext` ou `FLUXIUM_AI_KEYS_SECRET` (reuso do princípio do
  precedent pilar-1 SEC-007); (c) actor = `subject` do ADMIN autenticado.
- **Verificação:** teste unitário asserindo conteúdo dos eventos (sem campo
  de credencial) + presença do evento `tested`.
- **Requisitos afetados:** REQ-AI-009/013; NFR-MVP-002.

### SEC-006 — Listagem de provedores sem limite/paginação explícito (`find_by_tenant`)

- **Categoria:** abuse / availability (API) • **Severidade:** LOW •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante a
  implementação (passo 2)
- **Descrição:** `MongoAIProviderRepository.find_by_tenant` (plano §1.1,
  linhas 84-89) e `list_providers` (§1.10, GET) não definem limite/paginação.
  O padrão do backend pagina/limita listagens (ex.: `proposals/router.py:55`
  `limit le=100`; auditoria com cursor — `audit/service.py:57-92`; o
  precedent pilar-1 registrou o mesmo ponto em SEC-004). No piloto o número
  de provedores por tenant é pequeno, materializando risco baixo — mas o
  padrão deve ser consistente.
- **Cenário de ataque/impacto:** tenant com muitos provedores → resposta
  grande/consulta sem cota (DoS leve; degradação de latência). Volume do
  piloto torna o risco baixo.
- **Controles existentes:** índice `tenant_id+active`; masking (não expõe
  chave).
- **Remediação recomendada:** aplicar limite explícito (ex.: padrão 50, máx.
  200) ou paginação por cursor; se a equipe aceitar "sem limite" no piloto,
  registrar o limite aceito no relatório de entrega.
- **Verificação:** teste unitário do roteador (limite aplicado).
- **Requisitos afetados:** REQ-AI-001; NFR-MVP-003 (contexto).

### SEC-007 — Concorrência na seleção do provedor em uso (R-16): desenho A-4 correto; exigir teste dedicado

- **Categoria:** authorization / concurrency • **Severidade:** INFO •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante a
  implementação (passo 5 — teste de concorrência já planejado)
- **Descrição:** A-4 (plano §1.2, linhas 131-137) modela "provedor em uso"
  como coleção dedicada `ai_provider_selections` com **um documento por
  tenant** e seleção via `replace_one(..., upsert=True)` atômico — duas
  seleções simultâneas de dois ADMINs não criam dois "em uso" (unicidade
  garantida por índice único `tenant_id`, §1.11 linha 336). O desenho resolve
  R-16 sem transação multi-documento. Ponto de atenção de segurança: a
  resolução por operação (§1.3) deve ler a seleção **no momento do generate**
  (não cacheada — A-8/R-4), para que desativação/troca valham sem janela.
- **Cenário evitado:** dois provedores "em uso" simultâneos (estado
  inconsistente) ou provider congelado em cache ignorando troca (R-4).
- **Remediação recomendada:** implementar o teste de concorrência planejado
  (duas seleções simultâneas → um único em uso) no passo 5; confirmar que o
  `ProviderResolver` não cacheia a seleção entre operações (A-8).
- **Verificação:** teste de concorrência (passo 5); teste de que alteração
  vale para operações subsequentes (REQ-AI-003/AC).
- **Requisitos afetados:** REQ-AI-005; RN-AI-001/RN-AI-004; risco R-16.

### SEC-008 — Isolamento cross-tenant do cadastro (R-11): desenho correto; exigir testes de acesso cruzado e 404 opaco

- **Categoria:** authorization / tenant isolation • **Severidade:** INFO •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante a
  implementação (passo 5)
- **Descrição:** o desenho já impõe os controles centrais: escopo sempre o
  tenant dos claims, nunca parâmetro do cliente (plano §1.1, linhas 106-108);
  repositórios **sempre** filtram por `tenant_id` (§1.1, linhas 84-89;
  §1.11); cadastro não aceita `workspace_id` como escopo (Analysis §4); UI
  tenant-scoped ignorando workspace (QO-002, §1.9 linhas 305-307). A spec
  (§12, linha 448) define tratamento cross-tenant conforme NFR-MVP-001. O
  padrão F1 do baseline (`authorization.py:10-29`, `_validate_workspaces`/
  `require_workspace_scope`) é o precedente a replicar.
- **Cenário evitado:** ADMIN do tenant A lê/altera/desativa provider do
  tenant B via `{id}` de path (IDOR); ou UI vaza provider entre tenants.
- **Remediação recomendada:** (a) todo lookup por `{id}` é tenant-scoped e
  retorna **404 opaco** (não 403) para id de outro tenant — evita enumeração
  (alinha ao padrão AC-MVP-001/AC-P1); (b) testes de acesso cruzado no
  padrão `test_identity_members_mongo.py` (já planejados no passo 5); (c)
  selections/prices/usage também tenant-scoped quando aplicável (`tenant_id`
  presente nos documentos — §1.11).
- **Verificação:** testes cross-tenant (passo 5); revisão de código das
  queries (etapa 7).
- **Requisitos afetados:** REQ-AI-001..005; NFR-MVP-001; risco R-11.

### SEC-009 — Migração D10/A-9 e seed (A-6): restrições de segredo no script/compose e janela de corte documentada

- **Categoria:** secrets / configuration • **Severidade:** INFO •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante a
  implementação (passos 6/8)
- **Descrição:** o desenho de migração é seguro no núcleo: seed-first +
  resolução dinâmica por job + drain (A-9, §1.7) preserva AC-AI-013 ("worker
  nunca processa jobs sem configuração") sem big-bang; pontos de corte
  verificados (`readiness_worker.py:102-117` — `build_service` instancia
  `AIGatewayService(OllamaProvider())` na linha 116; `router.py:46-51` —
  `lru_cache` do provider); payload do job já carrega `tenant_id`
  (`async_service.py:45`) — sem mudança de contrato. Riscos de segurança
  concentram-se no **seed** e na **passagem de segredo**:
  1. `seed_default_provider.py` aceita a `api_key` do Ollama via env
     `FLUXIUM_SEED_PROVIDER_API_KEY` ou placeholder (A-6, §1.8 linhas 281-288)
     — correto; **não** pode aceitar via argv (precedente pilar-1 SEC-003:
     argv é visível em `ps`/shell history).
  2. `docker-compose.infra.yml` ganha apenas a **passagem** de
     `FLUXIUM_AI_KEYS_SECRET`, valor fora do arquivo versionado (§1.8 linhas
     290-292; precedente JWT) — conferir no diff do passo que nenhum valor
     real é commitado.
  3. Janela de corte (drain) é operacional e documentada no runbook (R-13);
     sem re-enfileiramento automático de `RUNNING` — recuperação via retry
     manual existente.
- **Cenário de ataque/impacto:** chave do seed em argv/history → exposição;
  segredo real commitado no compose → vazamento via repositório; janela de
  corte mal executada → jobs órfãos (disponibilidade, não segredo).
- **Controles existentes:** fail-closed sem `FLUXIUM_AI_KEYS_SECRET` (§1.4);
  env fora do compose versionado (D12); suítes existentes como base de não
  regressão (R-14).
- **Remediação recomendada:** (a) seed só via env/prompt, nunca argv, sem log
  da chave, idempotente (não sobrescreve provider existente); (b) diff do
  compose revisado na etapa 7 confirmando apenas passagem de variável; (c)
  runbook com a janela de corte e o procedimento de recuperação (retry
  manual).
- **Verificação:** revisão de código do script (passo 6); walkthrough do
  runbook (passo 8); AC-AI-012/013 (passo 6).
- **Requisitos afetados:** REQ-AI-011/012; D10/D14; riscos R-13/R-14.

### SEC-010 — Observabilidade de uso (D9/A-7): sem nova superfície de leitura e sem credencial nos registros

- **Categoria:** logging / exposure • **Severidade:** INFO • **Confiança:**
  HIGH • **blocking:** `false` • **Tratar:** durante a implementação (passos
  4/5)
- **Descrição:** `ai_usage_records` (`{tenant_id, provider, model, operation,
correlation_id, tokens, cost_estimated, price_source, created_at}` — §1.11
linha 338) não contém material de credencial; a escrita é best-effort (falha
de gravação não derruba a operação — §1.6 linhas 233-234) e o log de falha
não pode conter segredo. As rotas de §1.10 **não** expõem endpoint de leitura
de uso — nenhuma superfície de consulta nova é criada (evita exposição
indevida). `ai_model_prices` é manual (seed/runbook) e não tem rota de
escrita na API do piloto.
- **Cenário evitado:** registro de uso com segredo; log de falha best-effort
  vazando payload da chamada; endpoint de uso acidentalmente exposto.
- **Remediação recomendada:** (a) confirmar na revisão (etapa 7) que nenhum
  campo de uso/log carrega `api_key`/headers; (b) manter a consulta de uso
  fora da API até decisão futura (se exposta no futuro, tenant-scoped +
  ADMIN); (c) RN-AI-006: sem preço na tabela → `cost_estimated: null` +
  "custo indisponível" explícito (nunca estimar com dado inventado).
- **Verificação:** revisão de código (etapa 7); teste AC-AI-011 (passo 5).
- **Requisitos afetados:** REQ-AI-010; RN-AI-006; D9.

## 6. Controles existentes verificados (evidência — baseline `258d9a1`)

| Controle | Evidência | Estado |
|---|---|---|
| Operações administrativas restritas a ADMIN; 403 sem revelar dados | `shared/auth/authorization.py:10-18` (`require_roles`); padrão a reusar no router novo (plano §1.1) | implementado (baseline) |
| Bearer obrigatório; papel inválido no token → 401; JWT assinado/verificado | `shared/auth/security.py` (verificação com `sub`/`exp`, audience/issuer); `auth_model.py:8-27` (roles enum, claims) | implementado (baseline) |
| Tenant/workspace dos claims; scope validado sem vazamento | `authorization.py:21-29` (`require_workspace_scope`); `auth_model.py:15-27` | implementado (baseline); cadastro usa tenant (não workspace) — QO-002 |
| Mapeamento de exceções httpx para mensagens genéricas, sem eco de request | `features/ai_gateway/providers/ollama.py:37-48`; `errors.py:4-12` | implementado (baseline); deve ser preservado nos adapters novos (SEC-004) |
| Porta `AIProvider` estável para factory/registry | `features/ai_gateway/protocols.py:8-17`; `service.py:16-30` | implementado (baseline); A-1 extende aditivamente |
| Gateway resolve provider por injeção (hoje fixo) | `service.py:16-18`; corte D10 em `readiness_worker.py:116` e `router.py:46-51` | implementado (baseline); migrado no plano §1.7 |
| Auditoria com actor/versões/provider/model/correlation/metadata | `shared/audit/service.py:17-36` | implementado (baseline); eventos `ai_provider.*` planejados (§1.9) |
| Segredos JWT via env, fora do compose versionado (precedente de D12) | `config/settings.py:27-35`; `docker-compose.infra.yml` (passagem de variável) | implementado (baseline); `FLUXIUM_AI_KEYS_SECRET` replica o padrão |
| Fail-closed de configuração ausente (precedente) | `settings.py` sem default de segredo JWT; erro em runtime | padrão a replicar no fail-closed de `FLUXIUM_AI_KEYS_SECRET` (§1.4) |
| Timeouts e tratamento de falha NFR-MVP-004 | `ollama.py:18,32` (timeout 120 s); `<` lease 300 s (R-8) | implementado (baseline); adapters novos preservam |
| Ollama em rede interna (`http://ollama:11434`) | `docker-compose.infra.yml:37` | implementado (baseline); tensiona SSRF — §7.1 |
| Infra interna baseline com credenciais fracas | `docker-compose.infra.yml:36` (redis com senha fraca versionada); mongo sem autenticação na URI (`settings.py:21`) | **observação de infra (fora do escopo desta entrega)** — amplifica impacto do SSRF (SEC-001); registrar como hardening futuro |
| Suítes de não regressão | `test_service.py`, `test_ollama.py`, `test_readiness_worker.py`, `test_async_service.py`, `test_readiness_redis.py` (R-14) | implementado (baseline); preservadas por extensão aditiva (A-1/A-5) |

## 7. Análises dedicadas

### 7.1 Qualificação SSRF × Ollama interno (R-10/R-17) — decisão de segurança solicitada pelo plano

O plano (R-17, linha 421) submete explicitamente a esta avaliação a calibração
de `validation.py`: bloquear **todos** os IPs privados quebraria o Ollama
interno (`http://ollama:11434` — `docker-compose.infra.yml:37`); liberar tudo
abre metadata de cloud. Perguntas e conclusões:

1. **Quem é o ator com capacidade de editar `base_url`?** Somente `ADMIN`
   autenticado do próprio tenant (rotas §1.10; `require_roles`). Não há
   superfície não autenticada nem caminho de não-ADMIN (SEC-008). O ator já
   possui privilégio administrativo alto — o SSRF não é escalada, é
   capacidade adicional de um ator já privilegiado.
2. **O que o bloqueio total de IPs privados quebraria?** O seed default
   (A-6) e o piloto dependem do Ollama em hostname interno na rede
   `fluxium-network`. Bloquear privado tornaria o caminho default inviável —
   rejeitado.
3. **O bloqueio "somente metadata/link-local" é suficiente?** Para metadata
   de cloud (AWS/GCE/Azure IMDS em `169.254.169.254`, Alibaba
   `100.100.100.200`, hostnames `metadata.google.internal`), sim — **desde
   que** a verificação seja sobre o IP canônico/resolvido e não sobre strings
   textuais (lacunas de encoding e rebinding — SEC-001). Redes privadas
   gerais (10/8, 172.16/12, 192.168/16, localhost) permanecem alcançáveis:
   risco residual aceito, contido por (a) ator ADMIN, (b) adapters só falam
   HTTP JSON para paths fixos, (c) infra baseline do piloto em rede isolada.
4. **Decisão desta avaliação:** a calibração proposta pelo plano está
   **ACEITA para o piloto**, condicionada às restrições SEC-001 (canonicalização,
   verificação do IP resolvido na conexão, blocklist expandida) e SEC-002
   (https obrigatório para kinds de nuvem). O risco residual aceito
   (ADMIN malicioso pode sondar a rede privada interna) deve constar do
   runbook/relatório de entrega como limite aceito — não exige HKDF/allowlist
   de hosts no piloto.
5. **Gatilho de reavaliação:** se o piloto sair de rede isolada, receber mais
   tenants ou expuser serviços internos sensíveis na mesma rede, reavaliar
   allowlist de hosts de saída (decisão futura/PO + infra).

### 7.2 Blast radius da chave-mestra única (A-3) — condição registrada pelo plano

A-3 condiciona a derivação por tenant (HKDF) a "achado do `sdd-security`"
(§1.1 linha 82; §2 linha 351). Esta avaliação conclui:

- **Não** há achado que **exija** HKDF nesta entrega: o piloto tem um tenant
  semeado (A-6/D14), equipe única confiável e a chave-mestra já está isolada
  do banco/repositório versionado (D12). Exigir HKDF agora adicionaria
  complexidade de rotação desproporcional.
- O risco de blast radius (decrypt massivo se a env vazar) é **aceito como
  limite**, com contrapartidas obrigatórias: rotação com procedimento
  executável no runbook (SEC-003), entropia Fernet completa, chave nunca em
  log/saída, e gatilho de reavaliação registrado (multi-tenant real → HKDF).
- Registra-se para o PO: se a política de segurança futura exigir isolamento
  por tenant (ex.: mais de um tenant production), a evolução HKDF
  (`FLUXIUM_AI_KEYS_SECRET` + `tenant_id` → chave Fernet derivada) é o
  caminho, com migração re-criptografando ciphertexts.

## 8. Premissas, exclusões e evidências indisponíveis

- Avaliação de **desenho**: nada de `cadastro-provedores-ia` está codificado;
  conclusões sobre o código novo são condicionais ao plano aprovado. Os
  achados SEC-001..SEC-010 são restrições/recomendações a incorporar, não
  bugs confirmados.
- Nenhum teste dinâmico executado (sem alvo autorizado); nenhum segredo real
  descoberto/exposto (apenas defaults versionados lidos).
- Evidências não verificadas diretamente: conteúdo futuro de
  `validation.py`, `crypto.py`, adapters, seed, runbook e testes novos (não
  existem); a revisão de código (etapa 7) deve conferir o cumprimento das
  restrições SEC-001..SEC-010.
- Premissas de materialidade: piloto com poucos tenants/equipe confiável
  (H1); rede `fluxium-network` isolada; Ollama local default. Se qualquer
  premissa mudar (§7.1 item 5), reavaliar.
- A postura de credenciais da infra baseline (redis senha fraca versionada,
  mongo sem auth — §6) é pré-existente e fora do escopo desta entrega;
  registrada como hardening futuro e como amplificador de impacto do SSRF.

## 9. Mitigações priorizadas e testes de validação sugeridos

| Prioridade | Achado | Ação | Onde |
|---|---|---|---|
| 1 (antes do código) | SEC-001 | Canonicalização de IP + verificação do IP resolvido + blocklist expandida em `validation.py` | desenho §1.1 → passos 2/4 |
| 1 (antes do código) | SEC-002 | `https` obrigatório para kinds de nuvem; `http` só para `ollama` | desenho §1.1/schemas → passos 2/4 |
| 2 (durante) | SEC-004 | Adapters novos sem eco de headers/payload; varredura AC-AI-009 estendida a logs + test-connection | passo 4 |
| 2 (durante) | SEC-005 | Evento `ai_provider.tested`; metadados de auditoria sem segredo; actor = subject | passos 2/5 |
| 2 (durante) | SEC-008 | Lookups `{id}` tenant-scoped com 404 opaco; testes cross-tenant | passo 5 |
| 2 (durante) | SEC-007 | Teste de concorrência de seleção; resolver sem cache de seleção | passo 5 |
| 2 (durante) | SEC-006 | Limite/paginação na listagem (ou registro do limite aceito) | passo 2 |
| 2 (durante) | SEC-009 | Seed só via env/prompt; compose só passa variável; runbook da janela de corte | passos 6/8 |
| 2 (durante) | SEC-010 | Uso sem credencial; sem endpoint de leitura; RN-AI-006 explícito | passos 4/5 |
| 3 (durante/depois) | SEC-003 | Runbook de rotação executável; HKDF como evolução com gatilho | passo 8 / futuro |

Testes de validação já planejados no plano e confirmados como suficientes
para os achados: varredura AC-AI-009 (SEC-004), teste dedicado SSRF do passo
4 (SEC-001), testes cross-tenant do passo 5 (SEC-008), teste de concorrência
do passo 5 (SEC-007), suítes de não regressão R-14. Sugestões adicionais
deste relatório: teste de canonicalização de encoding de IP (SEC-001), teste
de scheme por kind (SEC-002), asserção de conteúdo dos eventos de auditoria
incluindo `tested` (SEC-005), walkthrough do runbook de rotação (SEC-003).

## 10. Status geral e revisão humana

- **Status:** `WARNING` — 10 achados (0 blocking; 2 MEDIUM, 3 LOW, 5 INFO),
  todos com mitigação identificada e momento de tratamento definido.
- **Recomendação de gate (passo 1):** condição atendida — relatório sem
  achado `blocking` não tratado; **APTO** para prosseguir com os passos 2–10,
  desde que as restrições de prioridade 1 (SEC-001/SEC-002) sejam incorporadas
  ao desenho antes do passo 4 e as de prioridade 2 sejam implementadas e
  verificadas na revisão de código (etapa 7).
- **Decisão humana:** a aprovação formal do gate e a aceitação dos riscos
  residuais (SSRF em rede privada — §7.1; blast radius da chave-mestra —
  §7.2) são atribuição do PO/responsável técnico via
  `sdd/scripts/control.py` — este relatório não registra gate nem transição
  de run (`sdd/docs/security-process.md` §4).
- Revisão de segurança recomendada novamente na etapa 7 (revisão
  independente da implementação), confirmando o cumprimento das restrições
  SEC-001..SEC-010 no código real (`sdd/docs/security-process.md` §2).

---

## Apêndice A — Envelope comum de resultado (resumo)

```json
{
  "agent_id": "sdd-security",
  "agent_name": "Security Assessment",
  "status": "WARNING",
  "summary": "Avaliacao independente do desenho de cadastro de provedores de IA por tenant (run cadastro-provedores-ia, passo 1 bloqueante, D12). Nenhum achado blocking. Qualificacao SSRF R-10/R-17 aceita para o piloto (bloquear metadata/link-local, privado permitido) condicionada a canonicalizacao de IP e verificacao do IP resolvido; blast radius da chave-mestra unica (A-3) aceito com rotacao obrigatoria no runbook. 10 achados (2 MEDIUM, 3 LOW, 5 INFO) com mitigacoes antes/durante/depois. Veredito: APTO para passos 2-10 condicional as restricoes SEC-001/SEC-002 antes do passo 4.",
  "scope": {
    "target": "Cadastro de provedores de IA por tenant (REQ-AI-001..014) — desenho no implementation-plan aprovado + codigo baseline 258d9a1",
    "included": [
      "criptografia da api_key (Fernet, chave-mestra env, D12/A-3)",
      "masking/nao-eco da chave (REQ-AI-008, R-18)",
      "SSRF via base_url admin (R-10/R-17) e test-connection",
      "superficie administrativa (autorizacao, isolamento tenant, paginação, concorrencia)",
      "auditoria (REQ-AI-013)",
      "migracao worker/router (D10/A-9) e seed (D14/A-6)",
      "observabilidade de uso (D9/A-7)",
      "adapters de nuvem (A-2 httpx puro) e superficie de identidade existente"
    ],
    "excluded": [
      "testes dinamicos (sem alvo em execucao autorizado)",
      "codigo de cadastro-provedores-ia (nao implementado)",
      "cadeia de suprimentos (sdd-vulnerability)",
      "LGPD formal (sdd-lgpd)",
      "hardening de infra Docker baseline (registrado como futuro)"
    ],
    "artifacts_reviewed": [
      "docs/domains/product-management/cadastro-provedores-ia/specification.md",
      "docs/domains/product-management/cadastro-provedores-ia/implementation-plan.md",
      "docs/domains/product-management/cadastro-provedores-ia/analysis.md",
      "docs/domains/product-management/cadastro-provedores-ia/discovery-brief.md",
      "backend/app/features/ai_gateway/* (service, protocols, errors, providers/ollama)",
      "backend/app/config/settings.py",
      "backend/app/shared/auth/* (authorization, auth_model, security)",
      "backend/app/shared/audit/service.py",
      "backend/app/workers/readiness_worker.py",
      "backend/app/features/readiness/router.py",
      "docker/docker-compose.infra.yml",
      "docs/domains/product-management/pilar-1-fechar-piloto/security-assessment.md (precedente de formato)",
      "sdd/docs/security-process.md, sdd/agents/sdd-security.agent.md"
    ]
  },
  "findings": [
    {"id": "SEC-001", "title": "SSRF via base_url: lacunas de canonicalizacao/encoding de IP e DNS rebinding no desenho de validation.py", "category": "injection", "severity": "MEDIUM", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-002", "title": "Scheme http:// permitido para kinds de nuvem expoe api_key em transito sem criptografia", "category": "exposure", "severity": "MEDIUM", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-003", "title": "Chave-mestra unica (A-3): blast radius cobre todos os tenants; rotacao obrigatoria no runbook; HKDF como evolucao", "category": "secrets", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-004", "title": "R-18: adapters novos nao podem vazar headers/payload httpx com a chave em logs/erros", "category": "logging", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-005", "title": "Auditoria: incluir evento ai_provider.tested; metadados sem segredo", "category": "logging", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-006", "title": "Listagem de provedores sem limite/paginacao explicito (find_by_tenant)", "category": "abuse", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-007", "title": "Concorrencia na selecao (R-16): desenho A-4 correto; exigir teste dedicado e resolver sem cache", "category": "authorization", "severity": "INFO", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-008", "title": "Isolamento cross-tenant (R-11): desenho correto; exigir testes cruzados e 404 opaco", "category": "authorization", "severity": "INFO", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-009", "title": "Migracao D10/A-9 e seed A-6: segredo so via env/prompt; compose so passa variavel; runbook da janela de corte", "category": "secrets", "severity": "INFO", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-010", "title": "Observabilidade D9/A-7: sem nova superficie de leitura e sem credencial nos registros de uso", "category": "logging", "severity": "INFO", "confidence": "HIGH", "blocking": false}
  ],
  "coverage": {
    "areas_assessed": ["gestao de credenciais/criptografia", "SSRF/exposure de saida", "autorizacao e isolamento tenant", "concorrencia", "auditoria/repudio", "validacao de entrada", "migracao/configuracao", "observabilidade", "abuse/DoS (parcial)"],
    "areas_not_assessed": ["DAST/runtime", "codigo novo (nao existe)", "dependencias (sdd-vulnerability)", "criptografia de transporte", "LGPD", "hardening de infra baseline"],
    "requirements_analyzed": 14,
    "requirements_total": 14
  },
  "limitations": [
    "avaliacao de desenho (pre-implementacao); codigo de cadastro-provedores-ia nao existe",
    "sem testes dinamicos (nenhum alvo autorizado)",
    "validation.py, crypto.py, adapters, seed, runbook e testes novos ainda nao existem — verificacao pendente nas etapas seguintes (code review etapa 7)"
  ],
  "human_review_required": true
}
```

## Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-23 | Criação da avaliação de segurança independente (passo 1 da ordem de implementação, D12/R-10/R-17) sobre o desenho de cadastro de provedores de IA por tenant; qualificação SSRF aceita para o piloto condicionada a SEC-001/SEC-002; blast radius A-3 aceito com rotação obrigatória; 10 achados (0 blocking; 2 MEDIUM, 3 LOW, 5 INFO); veredito APTO condicional; nenhum gate registrado nem run alterado; nenhum código alterado | sdd-security (agente standalone) |
