# Specification — Cadastro de provedores de IA por tenant

> **Domínio:** `product-management`
>
> **Feature:** `cadastro-provedores-ia`
>
> **Status:** rascunho
>
> **Perfil de uso:** to-be
>
> **Run SDD:** `docs/plan/sdd-runs/cadastro-provedores-ia.json`
>
> **Fontes:**
>
> - `discovery-brief.md` (PDRF — Discovery Brief v0.3, 2026-12-22, estado
>   `APPROVED_FOR_DELIVERY`; decisões do Product Owner D1–D15 na seção 9.1,
>   registro da decisão na seção 9.3 e escopo aprovado na seção 10) —
>   **fonte normativa desta specification**;
> - `sources/demanda-cadastro-provedores-ia.md` (texto original do PO,
>   contexto técnico verificado e decisões do questionário de 2026-12-22);
> - `docs/domains/product-management/mvp/specification.md` (baseline aprovada:
>   NFR-MVP-001/002/004/005/007/008/010, RN-002/RN-003, REQ-MVP-010);
> - `docs/domains/product-management/pilar-1-fechar-piloto/specification.md`
>   (precedente de formato e dependência de UI — tela `/admin`, F1 — e
>   runbook F2 em `pilar-1-fechar-piloto/runbook-bootstrap.md`);
> - verificação em código (2026-12-23) de `backend/app/features/ai_gateway/`
>   (`protocols.py`, `service.py`, `providers/ollama.py`, `domain/entities.py`,
>   `errors.py`), `backend/app/workers/readiness_worker.py`,
>   `backend/app/features/readiness/router.py`,
>   `backend/app/config/settings.py`, `backend/app/shared/auth/`,
>   `docker/docker-compose.infra.yml` — usada apenas como ancoragem factual
>   do estado atual, nunca como fonte de requisito.
>
> O status definitivo e a aprovação vivem no run SDD, não neste documento.
> Esta specification **não cria aprovação**: o gate `specification` do run
> aguarda pedido de aprovação humana. Perfil `to-be`: descreve o comportamento
> desejado desta entrega, não uma baseline `as-is`.

---

## 1. Objetivo

Permitir que cada empresa/tenant escolha e gerencie o provedor de modelo de IA
que deseja usar (local Ollama, Claude/Anthropic, OpenAI-compatible — incluindo
Azure OpenAI e gateways compatíveis), com chave de API criptografada e nunca
exposta, seleção única do provedor em uso do tenant, teste de conexão,
medição de uso (tokens/custo) por provedor e UI Admin dedicada — sem depender
de alteração de env var ou redeploy para trocar de provedor (decisões do PO
D1/D4–D14; NFR-MVP-008).

## 2. Contexto

- A configuração de provedores de IA é hoje 100% por env var, global à
  instância (`FLUXIUM_OLLAMA_BASE_URL`, `FLUXIUM_OLLAMA_MODEL`), e existe um
  único adapter concreto (`OllamaProvider`), instanciado diretamente pelo
  readiness-worker (`build_service`) e pelo router de readiness (brief E4–E7,
  verificado em código). Não há forma de um tenant escolher seu próprio
  provedor/modelo.
- A porta `AIProvider` (Protocol, marcada `SDD: NFR-MVP-008`) já existe como
  contrato; a lacuna é o cadastro e a resolução dinâmica por tenant (brief E3).
- O piloto (run `pilar-1-fechar-piloto`) entrega a UI `/admin` com gestão de
  membros (F1); a aba "Provedores de IA" se encaixa nela (brief E11).
- Fonte desta entrega: Discovery Brief v0.3 aprovado pelo Product Owner
  (`tiagoBarbano`) como `APPROVED_FOR_DELIVERY` (brief §9.3), com as decisões
  D1–D15 já tomadas (brief §9.1). **Esta specification não reabre essas
  decisões** — em especial: cadastro por tenant (D1/D11), "Copilot" = padrão
  OpenAI sem integração GitHub Copilot (D4), gestão somente por ADMIN (D5),
  `api_key` obrigatória para todos os kinds (D6), sem fallback/retry
  automático (D7), modelo livre (D8), observabilidade de uso no escopo (D9),
  migração total do worker/router (D10), chave-mestra via env var
  `FLUXIUM_AI_KEYS_SECRET` (D12), "Testar conexão" na 1ª entrega (D13) e seed
  de provedor default no bootstrap (D14).
- Ressalvas herdadas do brief que permanecem para esta entrega: premissa H7
  (estimativa de custo depende de tabela de preços por modelo — ver QO-001),
  validação de H1 (cenário real de uso — QO-005) e avaliação `sdd-security`
  do desenho antes de qualquer código (exigência registrada em D12).

## 3. Escopo

### 3.1 Incluído

- **Cadastro CRUD de provedores de IA, tenant-scoped, restrito a ADMIN:**
  listar, criar, alterar e desativar provedores do próprio tenant
  (REQ-AI-001..REQ-AI-004), com isolamento por tenant (NFR-MVP-001 adaptado).
- **Seleção do provedor em uso do tenant:** seleção única (`is_default`),
  sem fallback/retry automático (REQ-AI-005, RN-AI-001; decisão D7).
- **Adapters por `kind`** — `ollama` (adapter existente reaproveitado),
  `anthropic` (Messages API) e `openai_compatible` (cobre OpenAI, Azure
  OpenAI e gateways compatíveis, incluindo o caso "Copilot" do PO — D4) —
  resolvidos via factory/registry por `kind`, reutilizando o Protocol
  `AIProvider` (REQ-AI-006; NFR-MVP-008).
- **Criptografia de `api_key`** em repouso (reversível), chave-mestra via env
  var `FLUXIUM_AI_KEYS_SECRET` no piloto, fora do banco e do compose
  versionado; rotação documentada em runbook (REQ-AI-007; decisão D12).
- **Masking e não eco da chave** em qualquer superfície de API, log, erro ou
  frontend (REQ-AI-008; NFR-MVP-005).
- **Teste de conexão** na UI Admin ("Testar conexão") — 1ª entrega (REQ-AI-009;
  decisão D13, Should).
- **Observabilidade de uso por provedor** — medição de tokens e estimativa de
  custo (sujeita à premissa H7/QO-001), associada à operação via RN-003 e
  NFR-MVP-007 (REQ-AI-010; decisão D9).
- **Migração total do readiness-worker e do router de readiness** para a
  resolução exclusivamente pelo cadastro; env vars deixam de ser o caminho de
  configuração dos consumidores (REQ-AI-011; decisão D10).
- **Seed automático no bootstrap** de um provedor Ollama local default,
  atrelado ao runbook F2 do run `pilar-1-fechar-piloto` (REQ-AI-012; decisão
  D14 — worker nunca fica sem configuração).
- **Auditoria** dos eventos de criação, alteração, seleção e desativação, no
  padrão de auditoria do F1 (REQ-AI-013; NFR-MVP-002).
- **UI na aba "Provedores de IA" do `/admin`** (gating ADMIN), dependente do
  F1 entregue (REQ-AI-014; decisão D11).

### 3.2 Não incluído

- **Fallback/retry automático entre provedores** — decisão D7 (Won't);
  reavaliar com evidência futura.
- **Allowlist de modelos por provedor** — decisão D8 (Won't); modelo livre.
- **Integração específica com GitHub Copilot** — decisão D4; o adapter
  `openai_compatible` cobre o caso pretendido pelo PO.
- **KMS/Vault e rotação automática de chaves** — evolução futura (decisão
  D12); no piloto a chave-mestra é env var.
- **Billing completo/faturamento** — a medição é de uso (tokens/custo
  estimado), não de cobrança; conter escopo conforme MoSCoW do brief §6.
- **Admin global com fallback via env var** — decisão anterior substituída
  pela migração total (D10) e pelo seed (D14); não há caminho global de
  env var nesta entrega.
- Reabertura ou alteração das specifications `mvp` e
  `pilar-1-fechar-piloto` e de seus artefatos.

## 4. Atores

| Ator | Descrição nesta entrega |
|------|-------------------------|
| Admin | Cadastra e gerencia os provedores de IA do próprio tenant na aba "Provedores de IA" do `/admin` (listar, criar, alterar, escolher em uso, testar conexão, desativar); decisão D5 |
| Operador | Executa o bootstrap documentado (seed do provedor default — D14) e o runbook de rotação da chave-mestra (D12) |
| Equipes dos tenants | Consumem as funções de IA (readiness, propostas) usando o provedor em uso do tenant, sem gerenciar cadastro |
| Product Owner | Direcionamento de produto; decide as questões em aberto desta specification |

Papéis do produto (herdados da specification `mvp` §4): `ADMIN`,
`PRODUCT_MANAGER`, `CONTRIBUTOR`, `VIEWER`. A restrição das operações de
gestão de provedores a `ADMIN` do tenant é decisão explícita do PO (D5,
padrão `require_roles` do F1).

## 5. Pré-condições

- Plataforma do run `mvp` implementada e operante, com isolamento e contrato
  de identidade vigente (`principal.tenant_id`, `require_workspace_scope`,
  `require_roles` — verificados em `backend/app/shared/auth/`).
- F1 do run `pilar-1-fechar-piloto` entregue: tela `/admin` existente com
  gating ADMIN (dependência de UI — brief E11).
- Runbook F2 do run `pilar-1-fechar-piloto` vigente, ao qual o seed do
  provedor default (D14) fica atrelado.
- Env var `FLUXIUM_AI_KEYS_SECRET` definida no ambiente do piloto, fora do
  banco e do compose versionado (D12; precedente dos segredos JWT).
- Avaliação `sdd-security` do desenho executada **antes de qualquer código**
  (exigência registrada em D12; precedente do security-assessment de F1/F2).
- Para adapters cloud (Anthropic/OpenAI-compatible): saída de rede HTTPS do
  ambiente Docker local do piloto — validar antes de comprometer a entrega
  (brief §7 risco 5; QO-004).

## 6. Requisitos Funcionais

> IDs estáveis novos desta entrega (`REQ-AI-###`), seguindo o precedente de
> sufixo de feature do run `pilar-1-fechar-piloto` (`REQ-P1-###`). Os IDs
> `REQ-MVP-###` e `REQ-P1-###` permanecem válidos e são referenciados, não
> renumerados. Observação do kit (mesmo precedente do pilar-1 §6): o
> validador `validate_specification.py` reconhece apenas IDs `REQ-\d{3}`;
> este projeto adota IDs com sufixo de feature, com verificação manual na
> etapa `traceability`.

### Cadastro e gestão (tenant-scoped, ADMIN)

- **REQ-AI-001** — Listagem de provedores: o sistema deve permitir que um
  `ADMIN` liste os provedores de IA cadastrados do próprio tenant, com nome,
  `kind` (`ollama|anthropic|openai_compatible`), modelo, situação
  (ativo/inativo) e indicador do provedor em uso, apenas do próprio tenant
  (isolamento de NFR-MVP-001 adaptado ao escopo tenant — decisão D11). A
  chave de API nunca é retornada em texto claro (REQ-AI-008).
  **Origem:** brief §6 alternativa A e §10; decisões D1/D5/D11.
  **Classificação:** EXPLICIT.

- **REQ-AI-002** — Criação de provedor: o sistema deve permitir que um
  `ADMIN` cadastre um provedor de IA do próprio tenant com: nome, `kind`
  (`ollama`, `anthropic` ou `openai_compatible` — decisão D2), `base_url`,
  modelo (livre, sem allowlist — decisão D8), chave de API (obrigatória para
  **todos** os kinds, incluindo Ollama — decisão D6) e situação inicial. A
  chave é criptografada em repouso (REQ-AI-007) e nunca chega ao frontend em
  texto claro (NFR-MVP-005). A criação é auditada (REQ-AI-013).
  **Origem:** brief §6 alternativa A e §10; decisões D2/D5/D6/D8.
  **Classificação:** EXPLICIT.

- **REQ-AI-003** — Alteração de provedor: o sistema deve permitir que um
  `ADMIN` altere a configuração de um provedor do próprio tenant (nome,
  `base_url`, modelo, chave de API, situação ativo/inativa); a alteração é
  auditada (REQ-AI-013) e passa a valer para as operações de IA subsequentes.
  **Origem:** brief §7 (auditoria de "criação/alteração/desativação") e
  §6 alternativa A ("escolher em uso, testar conexão e desativar"); decisão
  D11 (gestão pelo ADMIN). **Classificação:** EXPLICIT (auditoria de
  alteração) + DERIVED (edição completa da configuração como parte da gestão
  pelo ADMIN).

- **REQ-AI-004** — Desativação de provedor: o sistema deve permitir que um
  `ADMIN` desative um provedor do próprio tenant. A desativação não exclui o
  provedor fisicamente (consistente com o princípio de arquivamento da `mvp`
  §18.1.5); histórico e auditoria são preservados. Um provedor inativo não
  pode ser o provedor em uso para novas operações de IA: o tenant precisa
  selecionar outro provedor ativo (ver RN-AI-004).
  **Origem:** brief §6 alternativa A ("desativar"); §10. Efeitos (sem
  exclusão física, preservação de histórico, indisponibilidade para novas
  operações): DERIVED do princípio de arquivamento (`mvp` §18.1.5) e da
  seleção única de provedor em uso (D7). **Classificação:** EXPLICIT
  (desativação) + DERIVED (efeitos).

### Seleção do provedor em uso

- **REQ-AI-005** — Seleção do provedor em uso: o sistema deve permitir que um
  `ADMIN` selecione um dos provedores ativos do próprio tenant como o
  provedor em uso (seleção **única** por tenant); a seleção é auditada
  (REQ-AI-013). Não há fallback nem retry automático entre provedores — se o
  provedor em uso falhar, a operação segue o tratamento de falha existente
  (NFR-MVP-004) e a operação manual permanece disponível (REQ-MVP-010).
  **Origem:** brief §6 alternativa A e §10; decisão D7 (seleção única, sem
  fallback/retry). **Classificação:** EXPLICIT.

### Adapters e resolução

- **REQ-AI-006** — Adapters por `kind` com factory/registry: o sistema deve
  resolver o provedor de IA de um tenant a partir exclusivamente do cadastro,
  construindo o adapter correspondente ao `kind` do provedor selecionado —
  `ollama` (adapter existente, reaproveitado), `anthropic` (Messages API) e
  `openai_compatible` (cobre OpenAI, Azure OpenAI e gateways compatíveis,
  incluindo o caso "Copilot" do PO — decisão D4) — reutilizando o Protocol
  `AIProvider` como contrato (NFR-MVP-008: troca de provider sem alterar
  regras do domínio). Os adapters novos preservam o tratamento de timeout e
  falha existente (NFR-MVP-004).
  **Origem:** brief §6 alternativa A e §7; decisões D2/D4. **Classificação:** EXPLICIT.

- **REQ-AI-007** — Criptografia da chave de API: a `api_key` de todo provedor
  deve ser criptografada **em repouso de forma reversível** (não hash), com
  chave-mestra de criptografia fornecida via env var
  `FLUXIUM_AI_KEYS_SECRET` no piloto (decisão D12), fora do banco de dados e
  do compose versionado. A rotação da chave-mestra deve ser documentada em
  runbook (D12). Avaliação `sdd-security` do desenho é pré-requisito de
  implementação (D12; `sdd/docs/security-process.md` §6).
  **Origem:** brief §7 (segurança) e §9.1 (D12); premissa H4.
  **Classificação:** EXPLICIT.

- **REQ-AI-008** — Masking e não eco da chave: as superfícies de API do
  cadastro jamais devem retornar a `api_key` em texto claro; a chave é
  exibida mascarada (ex.: `sk-***`). A chave não deve aparecer em logs,
  mensagens de erro — incluindo os erros do teste de conexão — nem em
  qualquer resposta enviada ao frontend (NFR-MVP-005).
  **Origem:** brief §7 (segurança: "masking tipo `sk-***`", "não ecoar a
  chave em mensagens de erro") e §10; NFR-MVP-005. **Classificação:** EXPLICIT.

- **REQ-AI-009** — Teste de conexão: o sistema deve permitir que um `ADMIN`
  execute um teste de conexão com um provedor cadastrado a partir da UI Admin
  ("Testar conexão" — decisão D13, entra na 1ª entrega), informando sucesso
  ou falha da conexão (incluindo indisponibilidade e falha de autenticação),
  sem vazar a credencial em logs ou mensagens de erro (REQ-AI-008). O teste
  não altera o estado do provedor nem do provedor em uso.
  **Origem:** brief §9.1 (D13) e §10. **Classificação:** EXPLICIT.

### Observabilidade de uso

- **REQ-AI-010** — Observabilidade de uso por provedor: o sistema deve
  registrar o uso das operações de IA por provedor — contagem de tokens
  (origem dos dados varia por kind: Ollama retorna contagens em
  `/api/generate`; OpenAI/Anthropic retornam `usage` — premissa H7) — e,
  havendo preço do modelo na tabela de preços, estimativa de custo. O uso
  deve ser associável à operação via `provider`/`model` resolvidos (RN-003)
  e CorrelationId (NFR-MVP-007). Sem preço conhecido para o modelo, exibir
  tokens e indicar custo indisponível explicitamente (RN-AI-006; política da
  tabela de preços — QO-001).
  **Origem:** brief §5 (H7), §7 (observabilidade) e §9.1 (D9); §10.
  **Classificação:** EXPLICIT (medição de tokens) + DERIVED (comportamento
  para modelos sem preço — RN-002 da `mvp`: não esconder informação ausente
  nem inventar dados).

### Migração e bootstrap

- **REQ-AI-011** — Migração total do readiness-worker e do router de
  readiness: as operações de IA assíncrona (worker) e síncrona (router) devem
  resolver o provedor **exclusivamente pelo cadastro** do tenant do job/requisição;
  a configuração por env var (`FLUXIUM_OLLAMA_BASE_URL`,
  `FLUXIUM_OLLAMA_MODEL`) deixa de ser o caminho de configuração dos
  consumidores (decisão D10). A resolução deve propagar `provider`/`model`
  resolvidos em toda operação de IA (RN-003 da `mvp`). A compatibilidade com
  jobs em andamento na transição é uma questão em aberto (QO-003).
  **Origem:** brief §7 (impacto no readiness-worker e consumidores) e §9.1
  (D10); RN-003. **Classificação:** EXPLICIT.

- **REQ-AI-012** — Seed do provedor default no bootstrap: o bootstrap da
  aplicação deve semeiar automaticamente um provedor **Ollama local** como
  provedor default do tenant, de forma que o worker nunca processe jobs sem
  configuração (decisão D14). O procedimento fica atrelado ao runbook F2 do
  run `pilar-1-fechar-piloto` (que já documenta o seed do primeiro admin),
  não criando um segundo processo manual de seed.
  **Origem:** brief §7 (consequência 1 da migração total), §9.1 (D14) e §10.
  **Classificação:** EXPLICIT.

### Auditoria e UI

- **REQ-AI-013** — Auditoria dos eventos de gestão: criação, alteração,
  seleção como provedor em uso e desativação de provedores devem gerar
  eventos de auditoria (NFR-MVP-002), reutilizando o serviço de auditoria
  existente no padrão do F1 do run `pilar-1-fechar-piloto`.
  **Origem:** brief §7 (auditoria) e §10; NFR-MVP-002. **Classificação:** EXPLICIT.

- **REQ-AI-014** — UI "Provedores de IA" no `/admin`: a tela de
  administração existente (F1) deve passar a incluir a aba "Provedores de IA"
  com gating `ADMIN` (decisão D5), oferecendo: listar, criar, escolher em
  uso, testar conexão e desativar (brief §6 alternativa A). Por ser cadastro
  **por tenant** (decisão D11), a aba exibe os provedores do tenant
  independentemente do workspace selecionado na UI — comportamento a
  confirmar explicitamente com o PO (ressalva do Reviewer do brief, seção 8;
  QO-002). A chave de API não chega ao frontend (NFR-MVP-005); a exibição
  usa masking (REQ-AI-008).
  **Origem:** brief §6 alternativa A, §8 (ressalva 2 do Reviewer), §9.1
  (D5/D11) e §10. **Classificação:** EXPLICIT (escopo da aba) + DERIVED
  (comportamento tenant-scoped independente de workspace — a confirmar em
  QO-002).

## 7. Requisitos Não Funcionais

> Os NFRs `NFR-MVP-001..010` da specification `mvp` §7 permanecem válidos e
> são referenciados, não renumerados. Aplicações relevantes:

- **NFR-MVP-001** (isolamento de dados): aplica-se ao cadastro de provedores
  no escopo **tenant** (decisão D11) — dados de um tenant nunca são visíveis
  ou acessíveis por outro; testes de acesso cruzado no padrão de
  AC-MVP-001.
- **NFR-MVP-002** (alterações auditáveis): base do REQ-AI-013.
- **NFR-MVP-004** (timeout/estado/tratamento de falha em operações de IA):
  aplica-se aos adapters novos (Anthropic/OpenAI-compatible), que podem
  latenciar mais que o Ollama local (brief §7 risco 6).
- **NFR-MVP-005** (segredos nunca chegam ao frontend): base do REQ-AI-008.
- **NFR-MVP-007** (CorrelationId/TraceId): aplica-se às novas operações e à
  associação do uso por provedor à operação (REQ-AI-010).
- **NFR-MVP-008** (troca de provider sem alterar regras do domínio): base do
  REQ-AI-006 — o cadastro é a continuação natural da porta `AIProvider`.
- **NFR-MVP-010** (testes cobrindo regras, erros, isolamento e fluxos
  críticos): aplica-se a toda a entrega, incluindo testes de autorização
  (ADMIN × demais papéis) e isolamento entre tenants.

NFRs novos desta entrega (IDs com sufixo de feature; mesma ressalva de
validador do pilar-1 §6):

- **NFR-AI-001** (criptografia de credenciais em repouso): toda `api_key`
  cadastrada é criptografada de forma reversível em repouso, com chave-mestra
  fora do banco e do repositório versionado (decisão D12).
- **NFR-AI-002** (masking de credenciais): a `api_key` é exposta somente de
  forma mascarada em qualquer superfície (API, UI, logs, erros), jamais em
  texto claro (NFR-MVP-005 ampliado para logs e erros).

## 8. Regras de Negócio

> As regras `RN-001..007` da specification `mvp` §8 permanecem válidas e são
> referenciadas, não renumeradas. Em especial: **RN-002** (a IA não inventa
> dados nem esconde informação ausente — base da RN-AI-006), **RN-003** (toda
> operação de IA preserva `provider`/`model` etc. — base da RN-AI-005).
> Regras novas desta entrega:

- **RN-AI-001** — Cada tenant possui **um único** provedor de IA em uso
  (seleção única); não existe fallback nem retry automático entre provedores
  cadastrados. Falha do provedor em uso segue o tratamento de falha existente
  (NFR-MVP-004), sem transição automática para outro provedor.
  **Origem:** decisão D7 (PO, 2026-12-22). **Classificação:** EXPLICIT.
- **RN-AI-002** — A `api_key` é **obrigatória para todos os kinds**,
  incluindo Ollama local (decisão D6). Como Ollama local normalmente não
  exige chave, a validação deve prever mitigação de formato mínimo ou
  placeholder reconhecido, **sem reverter a decisão do PO** (brief §7 risco 3;
  detalhamento do formato mínimo na Analysis/Implementation Plan).
  **Origem:** decisão D6; observação/risco registrado no brief §7.
  **Classificação:** EXPLICIT.
- **RN-AI-003** — O modelo de cada provedor é **livre** (campo de texto); não
  há allowlist de modelos por provedor nem por tenant.
  **Origem:** decisão D8 (PO, 2026-12-22). **Classificação:** EXPLICIT.
- **RN-AI-004** — Apenas operações sobre provedores **ativos** podem compor o
  provedor em uso ou ser selecionadas como em uso; desativar o provedor em
  uso exige que o tenant selecione outro provedor ativo para novas operações
  de IA (até lá, as operações de IA falham com tratamento adequado —
  NFR-MVP-004 — e a operação manual permanece disponível, REQ-MVP-010).
  **Origem:** DERIVED da combinação de D7 (seleção única), do princípio de
  arquivamento (`mvp` §18.1.5) e de REQ-MVP-010. **Classificação:** DERIVED.
- **RN-AI-005** — Toda operação de IA resolvida pelo cadastro preserva e
  propaga o `provider` e o `model` **resolvidos** no registro da operação
  (RN-003 da `mvp`), inclusive nos assessments e propostas existentes.
  **Origem:** brief §7 ("preservar RN-003") e E10. **Classificação:** EXPLICIT
  (herança de RN-003, aplicada ao caminho novo).
- **RN-AI-006** — O custo estimado é apresentado **somente** quando houver
  preço do modelo na tabela de preços; sem preço conhecido, o sistema exibe
  os tokens medidos e indica explicitamente que o custo não está disponível —
  nunca estima custo com dados inventados.
  **Origem:** DERIVED de RN-002 (`mvp`: não esconder informação ausente; não
  inventar dados) + premissa H7 do brief; política completa da tabela de
  preços — QO-001. **Classificação:** DERIVED.
- **RN-AI-007** — A desativação de um provedor não o exclui fisicamente:
  histórico e auditoria são preservados, coerente com o princípio de
  arquivamento da `mvp` §18.1.5.
  **Origem:** DERIVED de `mvp` §18.1.5 (precedente de desativação de membro
  no pilar-1, REQ-P1-004). **Classificação:** DERIVED.

## 9. Fluxos

### 9.1 Fluxo principal — cadastro e uso de provedor pelo ADMIN

1. O bootstrap semeia automaticamente um provedor Ollama local default
   (REQ-AI-012), atrelado ao runbook F2.
2. `ADMIN` acessa a aba "Provedores de IA" do `/admin` (REQ-AI-014) e lista os
   provedores do tenant (REQ-AI-001).
3. `ADMIN` cria um novo provedor com `kind`, `base_url`, modelo e chave de
   API (REQ-AI-002); a chave é criptografada (REQ-AI-007) e mascarada na
   resposta (REQ-AI-008).
4. `ADMIN` executa "Testar conexão" (REQ-AI-009) e, em caso de sucesso,
   seleciona o provedor como o em uso do tenant (REQ-AI-005).
5. As operações de IA (readiness assíncrono e síncrono) resolvem o provedor
   exclusivamente pelo cadastro (REQ-AI-006/REQ-AI-011) e propagam
   `provider`/`model` resolvidos (RN-AI-005).
6. O uso por provedor (tokens/custo estimado) é medido e associável à
   operação (REQ-AI-010).
7. Todas as operações de gestão são auditadas (REQ-AI-013) e restritas ao
   tenant autorizado (NFR-MVP-001, RN-AI-004).

### 9.2 Fluxo alternativo — troca de provedor

1. `ADMIN` cadastra e testa o novo provedor (REQ-AI-002/REQ-AI-009).
2. `ADMIN` seleciona o novo provedor como em uso (REQ-AI-005); a seleção é
   auditada (REQ-AI-013).
3. As operações subsequentes usam o novo provedor; nenhuma transição
   automática entre provedores ocorre (RN-AI-001).

### 9.3 Fluxo alternativo — desativação do provedor em uso

1. `ADMIN` desativa o provedor em uso (REQ-AI-004); o evento é auditado.
2. O tenant não possui provedor ativo em uso: novas operações de IA seguem o
   tratamento de falha existente (NFR-MVP-004) e a operação manual permanece
   disponível (REQ-MVP-010) até que um novo provedor seja selecionado
   (RN-AI-004).
3. O provedor desativado permanece consultável com histórico preservado
   (RN-AI-007).

### 9.4 Fluxos de erro

- **Acesso não autorizado:** papéis diferentes de `ADMIN` do tenant não
  acessam as operações de gestão (UI e API); a tentativa é rejeitada sem
  revelar dados de outros tenants (padrão de AC-MVP-001/RN-AI-004).
- **Tentativa cross-tenant:** tratamento conforme NFR-MVP-001 (erro de
  autorização ou recurso inexistente), no padrão estabelecido do backend.
- **Falha no teste de conexão:** o sistema informa sucesso/falha com motivo
  adequado (indisponibilidade, autenticação), sem vazar a credencial em logs
  ou mensagens (REQ-AI-008/REQ-AI-009).
- **Falha do provedor em uso em operação de IA:** sem fallback/retry entre
  provedores (RN-AI-001); aplica-se NFR-MVP-004 e REQ-MVP-010 (operação
  manual).
- **Chave-mestra ausente/inválida:** o sistema não deve expor nem gravar
  chaves sem criptografia; o comportamento de degradação (falha visível na
  gestão) deve ser confirmado na Evaluation `sdd-security` e no
  Implementation Plan (QO associada a D12 — risco 9 do brief §7).

## 10. Dados

Modelo conceitual (sem schema físico; detalhes na Analysis/Implementation
Plan):

- **Provedor de IA** (novo): nome, `kind` (`ollama|anthropic|
  openai_compatible`), `base_url`, modelo (livre), `api_key` (criptografada
  em repouso, NFR-AI-001), situação (ativo/inativo), indicador de provedor em
  uso (único por tenant), tenant, datas de criação e da última alteração,
  autor da alteração (via auditoria).
- **Tabela de preços por modelo** (premissa H7): referência de preço por
  modelo para estimativa de custo; política de atualização e comportamento
  para modelos sem preço — QO-001.
- **Registro de uso de IA** (novo): tokens por operação e estimativa de custo
  (quando houver preço), por provedor/modelo, associável à operação via
  `provider`/`model` (RN-003) e CorrelationId (NFR-MVP-007).
- **Evento de auditoria** (existente): passa a cobrir criação, alteração,
  seleção e desativação de provedores.
- **Assessments/propostas** (existentes): continuam preservando
  `provider`/`model` resolvidos (RN-003); nenhum campo é removido.

## 11. Estados

- **Provedor de IA** (nova dimensão de estado):
  - `ATIVO` — provedor disponível para seleção e uso;
  - `DESATIVADO` — provedor sem uso para novas operações; dados/histórico
    preservados (RN-AI-007); sem remoção física.
  Transição: `ATIVO -> DESATIVADO` (REQ-AI-004); reativação via alteração de
  configuração (REQ-AI-003).
- **Provedor em uso do tenant** (dimensão derivada): exatamente zero ou um
  provedor `ATIVO` marcado como em uso (seleção única — RN-AI-001); a
  transição de "em uso" é uma seleção explícita do `ADMIN` (REQ-AI-005), sem
  transição automática (RN-AI-001).
- Estados das entidades existentes (Opportunity, Proposta AI etc.) não são
  alterados por esta entrega.

## 12. Permissões

| Ação | Papel | Observação |
|------|-------|------------|
| Listar provedores do tenant | `ADMIN` | Decisão D5 (padrão `require_roles` do F1) |
| Criar provedor | `ADMIN` | Idem; `api_key` obrigatória (D6); chave nunca em texto claro (NFR-MVP-005) |
| Alterar configuração de provedor | `ADMIN` | Idem; operação auditada (REQ-AI-013) |
| Selecionar provedor em uso | `ADMIN` | Idem; seleção única por tenant (RN-AI-001) |
| Testar conexão | `ADMIN` | Decisão D13; sem vazar credencial (REQ-AI-008) |
| Desativar provedor | `ADMIN` | Idem; sem exclusão física (RN-AI-007) |
| Consumir funções de IA com o provedor em uso | Papéis com acesso às funções (readiness, propostas) | Sem gestão de cadastro; uso propagado por RN-003/RN-AI-005 |

Papéis `PRODUCT_MANAGER`, `CONTRIBUTOR` e `VIEWER` não recebem operações de
gestão de provedores (decisão D5). Não há operação de admin global sobre o
cadastro nesta entrega (a decisão anterior de fallback global via env var foi
substituída por D10/D14).

## 13. Integrações

- **Adapters de provedores de IA:** `ollama` (adapter existente, reaproveitado
  via factory/registry), `anthropic` (Messages API) e `openai_compatible`
  (OpenAI, Azure OpenAI e gateways compatíveis) — decisão D2/D4. Recomendação
  do brief (não é decisão): implementar sobre a mesma base HTTP do
  `OllamaProvider` (`httpx`) para evitar novas dependências de SDK; se um SDK
  for preferido, submeter a `sdd-vulnerability` antes do uso (`sdd/docs/security-process.md`
  §2). A escolha técnica pertence à Analysis/Implementation Plan.
- **Rede no piloto:** adapters cloud exigem saída HTTPS do ambiente Docker
  local — confirmar viabilidade operacional antes de comprometer Claude/
  OpenAI ao piloto (brief §7 risco 5; QO-004).
- **Segredos:** chaves de API **não** entram em `docker-compose.infra.yml`
  como env por provider; apenas a chave-mestra `FLUXIUM_AI_KEYS_SECRET`
  permanece como env, fora do banco e do compose versionado (decisão D12;
  precedente dos segredos JWT). As env vars de Ollama
  (`FLUXIUM_OLLAMA_BASE_URL`/`FLUXIUM_OLLAMA_MODEL`) deixam de ser o caminho
  de configuração dos consumidores (D10); seu papel residual alimenta o seed
  do provedor default no bootstrap (D14).
- **Serviço de auditoria existente:** reutilizado (REQ-AI-013), sem
  infraestrutura nova de auditoria.
- **UI `/admin`:** aba nova na tela existente do F1 (REQ-AI-014); nenhuma
  infraestrutura frontend nova além da aba.

## 14. Critérios de Aceite

> IDs estáveis novos (`AC-AI-###`), mesma ressalva de validador do pilar-1.
> Cada critério referencia ao menos um requisito; testes serão vinculados na
> etapa `traceability` do run.

- **AC-AI-001** — `ADMIN` lista os provedores do próprio tenant com nome,
  `kind`, modelo, situação e indicador de em uso; provedores de outros
  tenants não são listados nem acessíveis; a listagem nunca expõe a chave em
  texto claro (REQ-AI-001, REQ-AI-008, NFR-MVP-001).
- **AC-AI-002** — Papéis diferentes de `ADMIN` não acessam as operações de
  gestão de provedores (UI e API); a tentativa é rejeitada sem revelar dados
  de outros tenants (REQ-AI-001..REQ-AI-004, RN-AI-004).
- **AC-AI-003** — A criação de um provedor com `kind` válido, `base_url`,
  modelo livre e `api_key` é concluída; o provedor aparece na listagem com os
  dados corretos; `kind` inválido, nome duplicado dentro do tenant ou
  `api_key` ausente são rejeitados com erro adequado; a chave é armazenada
  criptografada e nunca retornada em texto claro (REQ-AI-002, REQ-AI-007,
  RN-AI-002, RN-AI-003).
- **AC-AI-004** — A alteração de configuração de um provedor é concluída, é
  auditada e passa a valer para as operações de IA subsequentes
  (REQ-AI-003, REQ-AI-013).
- **AC-AI-005** — A desativação de um provedor o torna indisponível para
  novas operações sem exclusão física; histórico e auditoria são preservados;
  desativar o provedor em uso segue RN-AI-004 (REQ-AI-004, RN-AI-007).
- **AC-AI-006** — A seleção de um provedor ativo como em uso é concluída e
  auditada; apenas um provedor fica em uso por tenant; não há transição
  automática para outro provedor em caso de falha do em uso (REQ-AI-005,
  RN-AI-001).
- **AC-AI-007** — Cada `kind` (`ollama`, `anthropic`, `openai_compatible`)
  resolve para o adapter correspondente a partir do cadastro; o contrato
  `AIProvider` é mantido (troca de provider sem alterar regras do domínio);
  o `provider`/`model` resolvidos são propagados na operação (REQ-AI-006,
  RN-AI-005, NFR-MVP-008).
- **AC-AI-008** — A `api_key` de todo provedor, inclusive Ollama, é
  obrigatória; o formato mínimo/placeholder reconhecido é aceito sem reverter
  a decisão do PO; a chave é criptografada em repouso com chave-mestra via
  env `FLUXIUM_AI_KEYS_SECRET`, fora do banco e do compose versionado; a
  rotação está documentada em runbook (REQ-AI-007, RN-AI-002, NFR-AI-001,
  D12).
- **AC-AI-009** — Nenhuma resposta de API, log ou mensagem de erro (incluindo
  erros do teste de conexão) contém a chave em texto claro; a exibição é
  mascarada (REQ-AI-008, NFR-MVP-005, NFR-AI-002).
- **AC-AI-010** — O "Testar conexão" na UI Admin informa sucesso/falha com
  motivo adequado (indisponibilidade, autenticação), sem alterar o estado do
  provedor nem do provedor em uso, e sem vazar credencial (REQ-AI-009).
- **AC-AI-011** — O uso de cada operação de IA é registrado por
  provedor/modelo com contagem de tokens; havendo preço na tabela, o custo
  estimado é apresentado; sem preço, tokens são exibidos e o custo é marcado
  como indisponível (nunca estimado com dados inventados); o uso é
  associável à operação (REQ-AI-010, RN-AI-006, NFR-MVP-007).
- **AC-AI-012** — O readiness-worker e o router de readiness resolvem o
  provedor exclusivamente pelo cadastro do tenant; nenhuma das duas superfícies
  lê mais env var como caminho de configuração; a migração preserva o
  comportamento do caminho atual para o tenant com o provedor default
  semeado (REQ-AI-011, D10).
- **AC-AI-013** — O bootstrap semeia automaticamente um provedor Ollama local
  default; após o bootstrap, o worker nunca processa jobs sem configuração; o
  procedimento está atrelado ao runbook F2 do run `pilar-1-fechar-piloto`
  (REQ-AI-012, D14).
- **AC-AI-014** — Criação, alteração, seleção e desativação de provedores
  geram eventos de auditoria consultáveis no padrão do F1 (REQ-AI-013,
  NFR-MVP-002).
- **AC-AI-015** — A aba "Provedores de IA" existe no `/admin` com gating
  `ADMIN` e oferece listar, criar, escolher em uso, testar conexão e
  desativar; a chave nunca chega ao frontend; a aba exibe os provedores do
  tenant (comportamento tenant-scoped independente de workspace a confirmar em
  QO-002) (REQ-AI-014, D5/D11, NFR-MVP-005).

## 15. Impactos

### 15.1 Funcionalidades e superfícies afetadas

- **`ai_gateway` (backend):** `AIGatewayService` passa de provedor único por
  injeção de construtor para resolução por tenant via cadastro (REQ-AI-011);
  factory/registry por `kind` (REQ-AI-006); adapters Anthropic e
  OpenAI-compatible novos; Ollama reaproveitado.
- **`readiness_worker` e `readiness/router` (backend):** deixam de instanciar
  `OllamaProvider` diretamente e passam a resolver pelo cadastro (REQ-AI-011)
  — ver compatibilidade 15.2.
- **Identidade/autorização:** novas operações tenant-scoped com gating ADMIN
  (`require_roles`, padrão F1); sem alteração de claims (extensão aditiva,
  mesmo princípio do REQ-P1-005).
- **UI `/admin`:** nova aba "Provedores de IA" (aditiva).
- **Operação:** runbook de rotação da chave-mestra (D12) e vínculo do seed ao
  runbook F2 (D14); env `FLUXIUM_AI_KEYS_SECRET` nova no ambiente.
- **Docker compose:** `FLUXIUM_AI_KEYS_SECRET` adicionado como env (fora do
  compose versionado); env vars de Ollama mantidas apenas para alimentar o
  seed (D14).

### 15.2 Compatibilidade — migração total do readiness (REQ-AI-011)

- **Comportamento anterior:** `build_service` (worker) e o router de readiness
  instanciam `OllamaProvider` diretamente com `FLUXIUM_OLLAMA_BASE_URL`/
  `FLUXIUM_OLLAMA_MODEL` (verificado em código — brief E6).
- **Novo comportamento:** as duas superfícies resolvem o provedor
  exclusivamente pelo cadastro do tenant; a env var deixa de ser o caminho de
  configuração (decisão D10).
- **Impacto:** sem o seed do provedor default (REQ-AI-012/D14), os jobs
  falhariam — risco mitigado pela decisão do PO (seed automático no
  bootstrap). Jobs em andamento na transição e a compatibilidade de jobs já
  enfileirados são questão em aberto (QO-003). A suíte de regressão do
  caminho assíncrono existente deve ser preservada (NFR-MVP-010).

## 16. Alternativas de Produto e Decisões

Decisões registradas com o Product Owner (`tiagoBarbano`), 2026-12-22
(brief §9.1, D4–D15; aprovação do brief em §9.3 — `APPROVED_FOR_DELIVERY`);
esta specification apenas as consolida:

| Item | Alternativas consideradas | Decisão do PO | Fonte |
|------|---------------------------|---------------|-------|
| Escopo do cadastro | Global (instância) vs por tenant | **Por tenant** (D1); granularidade confirmada por tenant, não workspace (D11) | brief §9.1 |
| "Copilot" (texto original do PO) | Integração GitHub Copilot vs padrão OpenAI | **"É o padrão do OpenAI"** — `openai_compatible` cobre; sem integração GitHub Copilot | D4 |
| Adapters na 1ª entrega | Mínimo vs ampliado | **Ollama + Anthropic + OpenAI-compatible** (D2) | brief §9.1 |
| Permissões | ADMIN global vs ADMIN do tenant vs papéis inferiores | **Somente ADMIN do tenant** (D5, padrão F1) | brief §9.1 |
| `api_key` obrigatória | Opcional vs obrigatória | **Obrigatória para todos os kinds, incluindo Ollama** (D6); mitigação de formato/placeholder registrada como risco | brief §9.1 |
| Fallback entre provedores | Fallback/retry automático vs seleção única | **Sem fallback/retry; seleção única** (D7) | brief §9.1 |
| Modelos | Allowlist vs livre | **Modelo livre** (D8) | brief §9.1 |
| Observabilidade de uso | Fora vs no escopo | **Entra no escopo** — tokens/custo (D9); custo depende de tabela de preços (H7/QO-001) | brief §9.1 |
| Migração do worker | Imediata vs convivência com env var | **Migração total**; env var deixa de ser o caminho (D10) — substitui o fallback env de D1 | brief §9.1 |
| Chave-mestra | KMS/Vault vs env var | **Env var `FLUXIUM_AI_KEYS_SECRET` no piloto** (D12); `sdd-security` antes do código; rotação em runbook; KMS/rotação automática = evolução futura | brief §9.1 |
| Teste de conexão | Fora vs 1ª entrega | **Entra na 1ª entrega** (D13, Should) | brief §9.1 |
| Seed do provedor default | Manual vs automático | **Seed automático no bootstrap** (Ollama local default), atrelado ao runbook F2 (D14) | brief §9.1 |
| Solução | A (cadastro tenant-scoped) vs B (env var) vs C (gateway externo) vs D (híbrido mínimo) | **A** — direção definida pelo PO; B/C/D descartadas (brief §6) | brief §6 |

## 17. Riscos, Limites e Mitigações Funcionais

- **Credenciais** (risco 1 do brief §7): vazamento de chave em API, logs,
  frontend ou backups do banco. Mitigações confirmadas: criptografia em
  repouso (REQ-AI-007/NFR-AI-001), masking (REQ-AI-008/NFR-AI-002), auditoria
  (REQ-AI-013) e avaliação `sdd-security` antes do código (D12).
- **Chave-mestra via env var** (risco 9): `FLUXIUM_AI_KEYS_SECRET` concentrada
  em env é aceitável para o piloto (precedente dos segredos JWT), mas
  concentra risco se vazar. Mitigações: fora do banco e do compose
  versionado, avaliação `sdd-security` pré-código, rotação documentada em
  runbook (D12); KMS/Vault e rotação automática ficam para evolução futura.
- **Migração total sem fallback env** (risco 2): worker/router param de usar
  env var; sem configuração, jobs falhariam. Mitigação confirmada: seed
  automático de Ollama local default no bootstrap (D14) + suíte de regressão
  do caminho assíncrono (NFR-MVP-010). Questão residual: jobs em andamento na
  transição (QO-003).
- **`api_key` obrigatória para Ollama local** (risco 3): decisão do PO, mas
  tecnicamente questionável (Ollama normalmente não exige chave). Não
  reverter; mitigar com validação de formato mínimo ou placeholder (RN-AI-002).
- **Dependências novas** (risco 4): SDKs de Anthropic/OpenAI introduzem
  cadeia de suprimentos. Mitigação recomendada pelo brief (não é decisão):
  preferir `httpx` (mesma base do `OllamaProvider`) ou submeter a
  `sdd-vulnerability`.
- **Rede no piloto** (risco 5): adapters cloud exigem saída HTTPS do Docker
  local; confirmar viabilidade antes de comprometer Claude/OpenAI ao piloto
  (QO-004).
- **Timeouts/custo de inferência** (risco 6): chamadas externas podem
  latenciar mais que Ollama local; NFR-MVP-004 existente deve ser preservada
  nos adapters novos (REQ-AI-006).
- **Premissa H7 / tabela de preços** (risco 7): a estimativa de custo depende
  de tabela de preços por modelo mantida manualmente; risco de custo incorreto
  se desatualizada; registrar como premissa e definir política (QO-001) antes
  de comprometer valor de custo.
- **Escopo** (risco 8): crescer para billing completo/allowlist/failover.
  Mitigação: MoSCoW do brief §6 (allowlist e failover já decididos como Won't
  em D7/D8) e limites explícitos desta specification.
- **Validação de usuário (H1):** nenhum tenant real além do piloto validou o
  cenário de negócio; o piloto próprio é o experimento de validação (QO-005).
- **Limites:** esta entrega não altera regras de negócio do MVP (RN-001..007
  permanecem; RN-002/RN-003 são aplicadas, não reescritas), não reabre os
  runs `mvp` nem `pilar-1-fechar-piloto` e não cria aprovação.

## 18. Questões em Aberto

| Questão | Responsável | Status |
|---------|-------------|--------|
| **QO-001** — Premissa H7 (observabilidade de custo, D9): (a) origem dos dados de uso por kind (Ollama retorna contagens em `/api/generate`; OpenAI/Anthropic retornam `usage` — mapear por adapter); (b) política da tabela de preços por modelo (atualização, modelos sem preço conhecido — comportamento provisório registrado em RN-AI-006: exibir tokens e indicar custo indisponível); (c) se o piloto mede apenas tokens ou também custo estimado | Product Owner (`tiagoBarbano`) | `aberta` |
| **QO-002** — UI tenant-scoped no `/admin`, que é organizado por workspace (ressalva 2 do Reviewer do brief): confirmar que a aba "Provedores de IA" exibe os provedores do tenant independentemente do workspace selecionado e explicitar o comportamento na UI (ex.: aviso de escopo tenant) | Product Owner (`tiagoBarbano`) | `aberta` |
| **QO-003** — Migração total do worker (D10): compatibilidade com jobs em andamento na transição (jobs enfileirados antes da migração; jobs de tenants sem provedor configurado — comportamento de falha com NFR-MVP-004) e estratégia de corte/rollout | Product Owner, com Analysis/Implementation Plan | `aberta` |
| **QO-004** — Viabilidade operacional de saída de rede HTTPS para APIs externas (Anthropic/OpenAI) no ambiente Docker local do piloto (brief §7 risco 5); validar antes de comprometer Claude/OpenAI ao piloto | Operação / Product Owner | `aberta` |
| **QO-005** — Validação da hipótese H1: o PO deve nomear o cenário/empresa concreta que motiva a demanda (brief §8 — risco de viés de confirmação da alternativa A) | Product Owner (`tiagoBarbano`) | `aberta` |

## 19. Rastreabilidade

> Matriz critério → requisito → teste. A coluna de testes será preenchida na
> etapa `traceability` do run SDD (marcadores `SDD:` no código/testes).
> Observação do kit (mesmo precedente do run `pilar-1-fechar-piloto` §19): o
> validador reconhece apenas IDs `REQ-\d{3}`; os IDs desta entrega são
> `REQ-AI-\d{3}`/`AC-AI-\d{3}`, com verificação manual na etapa de
> rastreabilidade.

### 19.1 Critérios → Requisitos

| Critério | Requisito | Teste | Status |
|----------|-----------|-------|--------|
| AC-AI-001 | REQ-AI-001, REQ-AI-008, NFR-MVP-001 | pendente | `pendente` |
| AC-AI-002 | REQ-AI-001, REQ-AI-002, REQ-AI-003, REQ-AI-004, RN-AI-004 | pendente | `pendente` |
| AC-AI-003 | REQ-AI-002, REQ-AI-007, RN-AI-002, RN-AI-003 | pendente | `pendente` |
| AC-AI-004 | REQ-AI-003, REQ-AI-013 | pendente | `pendente` |
| AC-AI-005 | REQ-AI-004, RN-AI-007 | pendente | `pendente` |
| AC-AI-006 | REQ-AI-005, RN-AI-001 | pendente | `pendente` |
| AC-AI-007 | REQ-AI-006, RN-AI-005, NFR-MVP-008 | pendente | `pendente` |
| AC-AI-008 | REQ-AI-007, RN-AI-002, NFR-AI-001 | pendente | `pendente` |
| AC-AI-009 | REQ-AI-008, NFR-MVP-005, NFR-AI-002 | pendente | `pendente` |
| AC-AI-010 | REQ-AI-009 | pendente | `pendente` |
| AC-AI-011 | REQ-AI-010, RN-AI-006, NFR-MVP-007 | pendente | `pendente` |
| AC-AI-012 | REQ-AI-011 | pendente | `pendente` |
| AC-AI-013 | REQ-AI-012 | pendente | `pendente` |
| AC-AI-014 | REQ-AI-013, NFR-MVP-002 | pendente | `pendente` |
| AC-AI-015 | REQ-AI-014, NFR-MVP-005 | pendente | `pendente` |

### 19.2 Requisitos → Fontes

| Requisito | Fonte |
|-----------|-------|
| REQ-AI-001..REQ-AI-004 | Brief §6 alternativa A, §10; decisões D1/D5/D6/D8/D11 |
| REQ-AI-005 | Brief §6 alternativa A, §10; decisão D7 |
| REQ-AI-006 | Brief §6 alternativa A, §7; decisões D2/D4; NFR-MVP-008 |
| REQ-AI-007 | Brief §7 (segurança), §9.1 (D12); premissa H4 |
| REQ-AI-008 | Brief §7 (masking/não eco), §10; NFR-MVP-005 |
| REQ-AI-009 | Brief §9.1 (D13), §10 |
| REQ-AI-010 | Brief §5 (H7), §7 (observabilidade), §9.1 (D9), §10; RN-003 |
| REQ-AI-011 | Brief §7 (migração total), §9.1 (D10); RN-003 |
| REQ-AI-012 | Brief §7 (consequência 1), §9.1 (D14), §10; runbook F2 (`pilar-1-fechar-piloto`) |
| REQ-AI-013 | Brief §7 (auditoria), §10; NFR-MVP-002 |
| REQ-AI-014 | Brief §6 alternativa A, §8 (ressalva 2), §9.1 (D5/D11), §10 |
| RN-AI-001 | Decisão D7 |
| RN-AI-002 | Decisão D6; brief §7 risco 3 |
| RN-AI-003 | Decisão D8 |
| RN-AI-004 | DERIVED: D7 + `mvp` §18.1.5 + REQ-MVP-010 |
| RN-AI-005 | Brief §7/E10; RN-003 (`mvp`) |
| RN-AI-006 | DERIVED: RN-002 (`mvp`) + premissa H7 |
| RN-AI-007 | DERIVED: `mvp` §18.1.5 (precedente REQ-P1-004) |
| NFR-AI-001/NFR-AI-002 | Brief §7 (segurança); decisão D12; NFR-MVP-005 |

## 20. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-23 | Criação do rascunho a partir do Discovery Brief v0.3 aprovado (`APPROVED_FOR_DELIVERY`, decisão do PO `tiagoBarbano` em 2026-12-22 — D1–D15), da baseline `mvp` (NFR-MVP-001/002/004/005/007/008/010, RN-002/RN-003, REQ-MVP-010) e do precedente de formato do run `pilar-1-fechar-piloto`; decisões D4–D14 incorporadas como requisitos sem reabertura; premissa H7 formalizada (REQ-AI-010, RN-AI-006, QO-001); questões em aberto QO-001..QO-005 registradas; nenhum gate ou aprovação criado; run não alterado | PRD Writer (agente) |
