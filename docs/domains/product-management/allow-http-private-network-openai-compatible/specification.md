# Specification — Permitir `http` para `openai_compatible` em rede privada (RFC1918)

> **Domínio:** `product-management`
>
> **Feature:** `allow-http-private-network-openai-compatible`
>
> **Status:** `aprovada` em 2026-12-24 por `tiagoBarbano` (PO) — gate
> `specification` do run `allow-http-private-network-openai-compatible`
> registrado com evidência na conversa (respostas QO-HN-001..005 +
> confirmação explícita do gate)
>
> **Perfil de uso:** `to-be` (comportamento desejado)
>
> **Run SDD:** `docs/plan/sdd-runs/allow-http-private-network-openai-compatible.json`
>
> **Fontes:**
>
> - `sources/decisao-po-allow-http-rede-privada.md` — registro da decisão do
>   Product Owner (`tiagoBarbano`) na conversa de 2026-12-23/24: opção **B**
>   (permitir `http` para `openai_compatible` em rede privada); opções A
>   (TLS no Strata) e C (manter Ollama) **não** escolhidas. **Não existe
>   documento externo**: a evidência é a conversa, registrada pelo
>   orquestrador e refletida no item AI-06 do backlog;
> - `docs/plan/backlog.md` (item AI-06 — decisão registrada como
>   "**Decidido** (PO 2026-12-24: opção B)");
> - `docs/domains/product-management/cadastro-provedores-ia/specification.md`
>   (spec existente da feature afetada — REQ-AI-001..014, RN-AI-001..007,
>   NFR-AI-001/002; aprovada em 2026-12-23; run terminal — **não reaberta**);
> - `docs/domains/product-management/cadastro-provedores-ia/security-assessment.md`
>   (achado **SEC-002** — `https` obrigatório para kinds de nuvem — e
>   calibração SSRF aceita na §7.1 / risco R-17: redes privadas já permitidas
>   na blocklist);
> - `docs/domains/product-management/cadastro-provedores-ia/traceability.md`
>   (linha SEC-002 — regra implementada e testada em
>   `validation.py`);
> - verificação em código (2026-12-24) de
>   `backend/app/features/ai_providers/validation.py` (linhas 14-16 e
>   90-100) e `backend/app/features/ai_gateway/providers/openai_compatible.py`
>   (`api_key` viaja no header `Authorization: Bearer`) — usada apenas como
>   ancoragem factual do estado atual, nunca como fonte de requisito;
> - precedente de formato/entrega:
>   `docs/domains/product-management/pilar-1-fechar-piloto/specification.md`
>   (feature própria com IDs próprios e histórico de decisões em conversa).
>
> O status definitivo e a aprovação vivem no run SDD, não neste documento.
> O validador do kit reconhece apenas IDs `REQ-\d{3}`; os IDs desta entrega
> usam sufixo de feature (`REQ-HN-###`), seguindo o precedente dos runs
> `pilar-1-fechar-piloto` (`REQ-P1-###`) e `cadastro-provedores-ia`
> (`REQ-AI-###`), com verificação manual na etapa `traceability`.

---

## 1. Objetivo

Permitir que um `ADMIN` do tenant cadastre e altere um provedor de IA do
`kind` `openai_compatible` cujo `base_url` use o scheme `http`, **desde que o
host do `base_url` esteja em faixa de rede privada RFC1918** (10.0.0.0/8,
172.16.0.0/12, 192.168.0.0/16), desbloqueando o cadastro do servidor Strata
local (`http://192.168.0.238:8080/v1`) no piloto interno — mantendo
`https` obrigatório para `anthropic`, mantendo `ollama` inalterado e
preservando todos os demais controles de segurança do cadastro
(criptografia em repouso, masking, blocklist SSRF, auditoria).

## 2. Contexto

### 2.1 Fatos do estado atual (com evidência)

- **Regra atual de scheme por kind:** `backend/app/features/ai_providers/validation.py`
  define `CLOUD_KINDS = ("anthropic", "openai_compatible")` (linha 16) e
  rejeita `http` para esses kinds com o erro
  `base_url must use https for cloud provider kinds` (linhas 94-95);
  `http` é permitido apenas para `ollama`. Motivo registrado no código e na
  avaliação de segurança: a `api_key` viaja no header `Authorization`
  (`providers/openai_compatible.py`, `_headers()`, linhas 37-38) e não pode
  trafegar em texto plano (achado **SEC-002** da security assessment,
  incorporado "antes do código").
- **A blocklist SSRF do produto já permite redes privadas:**
  `validation.py` bloqueia apenas metadata/link-local
  (`169.254.0.0/16`, `100.100.100.200/32`, `fe80::/10`, `fd00::/8`,
  `0.0.0.0` e hostnames de metadata); redes privadas (10/8, 172.16/12,
  192.168/16, loopback) **permanecem permitidas** — calibração aceita na
  §7.1 da security assessment (risco R-17 do plano). O único bloqueio hoje
  contra o cenário do piloto é a exigência de `https` por kind.
- **A regra não está expressa como REQ/RN na specification funcional de
  cadastro-provedores-ia:** ela veio da avaliação de segurança (SEC-002) e
  foi incorporada diretamente ao código. O processo de segurança
  (`sdd/docs/security-process.md`, etapa 0) exige que requisitos de
  segurança entrem na specification como `REQ`/`RNF`; esta entrega formaliza
  a relaxação **como decisão de produto**, com sua própria specification.
- **Motivação real:** o Product Owner (`tiagoBarbano`) quer cadastrar no
  piloto interno um servidor Strata local (API compatível com OpenAI) em
  `http://192.168.0.238:8080/v1` e foi bloqueado por esse erro durante
  tentativa de cadastro (descoberta registrada no backlog AI-06).
- **Estado dos runs:** `cadastro-provedores-ia` está terminal
  (`deployment: deployed`, stack Docker 2026-12-23 — backlog, regra "Não
  reabrir runs terminais"). A relaxação é tratada por esta feature própria,
  que referencia e complementa a spec existente sem reabri-la.

### 2.2 Decisão humana (fonte desta entrega)

Na conversa de 2026-12-23/24 foram apresentadas três opções ao PO:
**(A)** TLS no Strata via reverse proxy, **(B)** decisão de produto
permitindo `http` para `openai_compatible` em rede privada (relaxa SEC-002
para RFC1918), **(C)** manter Ollama no piloto. O PO respondeu
explicitamente **"B"**; as opções A e C não foram escolhidas (ver
`sources/decisao-po-allow-http-rede-privada.md` e backlog AI-06).

### 2.3 O que esta specification NÃO é

- Não reabre nem altera a specification `cadastro-provedores-ia` nem seu run;
- não reabre as decisões D1–D15 do brief de cadastro-provedores-ia;
- não cria aprovação: o gate `specification` do run
  `allow-http-private-network-openai-compatible` aguarda confirmação humana.

## 3. Escopo

### 3.1 Incluído

- **Relaxação da regra de scheme para `openai_compatible`:** aceitar
  `base_url` com scheme `http` quando o host pertencer às faixas privadas
  RFC1918 (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16), na validação de
  cadastro e alteração de provedor (REQ-HN-001; RN-HN-001/002).
- **Preservação do comportamento para `anthropic`:** `https` continua
  obrigatório; `http` continua rejeitado para esse kind (REQ-HN-002).
- **Preservação do comportamento para `ollama`:** inalterado — `http` já é
  permitido (REQ-HN-003).
- **Preservação integral da blocklist SSRF existente:** metadata/link-local
  continuam bloqueados; a relaxação não altera a blocklist nem a verificação
  do IP resolvido na conexão (REQ-HN-004; não-objetivo 3.2).
- **Registro do risco aceito:** `api_key` trafega em texto plano (HTTP)
  dentro da rede privada do piloto; aceitação documentada nesta spec e no
  run (RN-HN-002; §17).

### 3.2 Não incluído (non-goals)

- **TLS/reverse proxy no Strata** (opção A da conversa) — descartada pelo PO.
- **Manter apenas Ollama no piloto** (opção C) — descartada pelo PO.
- **Permitir `http` para `anthropic`** em qualquer faixa — fora do escopo.
- **Alterar a blocklist SSRF existente** (metadata/link-local bloqueados;
  privadas permitidas — calibração §7.1/R-17 inalterada).
- **Alterar regras do MVP** (RN-001..007), **criptografia em repouso**
  (REQ-AI-007/NFR-AI-001), **masking/não eco da chave** (REQ-AI-008/
  NFR-AI-002), **fallback/retry** (RN-AI-001) ou a **máquina de estados**
  do cadastro.
- **Reabrir o run `cadastro-provedores-ia`** (terminal) ou editar sua
  specification/traceability como parte desta entrega.
- **Allowlist de hosts** ou política de rede além das faixas RFC1918 —
  qualquer coisa além disso é questão em aberto (§18), não escopo.
- Decisões de implementação (como a relaxação será codificada) pertencem à
  Analysis e ao Implementation Plan.

## 4. Atores

| Ator | Descrição nesta entrega |
|------|-------------------------|
| Admin | Cadastra/altera provedores `openai_compatible` com `base_url` `http` em rede privada, nas superfícies já existentes (API/UI do run `cadastro-provedores-ia`); nenhuma nova permissão é criada |
| Product Owner (`tiagoBarbano`) | Decidiu a opção B (2026-12-23/24); decide as questões em aberto desta specification |
| Operação | Opera o piloto; destinatária do registro do risco aceito (RN-HN-002) |

Nenhum ator novo é criado; papéis do produto permanecem os da baseline
(`ADMIN`, `PRODUCT_MANAGER`, `CONTRIBUTOR`, `VIEWER` — spec
`cadastro-provedores-ia` §4).

## 5. Pré-condições

- Run `cadastro-provedores-ia` entregue e deployado (stack Docker,
  2026-12-23 — backlog AI-06/regra de runs terminais); as superfícies de
  cadastro/alteração de provedores existem e operam.
- Piloto interno com o servidor Strata local acessível em
  `http://192.168.0.238:8080/v1` na rede privada do piloto (fato da
  descoberta de 2026-12-23; endereço citado pelo PO — confirmar alcance de
  rede na Analysis, não nesta etapa).
- Esta specification aprovada no run
  `allow-http-private-network-openai-compatible` (gate `specification`).

## 6. Requisitos Funcionais

> IDs estáveis novos desta entrega (`REQ-HN-###`), seguindo o precedente de
> sufixo de feature dos runs `pilar-1-fechar-piloto` (`REQ-P1-###`) e
> `cadastro-provedores-ia` (`REQ-AI-###`). Nenhuma colisão com IDs
> existentes (`REQ-MVP-*`, `REQ-P1-*`, `REQ-AI-001..014`, `RN-*`, `AC-*`,
> `NFR-*` — verificado por varredura no repositório).

- **REQ-HN-001** — Relaxação da regra de scheme para `openai_compatible`: o
  sistema deve aceitar `base_url` com scheme `http` para um provedor do
  `kind` `openai_compatible` quando o **IP literal** do `base_url` pertencer
  às faixas de rede privada RFC1918 (10.0.0.0/8, 172.16.0.0/12,
  192.168.0.0/16) — hostnames não contam para a relaxação (QO-HN-002
  resolvida em 2026-12-24) —, na validação de **criação e alteração** de
  provedor (mesma validação de `base_url` das operações existentes —
  REQ-AI-002/REQ-AI-003 da spec `cadastro-provedores-ia`). O caso de uso do
  piloto é `http://192.168.0.238:8080/v1`. Para host fora dessas faixas
  (incluindo hostnames), a regra atual (`https` obrigatório) permanece
  integralmente.
  **Origem:** decisão do PO (opção B, conversa 2026-12-23/24 —
  `sources/decisao-po-allow-http-rede-privada.md`); relaxação deliberada de
  SEC-002 registrada na security assessment. **Classificação:** EXPLICIT
  (decisão do PO; faixas RFC1918 explicitamente nomeadas na decisão).

- **REQ-HN-002** — `anthropic` permanece com `https` obrigatório: o sistema
  deve continuar rejeitando `base_url` com scheme `http` para o `kind`
  `anthropic`, em qualquer faixa de rede (inclusive privada). Nenhum
  relaxamento se aplica a esse kind.
  **Origem:** DERIVED da decisão B (o relaxamento cobre apenas
  `openai_compatible`) + regra atual de SEC-002 (restrição de segurança que
  não é revogada). **Classificação:** DERIVED.

- **REQ-HN-003** — `ollama` permanece inalterado: o comportamento atual de
  validação de `base_url` para o `kind` `ollama` (`http` já permitido) não é
  alterado por esta entrega.
  **Origem:** DERIVED do non-goal explícito ("`ollama` permanece como
  está") e do fato de que a regra atual já permite `http` para esse kind.
  **Classificação:** DERIVED.

- **REQ-HN-004** — Controles de segurança existentes permanecem integrais:
  a relaxação não altera a blocklist SSRF (metadata/link-local bloqueados),
  a verificação do IP resolvido na conexão (SEC-001(b)/H-1), a criptografia
  em repouso da `api_key` (REQ-AI-007/NFR-AI-001), o masking/não eco
  (REQ-AI-008/NFR-AI-002) nem a auditoria (REQ-AI-013). O cadastro de um
  provedor `openai_compatible` via `http` em rede privada passa por todos os
  controles existentes, sem exceção além da regra de scheme.
  **Origem:** DERIVED do non-goals (§3.2) e das restrições SEC-001..SEC-010
  que não são tocadas pela decisão. **Classificação:** DERIVED.

## 7. Requisitos Não Funcionais

> Nenhum NFR novo é criado por esta entrega. Aplicações relevantes dos NFRs
> existentes (IDs com sufixo de feature — mesma ressalva de validador da
> spec `cadastro-provedores-ia` §6):

- **NFR-AI-001** (criptografia de credenciais em repouso) e **NFR-MVP-005**
  (segredos nunca chegam ao frontend): permanecem integrais para provedores
  cadastrados via `http` em rede privada (REQ-HN-004). A relaxação vale
  **somente** para o trânsito (transporte) na rede privada do piloto — ver
  RN-HN-002.
- **NFR-AI-002** (masking de credenciais): permanece integral.
- **NFR-MVP-010** (testes cobrindo regras, erros, isolamento e fluxos
  críticos): aplica-se à regressão desta entrega — os testes existentes da
  regra de scheme (ex.: `test_cloud_kinds_require_https`,
  `test_create_cloud_provider_with_http_is_rejected`) devem ser revisados
  para refletir a nova regra sem perder cobertura dos casos que permanecem.

## 8. Regras de Negócio

> IDs novos (`RN-HN-###`); as regras `RN-001..007` (MVP), `RN-AI-001..007`
> (cadastro-provedores-ia) e `RN-P1-*` permanecem válidas e são
> referenciadas, não renumeradas.

- **RN-HN-001** — Faixas elegíveis para `http` no `kind` `openai_compatible`:
  exclusivamente as faixas privadas RFC1918 — `10.0.0.0/8`, `172.16.0.0/12`,
  `192.168.0.0/16`. Qualquer outro host (público, metadata/link-local,
  loopback de outras faixas, IPv6 fora dessas faixas) segue a regra atual de
  `https` obrigatório para kinds de nuvem. A definição de "host em rede
  privada" vale **apenas para IP literal** nas faixas RFC1918 (QO-HN-002
  resolvida em 2026-12-24): hostnames que resolvem para faixas privadas
  (ex.: `host.docker.internal`, nomes locais) **não** contam para a
  relaxação e seguem exigindo `https`.
  **Origem:** decisão do PO (opção B — faixas explicitamente nomeadas).
  **Classificação:** EXPLICIT.

- **RN-HN-002** — **Risco aceito e documentado:** para provedores
  `openai_compatible` com `base_url` `http` em rede privada, a `api_key`
  (header `Authorization: Bearer`) trafega em **texto plano** dentro da rede
  privada do piloto. A aceitação desse risco é decisão humana do PO (opção
  B); a criptografia em repouso (REQ-AI-007/NFR-AI-001) e o masking
  (REQ-AI-008/NFR-AI-002) **não mudam**. O risco deve constar do registro de
  entrega/runbook como limite aceito (mesmo padrão da calibração SSRF §7.1
  da security assessment, que exige registro do risco residual aceito).
  **Origem:** decisão do PO; SEC-002 (impacto conhecido do relaxamento).
  **Classificação:** EXPLICIT (risco registrado na decisão) + DERIVED
  (obrigatoriedade de registro no runbook — padrão §7.1/SEC-001(c)).

- **RN-HN-003** — Esta specification **referencia e complementa** a spec
  `cadastro-provedores-ia` sem reabrir seu run (terminal): a relaxação de
  SEC-002 vale apenas para `openai_compatible` + RFC1918; o controle SEC-002
  permanece integral para `anthropic` e para `openai_compatible` fora de
  RFC1918. Nenhuma outra regra da spec de cadastro-provedores-ia é
  alterada.
  **Origem:** decisão de processo (runs terminais não reabrem — backlog);
  escopo da decisão B. **Classificação:** DERIVED.

## 9. Fluxos

### 9.1 Fluxo principal — cadastro do Strata local via `http`

1. `ADMIN` acessa a aba "Provedores de IA" do `/admin` e cria um provedor
   com `kind = openai_compatible`, `base_url = http://192.168.0.238:8080/v1`,
   modelo e `api_key` (superfícies existentes — REQ-AI-002/REQ-AI-014).
2. A validação de `base_url` aceita o scheme `http` porque o host está em
   faixa RFC1918 (REQ-HN-001, RN-HN-001); os demais controles seguem
   vigentes: criptografia da chave (REQ-AI-007), masking (REQ-AI-008),
   auditoria (REQ-AI-013), blocklist SSRF (REQ-HN-004).
3. O fluxo de uso/teste do provedor é o existente da spec
   `cadastro-provedores-ia`: o teste de conexão usa o `base_url` já validado
   e persistido no cadastro, sem revalidação adicional (QO-HN-003 resolvida
   em 2026-12-24); o worker usa a configuração persistida sem revalidar
   scheme/faixa (QO-HN-004 resolvida em 2026-12-24).

### 9.2 Fluxos de erro

- **`http` para `openai_compatible` com host fora de RFC1918:** rejeitado com
  erro adequado (comportamento atual mantido — REQ-HN-001).
- **`http` para `anthropic`:** rejeitado com erro adequado, em qualquer
  faixa (REQ-HN-002).
- **Host em metadata/link-local (inclusive via `http`):** rejeitado pela
  blocklist SSRF existente (REQ-HN-004) — comportamento atual.

## 10. Dados

Nenhum dado novo é criado. O modelo conceitual do provedor de IA
(`nome`, `kind`, `base_url`, modelo, `api_key` criptografada, situação,
indicador de em uso — spec `cadastro-provedores-ia` §10) permanece
inalterado; apenas o domínio de valores aceitos para `base_url` de
`openai_compatible` se amplia (scheme `http` em RFC1918).

## 11. Estados

Não se aplica: nenhum estado ou transição de entidade é alterado por esta
entrega (a máquina de estados do cadastro — ATIVO/DESATIVADO — permanece).

## 12. Permissões

Não se aplica: nenhuma permissão nova. As operações de cadastro/alteração
continuam restritas a `ADMIN` do tenant (decisão D5 da spec
`cadastro-provedores-ia`).

## 13. Integrações

- **Servidor Strata local** (`http://192.168.0.238:8080/v1`, API compatível
  com OpenAI) na rede privada do piloto: primeiro alvo de uso da relaxação.
  Contrato esperado: o mesmo dos adapters `openai_compatible` existentes
  (`/v1/chat/completions` — `providers/openai_compatible.py`). Nenhum novo
  contrato de integração é criado.
- **Adapters existentes** (`openai_compatible`, `anthropic`, `ollama`):
  inalterados; a relaxação é exclusivamente na validação de `base_url`
  (detalhe de implementação pertence à Analysis/Implementation Plan).

## 14. Critérios de Aceite

> IDs novos (`AC-HN-###`); mesma ressalva de validador. Cada critério
> referencia ao menos um requisito; testes serão vinculados na etapa
> `traceability` do run.

- **AC-HN-001** — A criação (e a alteração) de um provedor
  `openai_compatible` com `base_url` `http` e host em faixa RFC1918
  (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16) é **aceita** pela validação,
  incluindo o caso do piloto `http://192.168.0.238:8080/v1`; o cadastro é
  concluído com criptografia da chave, masking na resposta e auditoria
  (REQ-HN-001, RN-HN-001, REQ-HN-004).
- **AC-HN-002** — A criação/alteração de um provedor `openai_compatible`
  com `base_url` `http` e host **fora** de IP literal RFC1918 (ex.: hostname
  público **ou hostname que resolva para faixa privada** — QO-HN-002)
  é **rejeitada** com erro adequado — a regra atual de SEC-002 permanece
  integral fora das faixas privadas (REQ-HN-001, RN-HN-001).
- **AC-HN-003** — `http` continua **rejeitado** para o `kind` `anthropic` em
  qualquer faixa de rede; `https` continua aceito para `anthropic`
  (REQ-HN-002).
- **AC-HN-004** — O comportamento de `ollama` é inalterado: `http` aceito,
  `https` aceito, validação de `base_url` idêntica ao estado atual
  (REQ-HN-003).
- **AC-HN-005** — Endpoints metadata/link-local continuam **bloqueados**,
  inclusive quando o `base_url` usa `http`; a blocklist SSRF e a verificação
  do IP resolvido na conexão não sofreram regressão (REQ-HN-004).
- **AC-HN-006** — A `api_key` de um provedor `openai_compatible` cadastrado
  via `http` em rede privada permanece criptografada em repouso, mascarada
  em toda superfície e nunca em texto claro em respostas/logs/erros
  (REQ-HN-004; REQ-AI-007/REQ-AI-008 da spec de cadastro-provedores-ia).

## 15. Impactos

- **`backend/app/features/ai_providers/validation.py`:** a regra de scheme
  por kind (linhas 94-95, `CLOUD_KINDS`) é o ponto de alteração esperado —
  **detalhe técnico pertence à Analysis/Implementation Plan**; aqui
  registramos apenas o fato de que a regra atual está ancorada nesse arquivo.
- **Testes existentes afetados (regressão):**
  `test_validation.py#test_cloud_kinds_require_https` e
  `test_service.py#test_create_cloud_provider_with_http_is_rejected`
  (traceability §5, linha SEC-002) cobrem hoje a regra integral; a nova
  regra exige revisão desses testes mantendo cobertura dos casos que
  permanecem (NFR-MVP-010).
- **Documentação:** o registro do risco aceito (RN-HN-002) deve constar do
  run de entrega e, quando aplicável, do runbook de provedores de IA
  (`runbook-ai-providers.md` da feature anterior — ajuste documental a
  decidir na Analysis, sem reabrir o run terminal para isso). Aviso visual
  na UI admin fica para depois do piloto (QO-HN-005 resolvida — backlog P2).
- **Sem impacto** em dados persistidos, estados, permissões, integrações
  novas ou regras do MVP.

## 16. Alternativas de Produto e Decisões

| Item | Alternativas apresentadas | Decisão do PO | Fonte |
|------|---------------------------|---------------|-------|
| Uso de provider local HTTP (Strata) no piloto | **(A)** TLS no Strata via reverse proxy + CA confiada pelo backend; **(B)** decisão de produto permitindo `http` para `openai_compatible` em rede privada (relaxa SEC-002 para RFC1918); **(C)** manter Ollama no piloto | **B** — escolhida explicitamente pelo PO; A e C **não** escolhidas | Conversa com `tiagoBarbano` (PO), 2026-12-23/24, registrada pelo orquestrador (`sources/decisao-po-allow-http-rede-privada.md`; backlog AI-06) |

## 17. Riscos, Limites e Mitigações Funcionais

- **`api_key` em texto plano na rede privada (risco central da decisão):**
  com `http`, o header `Authorization: Bearer` não é criptografado em
  trânsito. **Aceito pelo PO (opção B)** como limite do piloto, contido por:
  (a) escopo restrito a faixas RFC1918 na rede privada do piloto; (b) ator
  é `ADMIN` do tenant; (c) criptografia em repouso e masking permanecem
  (REQ-HN-004); (d) registro do risco como limite aceito (RN-HN-002).
  Não há mitigação de transporte nesta entrega (opção A descartada).
- **DNS rebinding / hostnames que resolvem para rede privada:** decidido em
  2026-12-24 (QO-HN-001/QO-HN-002) — a checagem da relaxação vale apenas
  para IP literal RFC1918 no `base_url`; hostnames não contam. A ameaça de
  rebinding (hostname que resolve para IP privado) é **aceita para o
  piloto**; a verificação do IP resolvido na conexão (SEC-001(b)/H-1)
  permanece vigente para a blocklist SSRF.
- **Ampliação indevida do escopo:** risco de a relaxação se expandir para
  outras faixas, kinds ou superfícies. Mitigação: RN-HN-001 (faixas
  fechadas), REQ-HN-002/003 (kinds não-alvo inalterados) e questões em
  aberto com responsável explícito.
- **Gatilho de reavaliação (precedente §7.1 item 5 da security assessment):**
  se o piloto sair de rede isolada, receber mais tenants reais ou expuser
  serviços sensíveis na mesma rede, a relaxação deve ser reavaliada
  (decisão futura/PO).
- **Limites:** esta entrega não altera regras do MVP (RN-001..007), não
  reabre runs terminais, não cria aprovação e não decide questões de
  implementação.

## 18. Questões em Aberto

> Nenhuma questão foi decidida silenciosamente nesta specification. Cada
> questão tem responsável e deve ser resolvida antes ou durante o gate de
> specification/análise, conforme indicado.

| Questão | Responsável | Status |
|---------|-------------|--------|
| **QO-HN-001** — DNS rebinding: a checagem de "rede privada" deve ser feita apenas no IP literal/canônico do `base_url` na validação, ou também no IP resolvido via DNS no momento da validação (e/ou na conexão)? Ameaça: validação no cadastro vs resolução posterior (relaciona-se a SEC-001(b), que já verifica o IP resolvido na conexão para a blocklist — mas não para a regra de faixas privadas). **Resolvida em 2026-12-24 (PO): checagem apenas no IP literal do `base_url` na validação; a verificação de IP resolvido na conexão permanece somente para a blocklist SSRF (SEC-001(b)); risco de rebinding aceito para o piloto (rede privada, somente `ADMIN`)** | Product Owner, com avaliação `sdd-security` | `resolvida` |
| **QO-HN-002** — Hostnames que resolvem para rede privada (ex.: `host.docker.internal`, nomes locais de infra) contam como "rede privada" para fins da relaxação, ou a regra vale apenas para IP literal RFC1918? **Resolvida em 2026-12-24 (PO): a regra vale apenas para IP literal RFC1918; hostnames não contam e seguem exigindo `https`** | Product Owner, com avaliação `sdd-security` | `resolvida` |
| **QO-HN-003** — O endpoint de teste de conexão (REQ-AI-009) aplica a mesma regra de scheme? A relaxação cobre também esse ponto ou a restrição permanece lá? **Resolvida em 2026-12-24 (PO): o teste de conexão usa o `base_url` já validado e persistido no cadastro; sem revalidação adicional nessa superfície** | Product Owner | `resolvida` |
| **QO-HN-004** — A regra vale apenas na validação de cadastro/alteração ou também na resolução/uso pelo worker (caminho de produção dos adapters)? Se o cadastro for aceito, o uso subsequente deve revalidar o scheme/faixa? **Resolvida em 2026-12-24 (PO): a regra vale apenas na validação de cadastro/alteração; o worker usa a configuração persistida sem revalidar scheme/faixa (escopo do piloto)** | Product Owner, com Analysis | `resolvida` |
| **QO-HN-005** — Comunicação visual/auditoria: os admins devem ver um aviso de que a chave viaja em HTTP (texto plano) quando o provedor for `openai_compatible` via `http`? Se sim, em quais superfícies (UI, auditoria, runbook)? **Resolvida em 2026-12-24 (PO): por ora, apenas registro do risco aceito no runbook (RN-HN-002); aviso visual na UI fica para depois do piloto (backlog P2)** | Product Owner | `resolvida` |

## 19. Rastreabilidade

> Matriz critério → requisito (semente; a coluna de testes será preenchida na
> etapa `traceability` do run — marcadores `SDD:` no código/testes). IDs com
> sufixo de feature: mesma ressalva de validador da spec
> `cadastro-provedores-ia` §19.

### 19.1 Critérios → Requisitos

| Critério | Requisito | Teste | Status |
|----------|-----------|-------|--------|
| AC-HN-001 | REQ-HN-001, RN-HN-001, REQ-HN-004 | pendente | `pendente` |
| AC-HN-002 | REQ-HN-001, RN-HN-001 | pendente | `pendente` |
| AC-HN-003 | REQ-HN-002 | pendente | `pendente` |
| AC-HN-004 | REQ-HN-003 | pendente | `pendente` |
| AC-HN-005 | REQ-HN-004 | pendente | `pendente` |
| AC-HN-006 | REQ-HN-004, RN-HN-002 | pendente | `pendente` |

### 19.2 Requisitos → Fontes

| Requisito/Regra | Fonte |
|-----------------|-------|
| REQ-HN-001, RN-HN-001 | Decisão do PO (opção B, conversa 2026-12-23/24 — `sources/decisao-po-allow-http-rede-privada.md`); backlog AI-06; relaxação de SEC-002 (security assessment `cadastro-provedores-ia`) |
| REQ-HN-002 | DERIVED da decisão B + SEC-002 (restrição não revogada para `anthropic`) |
| REQ-HN-003 | DERIVED do non-goal "ollama permanece como está" + regra atual (`validation.py`) |
| REQ-HN-004 | DERIVED dos non-goals §3.2 + restrições SEC-001/SEC-004..SEC-010 não tocadas |
| RN-HN-002 | Decisão do PO (risco aceito); SEC-002 (impacto); padrão de registro de risco aceito (§7.1 da security assessment) |
| RN-HN-003 | Regra de processo de runs terminais (backlog); escopo da decisão B |
| QO-HN-001..QO-HN-005 | Lacunas de escopo não decididas na conversa com o PO (§2.2) |

## 20. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-24 | Criação do rascunho a partir da decisão do PO (`tiagoBarbano`) na conversa de 2026-12-23/24 — opção B: permitir `http` para `openai_compatible` em rede privada RFC1918, relaxando SEC-002; verificação factual em `validation.py` e `openai_compatible.py`; referência à spec e ao security assessment de `cadastro-provedores-ia` (run terminal, não reaberto); questões em aberto QO-HN-001..QO-HN-005 registradas com responsável; nenhum gate, aprovação ou alteração de run criada | PRD Writer (agente) |
| 2026-12-24 | Questões em aberto resolvidas pelo PO (`tiagoBarbano`) na conversa: QO-HN-001 checagem apenas no IP literal; QO-HN-002 apenas IP literal RFC1918 (hostnames não contam); QO-HN-003 teste de conexão sem revalidação adicional; QO-HN-004 regra só na validação de cadastro/alteração (worker sem revalidação); QO-HN-005 aviso de UI adiado (runbook por ora). REQ-HN-001, RN-HN-001, AC-HN-002, §9.1, §15 e §17 atualizados; gate `specification` aprovado pelo PO | tiagoBarbano (PO) via conversa, registrado pelo orquestrador |