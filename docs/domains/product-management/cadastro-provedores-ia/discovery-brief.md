# PDRF — Discovery Brief: Cadastro de provedores de IA por tenant

> **Domínio:** `product-management` • **Feature:** `cadastro-provedores-ia`
>
> **Agente:** `sdd-discovery-manager` (Product Discovery Manager — PDRF),
> conduzindo os papéis do pacote `sdd/discovery-manager/` (intake, problem,
> business, evidence, hypothesis, solution, technical, DQF, reviewer).
>
> **Fonte da demanda:**
> `sources/demanda-cadastro-provedores-ia.md` (texto original do PO,
> contexto técnico verificado em código, decisões do questionário de
> 2026-12-22 e questões em aberto Q1–Q7).
>
> **Estado de decisão:** `APPROVED_FOR_DELIVERY` — o Product Owner
> (`tiagoBarbano`) aprovou este Discovery Brief como pacote para a
> specification (seção 9.3), na conversa OpenCode de 2026-12-22. As questões
> Q1–Q7 (D4–D10) e Q8–Q11 (D11–D14) foram respondidas pelo PO e incorporadas
> nas seções 9.1/9.2; **nenhuma questão permanece em aberto**. **Nenhuma
> decisão foi tomada por este agente** — todas são espelho de decisões
> humanas explícitas do PO.
>
> **Run SDD:** `cadastro-provedores-ia` já existe
> (`docs/plan/sdd-runs/cadastro-provedores-ia.json`, etapa `specification`
> em `in_progress`). Este brief **não alterou o run** e não registrou gates.

---

## 1. Identificação

- **Demanda / iniciativa:** Cadastro de provedores de IA por tenant —
  permitir que cada empresa/tenant escolha os provedores de modelo de IA que
  deseja usar (local, Claude/Anthropic, OpenAI-compatible). A decisão
  original de "fallback global via env var" (D1) foi **substituída** pela
  migração total para o cadastro (D10/Q7, 2026-12-22).
- **Origem:** conversa com o PO (`tiagoBarbano`) na sessão OpenCode,
  registrada em `sources/demanda-cadastro-provedores-ia.md` (2026-12-22).
  Texto original do PO: *"Gostaria de permitir escolher o provedor do
  modelo, imagina q uma empresa quer usar o copilot, outra o claude, outra
  local. Como podemos fazer isso via cadastro"*.
- **Responsável pela decisão:** Product Owner (`tiagoBarbano`).
- **Data / versão:** 2026-12-22, v0.3 (decisões do PO sobre Q8–Q11
  incorporadas e **aprovação do brief registrada** na seção 9.3).
- **Status do Discovery:** `APPROVED_FOR_DELIVERY` (avaliação DQF: **Pronto
  com ressalvas**, seção 8; aprovação formal do PO na seção 9.3).

## 2. Problema

- **Problema observado:** a configuração de provedores de IA é 100% por env
  var, global à instância (`FLUXIUM_OLLAMA_BASE_URL`,
  `FLUXIUM_OLLAMA_MODEL`), e existe um único adapter concreto
  (`OllamaProvider`). Não há forma de um tenant escolher seu próprio
  provedor/modelo: em um cenário multiempresa, todas as empresas ficariam
  presas ao mesmo provider global. A NFR-MVP-008 da specification `mvp`
  ("troca de provider de IA sem alterar regras do domínio") foi atendida no
  MVP pela porta `AIProvider` (Protocol), mas a *troca operacional* continua
  exigindo alteração de configuração e redeploy.
- **Usuários / stakeholders afetados:** administradores de tenant (cadastro
  e escolha do provedor), equipes dos tenants (consumo das funções de IA —
  readiness, propostas), Product Owner (direcionamento de produto) e
  operação (gestão de credenciais e seed do provedor default).
- **Contexto:** o piloto (run `pilar-1-fechar-piloto`) entrega a UI
  `/admin` com gestão de membros (F1) — a aba "Provedores de IA" se encaixa
  naturalmente nela. O fluxo de IA atual (readiness) instancia
  `OllamaProvider` diretamente em dois pontos
  (`backend/app/workers/readiness_worker.py:116` e
  `backend/app/features/readiness/router.py`), sem resolução dinâmica.
- **Evidências do problema:** ver seção 4.

## 3. Objetivos e valor

- **Objetivo de negócio:** permitir que cada empresa/tenant escolha seu
  provedor de IA (local Ollama, Claude/Anthropic, OpenAI-compatible —
  incluindo Azure OpenAI e gateways compatíveis), viabilizando o uso do
  produto por empresas com restrições ou preferências distintas de modelo
  (dados locais, contrato com fornecedor X, gateway corporativo).
- **Resultado esperado:** um ADMIN de tenant cadastra provedores (com chave
  de API criptografada — obrigatória para todos os kinds, decisão Q3),
  escolhe o provedor em uso do tenant (seleção única, decisão Q4), testa a
  conexão e acompanha o **uso por provedor (tokens/custo)** (decisão Q6).
  Com a **migração total** decidida em Q7, a configuração por env var deixa
  de ser o caminho: as operações de IA passam a resolver o provedor
  exclusivamente pelo cadastro, exigindo um **provedor default semeado no
  bootstrap** (ver seção 7; decidido em Q11/D14).
- **Métricas de sucesso (propostas — hipóteses, não decisões do PO):**
  - 100% dos tenants piloto operando com o provedor de sua escolha sem
    alteração de env var/redeploy;
  - tempo de ativação de um novo provedor por um tenant (cadastrar → testar
    → usar) medido em minutos;
  - zero chaves de API expostas em respostas de API, logs ou frontend
    (verificação de segurança, NFR-MVP-005);
  - medição de uso (tokens) e estimativa de custo disponíveis por provedor
    na operação do piloto (decisão Q6).
- **Restrições e dependências:**
  - NFR-MVP-005 (segredos nunca chegam ao frontend) e NFR-MVP-002
    (auditoria) da specification `mvp`;
  - RN-003 (toda operação de IA preserva `provider`/`model` etc.) — o
    cadastro deve alimentar esses campos com o provedor resolvido;
  - UI depende da entrega do F1 (tela `/admin`);
  - adapaters externos (Anthropic/OpenAI) exigem saída de rede para APIs
    externas — o piloto roda em Docker local com GPU para Ollama;
  - avaliação `sdd-security` antes do código (precedente:
    `security-assessment.md` de F1/F2 no run `pilar-1-fechar-piloto`).

## 4. Evidências

| # | Evidência | Fonte | Data | Confiabilidade | O que sustenta |
|---|-----------|-------|------|----------------|----------------|
| E1 | Texto original do PO pedindo escolha de provedor "via cadastro" por empresa (copilot/claude/local) | `sources/demanda-cadastro-provedores-ia.md` §"Texto original do PO" | 2026-12-22 | Alta (voz direta do PO) | Origem da demanda |
| E2 | Decisões do PO via questionário: escopo **por tenant** (fallback global via env var); adapters iniciais **Ollama + Anthropic + OpenAI-compatible**; novo run SDD | `sources/demanda-cadastro-provedores-ia.md` §"Decisões do PO" | 2026-12-22 | Alta (decisão humana registrada) | Direção de escopo já definida — não reabrir |
| E3 | Protocol `AIProvider` (`name` + `generate(command) → ProviderGeneration`) já existe como porta (marcado `SDD: NFR-MVP-008`) | `backend/app/features/ai_gateway/protocols.py` | verificado 2026-12-22 | Alta (código) | Base para adapter registry/factory por `kind` sem alterar regras do domínio |
| E4 | `AIGatewayService` recebe **um único provedor por injeção de construtor** (sem resolução dinâmica) | `backend/app/features/ai_gateway/service.py:16-18` | verificado 2026-12-22 | Alta (código) | Lacuna central: falta resolução por tenant |
| E5 | Único adapter concreto: `OllamaProvider`, configurado por env var (`FLUXIUM_OLLAMA_BASE_URL`, `FLUXIUM_OLLAMA_MODEL`) | `backend/app/features/ai_gateway/providers/ollama.py`; `backend/app/config/settings.py:24-25` | verificado 2026-12-22 | Alta (código) | Configuração atual é global e estática |
| E6 | Consumidores instanciam `OllamaProvider` diretamente: readiness-worker (`build_service`) e router de readiness | `backend/app/workers/readiness_worker.py:116`; `backend/app/features/readiness/router.py` (conforme fonte da demanda) | verificado 2026-12-22 | Alta (código) | Q7 decidida (D10): migração total desses pontos para o cadastro; impacto real e localizado |
| E7 | Não existe coleção/cadastro de provedores; configuração é 100% por env var | fonte da demanda §"Contexto técnico"; grep em `ai_gateway/` | 2026-12-22 | Alta (código) | Confirma que a feature é nova, não extensão |
| E8 | NFR-MVP-008 ("troca de provider sem alterar regras do domínio") e §13 ("Provider de IA inicial: Ollama local; troca de provider sem alterar regras do domínio") | specification `mvp` §7, §13 | 2026-12-21 | Alta (documento aprovado) | A demanda é a continuação natural da NFR: a porta existe, falta o cadastro |
| E9 | NFR-MVP-005 (segredos de providers nunca chegam ao frontend) e NFR-MVP-002 (alterações importantes auditáveis) | specification `mvp` §7 | 2026-12-21 | Alta (documento aprovado) | Restrições de segurança/auditoria do cadastro de chaves |
| E10 | RN-003 exige preservar `provider`, `model`, `prompt_version`, `context_version` em toda operação de IA | specification `mvp` §8 | 2026-12-21 | Alta (documento aprovado) | Resolução dinâmica deve propagar provedor/modelo resolvidos |
| E11 | UI `/admin` existe com gestão de membros (F1 do run `pilar-1-fechar-piloto`,escopo completo aprovado); componente `member-management.tsx` e serviço `member-service.ts` | `frontend/src/app/admin/page.tsx`; `frontend/src/features/admin/` | verificado 2026-12-22 | Alta (código) | A aba "Provedores de IA" se encaixa na tela já existente |
| E12 | Precedente de segurança: avaliação `sdd-security` (desenho, pré-código) para F1/F2 sem achados blocking; recomendação de reavaliar antes de código em superfície sensível | `docs/domains/product-management/pilar-1-fechar-piloto/security-assessment.md`; `sdd/docs/security-process.md` §2, §6 | 2026-12-22 | Alta (artefato) | Cadastro de credenciais é superfície sensível → `sdd-security` antes do código |
| E13 | Modelo de autorização suporta escopo por tenant: `principal.tenant_id` e `require_workspace_scope(workspace_id)` | `backend/app/shared/auth/auth_model.py:19,26`; `backend/app/shared/auth/authorization.py:21-27` | verificado 2026-12-22 | Alta (código) | Cadastro tenant-scoped é viável com o modelo existente; granularidade tenant vs workspace resolvida pelo PO em Q8 (D11): por tenant |
| E14 | Worker de readiness já opera com `tenant_id` opcional (claim/find de jobs por tenant) | `backend/app/workers/readiness_worker.py:27,57,132` | verificado 2026-12-22 | Alta (código) | Resolução por tenant no caminho assíncrono tem ponto de ancoragem |
| E15 | Run `cadastro-provedores-ia` criado com etapa `specification` em `in_progress` (evidência: decisões do questionário) | `docs/plan/sdd-runs/cadastro-provedores-ia.json` | 2026-12-23 (UTC) | Alta (registro) | Processo conforme decisão E2; este brief não o altera |
| E16 | GitHub Copilot não expõe API de LLM genérica; "Copilot" no texto do PO é ambíguo (Azure OpenAI? gateway compatível?) | fonte da demanda §"Decisões do PO" item 2 | 2026-12-22 | Média (observação técnica registrada na fonte) | Questão Q1 — só o PO pode esclarecer a intenção |
| E17 | PO respondeu Q1–Q7 na conversa OpenCode: Q1 "é o padrão do OpenAI" (adapter `openai_compatible` cobre; sem integração GitHub Copilot); Q2 só ADMIN; Q3 `api_key` obrigatória para **todos** os kinds; Q4 sem fallback/retry automático (seleção única); Q5 modelo livre (sem allowlist); Q6 observabilidade de uso (tokens/custo) **entra no escopo**; Q7 **migração total** dos consumidores para o cadastro (env var deixa de ser o caminho) | conversa OpenCode com o PO (`tiagoBarbano`), 2026-12-22; registrado nas seções 9.1/9.2 | 2026-12-22 | Alta (decisão humana explícita) | Fecha as questões Q1–Q7; reorienta escopo (Q6) e arquitetura/migração (Q7) |
| E18 | PO respondeu Q8–Q11 e **aprovou o Discovery Brief** na conversa OpenCode: Q8 cadastro **por tenant** (visível a ADMIN no `/admin`); Q9 chave-mestra via env var **`FLUXIUM_AI_KEYS_SECRET`** no piloto (precedente dos segredos JWT), com `sdd-security` antes do código; Q10 botão **"Testar conexão"** na UI Admin **entra na 1ª entrega** (Should); Q11 **seed no bootstrap** de provedor Ollama local default, atrelado ao runbook F2 do run `pilar-1-fechar-piloto` (worker nunca fica sem configuração); **APROVAÇÃO DO BRIEF** (`APPROVED_FOR_DELIVERY`) | conversa OpenCode com o PO (`tiagoBarbano`), 2026-12-22; registrado nas seções 9.1/9.2/9.3 | 2026-12-22 | Alta (decisão humana explícita) | Fecha Q8–Q11 (bloqueantes resolvidos) e autoriza a transição para Delivery (Etapa 0 — specification) |

**Fatos vs. inferências:** E1–E18 são fatos documentais/código verificados
nesta sessão (a exceção E16, registrada como observação técnica na fonte;
E17 e E18 são decisões humanas explícitas do PO). As recomendações deste
brief (seções 7 e 9) são **inferências/recomendações** do agente, não
decisões; hipóteses estão na seção 5.

## 5. Hipóteses

| # | Hipótese | Tipo | Evidência atual | Como validar | Critério de sucesso |
|---|----------|------|-----------------|--------------|---------------------|
| H1 | Empresas com requisitos diferentes de IA (local vs cloud vs gateway) existem de fato e o cadastro por tenant destrava adoção que env var global não destrói | Causal | E1 (voz do PO); nenhum tenant real além do piloto | Perguntar ao PO quais empresas/cenários motivam a demanda e qual seria o primeiro caso de uso real | PO confirma cenário concreto (ex.: um tenant exige modelo local por política de dados) |
| H2 | O adapter `openai_compatible` cobre o caso "Copilot" pretendido pelo PO (Azure OpenAI ou gateway compatível), sem adapter dedicado | Escopo de solução | E16; **decisão Q1 do PO (2026-12-22): "é o padrão do OpenAI" — adapter `openai_compatible` cobre; não há integração específica com GitHub Copilot** | — | **Confirmada/decidida pelo PO (Q1).** Sem ação adicional |
| H3 | Resolução no gateway (config do tenant → fallback env var) preserva o comportamento atual para tenants sem cadastro, sem migração de dados | Viabilidade | E4, E5, E6; **decisão Q7 do PO (2026-12-22): migração total — a configuração por env var deixa de ser o caminho** | — | **Substituída pela decisão Q7.** A equivalência de comportamento agora depende de provedor default semeado no bootstrap (seção 7; decidido em Q11/D14), não de fallback env |
| H4 | Chave de API criptografada em repouso (reversível), mascarada na API e fora do frontend é suficiente para o piloto sem KMS/Vault | Viabilidade de segurança | E9 (NFR-MVP-005); precedente E12 (F1 sem achado blocking); decisão Q9 do PO (D12): chave-mestra via env var `FLUXIUM_AI_KEYS_SECRET` no piloto | Avaliação `sdd-security` do desenho antes do código | Relatório `sdd-security` sem achados blocking |
| H5 | Seleção única por tenant (`is_default`) + fallback env é suficiente; fallback automático/retry entre provedores não é necessário na primeira entrega | Escopo | **decisão Q4 do PO (2026-12-22): sem fallback/retry automático; seleção única por tenant**; NFR-MVP-004 (timeout/tratamento de falha já existe no gateway) | — | **Parte confirmada/decidida (Q4):** seleção única; retry/failover fica para demanda futura com evidência. A parte "fallback env" foi substituída pela migração total (Q7) |
| H6 | Medição de uso/custo por provedor não é pré-requisito do piloto e pode adiar sem perda (auditoria + logs + CorrelationId já dão rastreabilidade básica) | Impacto | **decisão Q6 do PO (2026-12-22): observabilidade de uso (tokens/custo) entra no escopo** | — | **Substituída (Q6):** observabilidade de uso é escopo da entrega; ver H7 |
| H7 | (Nova — decorre de Q6) Os providers expõem uso de tokens suficiente para medição (Ollama retorna contagens em `/api/generate`; OpenAI/Anthropic retornam `usage`), mas a **estimativa de custo exige tabela de preços por modelo** mantida manualmente | Viabilidade | Decisão Q6; respostas dos adapters verificados na fonte da demanda | Validar na specification/plano: origem dos dados de uso por kind e política da tabela de preços (atualização, modelos sem preço) | Medição de tokens viável nos três kinds; política de custos acordada com o PO |

**Nota pós-decisões do PO (2026-12-22):** H2 confirmada (Q1); H5 parcialmente
confirmada (Q4); H3 e H6 substituídas pelas decisões Q7 e Q6, respectivamente;
H7 foi acrescida como hipótese de viabilidade da observabilidade de custo.

**Premissa permanente para a specification (H7):** a medição de **custo**
(Q6/D9) depende da premissa de que exista uma tabela de preços por modelo.
Como os providers expõem uso de **tokens** (não custo), a estimativa em
moeda exige uma tabela de preços por modelo mantida manualmente. A
specification `to-be` precisa decidir: (a) origem dos dados de uso por kind;
(b) política da tabela de preços (atualização, modelos sem preço conhecido);
e (c) se o piloto mede **tokens** (viável já) ou também **custo estimado**
(depende da tabela). Enquanto não decidida, registrar como premissa/ressalva,
não como requisito satisfeito.

## 6. Alternativas de solução

### A. Cadastro por tenant no banco + adapter registry (recomendada — direção já definida pelo PO)

- **Descrição:** coleção `ai_providers` tenant-scoped (`name`, `kind`
  `ollama|anthropic|openai_compatible`, `base_url`, `model`, `api_key`
  criptografada — obrigatória para todos os kinds, decisão Q3, `active`,
  `is_default`); factory/registry por `kind` reutilizando o Protocol
  `AIProvider`; resolução no gateway **exclusivamente pelo cadastro**
  (migração total, decisão Q7 — env var deixa de ser o caminho; a decisão
  anterior "admin global define fallback via env var" fica substituída);
  UI na aba "Provedores de IA" de `/admin` (gating ADMIN, decisão Q2) com
  listar, criar, escolher em uso, testar conexão e desativar; **medição de
  uso por provedor (tokens/custo)** na entrega (decisão Q6).
- **Benefícios:** atende diretamente o texto do PO (E1) e a NFR-MVP-008;
  reutiliza porta existente (E3) e UI existente (E11); não altera regras de
  domínio (RN-001/002/003 preservadas); caminho único de configuração
  (sem dualidade env/cadastro), decisão Q7.
- **Custos/trade-offs:** nova superfície de credenciais (criptografia,
  rotação, masking, auditoria — E9, E12); dois adapters novos
  (Anthropic/OpenAI-compatible) a implementar e manter; migração total dos
  dois pontos de instanciação direta (E6) com necessidade de **provedor
  default semeado no bootstrap** para o worker não subir sem configuração
  (seção 7; decidido em Q11/D14); observabilidade de custo exige tabela de
  preços por modelo (H7 — premissa para a specification).
- **Riscos:** ver seção 7 (segurança de credenciais, migração do
  readiness-worker, dependências novas, estimativa de custo).

### B. Manter configuração 100% por env var (status quo)

- **Descrição:** cada deployment/instância define um único provedor.
- **Benefícios:** zero trabalho.
- **Contraindicadores:** não atende a demanda (uma instância = um provedor
  para todos os tenants); contraria a direção decidida pelo PO (E2); não
  evolve a NFR-MVP-008 além da porta. **Descartada** como solução única — e,
  com a decisão Q7 (migração total), também **descartada como fallback**
  dentro da alternativa A.

### C. Gateway externo de provedores (ex.: LiteLLM ou equivalente) como camada única

- **Descrição:** delegar multi-provider a um gateway dedicado; o Fluxium
  fala apenas com um endpoint OpenAI-compatible.
- **Benefícios:** menos código de adapter no produto; rotação/chaves
  centralizadas fora do banco do Fluxium.
- **Contraindicadores:** nova infraestrutura para operar (contraria o perfil
  POC/piloto); perde o cadastro *por tenant na UI do produto* (o PO pediu
  cadastro via produto); adiciona dependência e ponto de falha; a
  alternativa A já cobre o mesmo território com o adapter
  `openai_compatible`. **Não recomendada** para a primeira entrega;
  reavaliar se o portfólio de providers crescer muito.

### D. Híbrido mínimo: apenas Ollama + Anthropic, sem OpenAI-compatible

- Reduziria escopo, mas deixaria descoberto o caso "gateway/Copilot" do PO
  (E16) e fragmentaria a entrega. **Não recomendada** — o adapter
  OpenAI-compatible é o que cobre o maior leque de casos (OpenAI, Azure
  OpenAI, gateways) e a decisão do PO (E2) já o inclui.

### MoSCoW sugerido (decisão final do PO na seção 9)

| Item | Classificação sugerida | Observação |
|---|---|---|
| Cadastro tenant-scoped (API + UI `/admin`, gating ADMIN) | **Must** | Núcleo da demanda; gating ADMIN decidido (Q2) |
| Adapter Ollama (existente, reaproveitado via registry) | **Must** | Default/fallback; `api_key` obrigatória mesmo assim (Q3) |
| Adapter Anthropic (Messages API) | **Must** | Decisão do PO (E2) |
| Adapter OpenAI-compatible | **Must** | Decisão do PO (E2); cobre Azure/gateways e o caso "Copilot" decidido em Q1 |
| Resolução gateway exclusivamente pelo cadastro (migração total) | **Must** | Decisão Q7; env var deixa de ser o caminho |
| Provedor default semeado no bootstrap | **Must** | Decidido pelo PO (Q11/D14): seed automático de Ollama local default, atrelado ao runbook F2; worker nunca fica sem configuração |
| Criptografia de `api_key` + masking + auditoria | **Must** | NFR-MVP-002/005; pré-requisito de segurança; chave-mestra via env `FLUXIUM_AI_KEYS_SECRET` (decisão Q9) |
| Observabilidade de uso por provedor (tokens/custo) | **Must** | Decisão Q6 — entra no escopo; custo exige tabela de preços (H7 — premissa para a specification) |
| Teste de conexão na UI ("Testar conexão") | **Should** | Decidido pelo PO (Q10/D13): entra na 1ª entrega |
| Fallback automático/retry entre provedores | **Won't** | Decidido pelo PO (Q4): seleção única; reavaliar com evidência futura |
| Allowlist de modelos por provedor | **Won't** | Decidido pelo PO (Q5): modelo livre |

**Recomendação geral (sugestão deste agente — decisão final do PO):** pacote
de escopo = cadastro tenant-scoped (API + UI `/admin`, gating ADMIN) +
três adapters (Ollama reaproveitado, Anthropic, OpenAI-compatible) +
resolução exclusivamente pelo cadastro (migração total, Q7) + provedor
default semeado no bootstrap (Q11/D14) + criptografia/masking/auditoria de
`api_key` (obrigatória para todos os kinds, Q3; chave-mestra via env
`FLUXIUM_AI_KEYS_SECRET`, Q9/D12) + observabilidade de uso (tokens/custo,
Q6/D9) + teste de conexão (Q10/D13). Fora de escopo: fallback/retry entre
provedores (Q4) e allowlist de modelos (Q5). **Todos os bloqueantes foram
resolvidos** (Q8 tenant-scoped — D11; Q11 seed no bootstrap — D14) e o PO
**aprovou o brief** (seção 9.3); resta à specification formalizar H7
(tabela de preços para custo) como premissa.

## 7. Avaliação técnica e recomendação

- **Viabilidade:** alta. A porta `AIProvider` (E3) e o modelo de autorização
  tenant-scoped (E13) já existem; o trabalho é aditivo (nova coleção,
  registry, dois adapters, UI em tela existente). Nenhum requisito do MVP
  precisa ser reescrito.
- **Arquitetura/integrações:**
  - Registry/factory por `kind` constrói adapters a partir da configuração
    do tenant; `AIGatewayService` passa a receber um resolvedor (ou o
    gateway resolve por request) em vez de provedor fixo — mantendo o
    Protocol como contrato (NFR-MVP-008).
  - Adapters Anthropic/OpenAI-compatible: recomenda-se implementar sobre
    `httpx` (mesma base do `OllamaProvider`) para **evitar novas
    dependências de SDK**; se um SDK for preferido, submeter a
    `sdd-vulnerability` antes do uso (`sdd/docs/security-process.md` §2,
    etapa 4).
  - Docker compose: chaves de API **não** devem entrar em
    `docker-compose.infra.yml` como env por provider; apenas a chave-mestra
    de criptografia **`FLUXIUM_AI_KEYS_SECRET`** (decisão Q9/D12; precedente
    dos segredos JWT no compose) permanece como env, fora do banco e do
    compose versionado. As env vars de Ollama
    (`FLUXIUM_OLLAMA_BASE_URL`/`FLUXIUM_OLLAMA_MODEL`) deixam de ser o
    caminho de configuração dos consumidores (decisão Q7); seu papel
    residual alimenta o **seed do provedor default no bootstrap** (decidido
    em Q11/D14).
- **Segurança / privacidade (ponto mais sensível da demanda):**
  - `api_key` é **segredo reversível**: criptografia em repouso (não hash);
    chave-mestra via env var `FLUXIUM_AI_KEYS_SECRET` (decisão Q9/D12 — fora
    do banco e do compose versionado); nunca retornada pelas APIs (masking
    tipo `sk-***`), atendendo NFR-MVP-005.
  - Auditoria de criação/alteração/desativação/exclusão (NFR-MVP-002),
    reutilizando `AuditService` existente.
  - Autorização: operações restritas a `ADMIN` (`require_roles`, padrão F1;
    decisão Q2); isolamento tenant-scoped com testes de acesso cruzado
    (precedente AC-MVP-001).
  - Teste de conexão: evitar vazamento de credencial em logs/erros; não
    ecoar a chave em mensagens de erro.
  - **Avaliação `sdd-security` do desenho antes do código** — obrigatória
    por padrão do processo (`sdd/docs/security-process.md` §6: integrações e
    exposição de credenciais) e pelo precedente de F1/F2 (E12).
- **Impacto no readiness-worker e consumidores (decisão Q7 — migração total):**
  `build_service` instancia `OllamaProvider` diretamente (E6), e o router de
  readiness faz o mesmo. Com a migração total, **esses pontos deixam de ler
  env var** e passam a resolver o provedor pelo cadastro. Consequências que a
  specification/plano precisam tratar:
  1. **Provedor default semeado no bootstrap** — como não há mais fallback
     env, o worker precisa de um provedor configurado *antes* de processar
     jobs; sem seed, os jobs falham. **Decidido pelo PO (Q11/D14):** o
     bootstrap semeia automaticamente um provedor **Ollama local** como
     default, atrelado ao runbook F2 do run `pilar-1-fechar-piloto` (que já
     documenta o seed do primeiro admin) — o worker nunca fica sem
     configuração.
  2. **Substituição da decisão anterior** — "admin global define fallback via
     env var" (E2/D1) fica **substituída/repriorizada** pela migração total
     (Q7); o fallback global por env deixa de existir como caminho de
     resolução.
  3. **Relação com o runbook F2** — o bootstrap de credenciais de provider
     deve ser incorporado/atrelado ao runbook existente para não criar um
     segundo processo manual de seed.
  4. O worker já transporta `tenant_id` (E14), o que torna a resolução por
     tenant viável no caminho assíncrono.
- **Observabilidade de uso por provedor (decisão Q6 — entra no escopo):**
  medição de tokens e estimativa de custo por provedor. Pontos de atenção:
  - Origem dos dados de uso varia por kind (Ollama retorna contagens em
    `/api/generate`; OpenAI/Anthropic retornam `usage`) — mapear por adapter;
  - **estimativa de custo exige tabela de preços por modelo**, mantida
    manualmente (H7); definir política de atualização e comportamento para
    modelos sem preço conhecido;
  - preservar RN-003 (`provider`/`model` resolvidos propagados) e
    NFR-MVP-007 (CorrelationId) para associar uso à operação.
- **Riscos técnicos:**
  1. **Credenciais** — vazamento de chave (API, logs, frontend, backups do
     Mongo): mitigar com criptografia, masking, auditoria e teste de
     segurança dedicado (H4);
  2. **Migração total do readiness (Q7)** — worker/router param de usar env
     var; exige provedor default semeado antes do worker subir, senão os jobs
     falham. **Risco mitigado pela decisão Q11/D14** (seed automático de
     Ollama local default no bootstrap, atrelado ao runbook F2); permanece a
     mitigação de suíte de regressão do caminho assíncrono;
  3. **`api_key` obrigatória para Ollama local (Q3)** — decisão do PO, mas
     tecnicamente questionável para Ollama local (que normalmente não
     exige chave): registrar como observação/risco e mitigar validando
     formato mínimo ou aceitando placeholder (não reverter a decisão);
  4. **Dependências novas** — SDKs de Anthropic/OpenAI introduzem cadeia de
     suprimentos; mitigar preferindo `httpx` ou passar por
     `sdd-vulnerability`;
  5. **Rede no piloto** — adapters cloud exigem saída HTTPS do ambiente
     Docker local; confirmar viabilidade operacional antes de prometeer
     Claude/OpenAI ao piloto;
  6. **Timeouts/custo de inferência** — chamadas externas podem latenciar
     mais que Ollama local; NFR-MVP-004 (timeout/tratamento de falha) já
     existe no gateway e deve ser preservada nos adapters novos;
  7. **Observabilidade de custo (Q6/H7)** — estimativa de custo depende de
     tabela de preços por modelo (manutenção manual); risco de custo
     incorreto se a tabela desatualizar;
  8. **Escopo** — risco de crescer para billing completo/allowlist/failover;
     conter via MoSCoW da seção 6 (allowlist e failover já decididos como
     Won't em Q4/Q5);
  9. **Chave-mestra via env var no piloto (Q9/D12)** — `FLUXIUM_AI_KEYS_SECRET`
     concentrada em env var é aceitável para o piloto (precedente dos segredos
     JWT no compose), mas concentra risco se vazar: mitigar com avaliação
     `sdd-security` antes do código, fora do banco e do compose versionado, e
     **rotação documentada** (runbook); KMS/Vault e rotação automática ficam
     para evolução futura;
  10. **Premissa H7 (custo)** — a medição de custo estimado depende de tabela
      de preços por modelo mantida manualmente; registrar como premissa na
      specification e definir política antes de comprometer valor de custo.
- **Débitos ou restrições:** UI depende do F1 entregue; a specification
  `cadastro-provedores-ia` (em elaboração no run existente) precisa
  formalizar os `REQ`/`RNF`/`AC` derivados deste brief — agora com as
  decisões D4–D14 incorporadas e a premissa H7 (tabela de preços para custo)
  explicitamente registrada.

## 8. Qualidade e revisão

### DQF Assessor (checklist qualitativo proposto — não há rubrica DQF formal no workspace; avaliado conforme `sdd/discovery-manager/agents/dqf-assessor.md`)

| Critério | Resultado | Evidência |
|---|---|---|
| Problema claro e sustentado | Atendido | Voz direta do PO (E1) + lacuna técnica verificada em código (E4–E7) + NFR-MVP-008 (E8) |
| Usuários/stakeholders identificados | Atendido | ADMIN de tenant, equipes consumidoras, PO, operação (seção 2) |
| Resultados de negócio e métricas | Parcialmente atendido | Métricas da seção 3 são propostas (hipóteses); valor depende de H1 (cenário real de empresa ainda não confirmado) |
| Hipóteses explícitas e testáveis | Atendido | Seção 5, com critérios de validação; H2/H5 atualizadas pós-decisões, H3/H6 substituídas, H7 acrescida |
| Alternativas e trade-offs | Atendido | Seção 6 (A–D + MoSCoW) |
| Considerações técnicas/segurança/dependências proporcionais | Atendido | Seção 7, incluindo fluxo `sdd-security`, migração total (Q7) e observabilidade de custo (Q6/H7) |
| Lacunas e inconsistências identificadas | Atendido | Seção 9.2 (Q1–Q11 todas respondidas e resolvidas; nenhuma questão em aberto); ambiguidade "Copilot" resolvida em Q1 (E17/E18) |

**Prontidão geral: Pronto com ressalvas.** Condições: Q1–Q11 foram todas
respondidas pelo PO em 2026-12-22 (E17/E18) e incorporadas, sem bloqueadores
restantes; o PO **aprovou o brief** (seção 9.3, `APPROVED_FOR_DELIVERY`).
Ressalvas que permanecem para a specification: formalizar H7 (tabela de
preços por modelo para custo) como premissa; validar H1 (cenário real de
uso) com o PO; executar avaliação `sdd-security` do desenho antes de
qualquer código (exigência registrada na decisão Q9/D12).

### Discovery Reviewer (revisão crítica — conforme papel do pacote)

- **Veredito: Aceitável com ressalvas.**
- **Partes mais fortes:** decisões já tomadas pelo PO (E2, E17) foram
  registradas como decisões e não reabertas; o impacto real e localizado no
  readiness-worker foi verificado em código (E6), não presumido; a
  restrição de segurança NFR-MVP-005 foi tratada como requisito de primeiro
  nível, não como detalhe de implementação.
- **Objeções/riscos de decisão:**
  1. **Ambiguidade "Copilot" (Q1) — resolvida pelo PO:** o PO confirmou que
     "Copilot" é o padrão OpenAI e que o adapter `openai_compatible` cobre o
     caso (E17); não há integração específica com GitHub Copilot. Ressalva
     residual: manter registrada a premissa para não reabrir escopo indevido.
  2. **Granularidade tenant vs workspace (Q8) — resolvida pelo PO:** o PO
     confirmou cadastro **por tenant** (D11), visível a ADMIN no `/admin`
     (E18). Ressalva residual: a UI `/admin` é organizada por workspace — a
     specification precisa explicitar que a aba mostra os provedores do
     tenant independentemente do workspace selecionado, para não gerar
     expectativa errada (ADMIN de um workspace gerenciando provedores de
     outros workspaces do mesmo tenant).
  3. **Migração total sem fallback env (Q7) — risco mitigado pelo seed:** o
     risco de "worker sem configuração" foi mitigado pela decisão do PO
     (Q11/D14): o bootstrap semeia automaticamente um provedor Ollama local
     como default, atrelado ao runbook F2 do run `pilar-1-fechar-piloto`
     (E18). A specification ainda precisa formalizar explicitamente o seed e
     sua relação com o runbook.
  4. **`api_key` obrigatória para Ollama local (Q3):** decisão do PO, mas
     tecnicamente questionável para Ollama local (normalmente não exige
     chave). Não reverter; registrar como observação/risco e mitigar com
     validação de formato mínimo ou placeholder.
  5. **Observabilidade de custo (Q6/H7):** entra no escopo, mas a estimativa
     de custo depende de tabela de preços por modelo mantida manualmente —
     risco de valor incorreto se desatualizada; definir política na
     specification.
  6. **Viés de confirmação na solução:** a alternativa A foi desenhada a
     partir das premissas da própria conversa com o PO; não há validação com
     usuário real (H1). Mitigar com o cenário concreto que o PO deve nomear.
  7. **Risco operacional silencioso:** se o piloto não tiver saída de rede
     para APIs externas, as escolhas "Claude/OpenAI" viram configuração
     quebrada em runtime; validar infraestrutura antes de comprometer a
     entrega.
- **Alegações sem suporte remanescentes:** nenhum fato do brief carece de
  fonte; hipóteses estão explicitamente como hipóteses.
- **Perspectivas ausentes:** voz do administrador final que fará o cadastro
  (inexistente fora do piloto); parecer jurídico/LGPD não aplicável neste
  momento (credenciais de provider não são dados pessoais do titular), mas
  dados de tenants enviados a providers externos podem ter implicação de
  transferência internacional — sinalizar para avaliação futura se o piloto
  usar dados reais de empresas.
- **Mudanças necessárias antes da revisão do PO:** nenhuma bloqueante; as
  ressalvas devem ser lidas junto com a recomendação.

## 9. Decisão do Product Owner

### 9.1 Decisões já confirmadas pelo PO (registradas como espelho — não são decisão deste agente)

**Questionário inicial (2026-12-22):**

| # | Tema | Decisão do PO |
|---|------|---------------|
| D1 | Escopo do cadastro | **Por tenant** — cada empresa/tenant escolhe seus provedores. *(Observação: o "admin global define fallback via env var" foi substituído pela decisão D10/Q7 — migração total; ver abaixo.)* |
| D2 | Adapters na primeira entrega | **Ollama** (local, existente, default/fallback), **Claude (Anthropic Messages API)** e **OpenAI-compatible** (cobre OpenAI, Azure OpenAI e gateways compatíveis) |
| D3 | Processo | Novo run SDD `cadastro-provedores-ia` (já criado; etapa `specification` em `in_progress`) |

**Respostas do PO às questões Q1–Q7 (conversa OpenCode, 2026-12-22 — decisão
explícita do PO; registrado como espelho):**

| # | Tema (questão) | Decisão do PO em 2026-12-22 |
|---|----------------|------------------------------|
| D4 | Q1 — "Copilot" | **"É o padrão do OpenAI."** O PO entende Copilot como API compatível com o padrão OpenAI; o adapter `openai_compatible` cobre esse caso. **Não há integração específica com GitHub Copilot.** |
| D5 | Q2 — Permissões | **Somente ADMIN do tenant** cadastra/gerencia provedores (padrão do F1, `require_roles`). |
| D6 | Q3 — `api_key` obrigatória | **SIM — `api_key` obrigatória para TODOS os kinds, incluindo Ollama local.** *(Observação/risco registrado por este agente, sem reverter a decisão: para Ollama local a exigência é tecnicamente questionável; mitigar validando formato mínimo ou aceitando placeholder — ver seção 7, risco 3.)* |
| D7 | Q4 — Fallback | **NÃO — sem fallback/retry automático entre provedores;** apenas a seleção do provedor cadastrado em uso (seleção única por tenant). |
| D8 | Q5 — Modelos | **Modelo livre** — sem allowlist de modelos por provedor. |
| D9 | Q6 — Observabilidade | **SIM — observabilidade de uso (tokens/custo) entra no escopo da entrega.** *(Implicação: estimativa de custo exige tabela de preços por modelo — ver H7 e seção 7, risco 7.)* |
| D10 | Q7 — Migração | **MIGRAÇÃO TOTAL** do readiness-worker/consumidores para o cadastro — a configuração por env var **deixa de ser o caminho**. *(Isso substitui/reprioriza a decisão anterior "admin global define fallback via env var" de D1. Implicação: exige provedor default semeado no bootstrap — resolvida em Q11/D14.)* |

**Respostas do PO às questões Q8–Q11 e aprovação do brief (conversa
OpenCode, 2026-12-22 — decisão explícita do PO; registrado como espelho):**

| # | Tema (questão) | Decisão do PO em 2026-12-22 |
|---|----------------|------------------------------|
| D11 | Q8 — Granularidade | **Por tenant** — cadastro único por tenant, visível a ADMIN no `/admin`. Coerente com D1 e com `principal.tenant_id`. Bloqueante resolvido. |
| D12 | Q9 — Chave-mestra | **Chave-mestra via env var no piloto: `FLUXIUM_AI_KEYS_SECRET`** (precedente dos segredos JWT no compose, fora do banco e do compose versionado). Avaliação `sdd-security` antes do código **permanece exigida**; rotação documentada em runbook; KMS/Vault e rotação automática ficam para evolução futura. |
| D13 | Q10 — Teste de conexão | **SIM — o botão "Testar conexão" na UI Admin faz parte do escopo da 1ª entrega** (Should). |
| D14 | Q11 — Seed | **Seed no bootstrap** — o bootstrap semeia automaticamente um provedor **Ollama local** como default, atrelado ao runbook F2 do run `pilar-1-fechar-piloto`; o worker nunca fica sem configuração. Bloqueante resolvido. |
| D15 | **Aprovação do brief** | **`APPROVED_FOR_DELIVERY`** — o PO aprovou o Discovery Brief como pacote para a specification (registro formal na seção 9.3). |

### 9.2 Questões levantadas e suas respostas (nenhuma em aberto)

> Q1–Q11 foram todas respondidas pelo PO em 2026-12-22 (seção 9.1,
> D4–D15). **Nenhuma questão permanece em aberto**; as linhas abaixo ficam
> como registro das perguntas e das respostas do PO.

| # | Pergunta | Classificação | Recomendação do agente (não é decisão) | Resposta do PO |
|---|----------|---------------|----------------------------------------|----------------|
| ~~Q1~~ | ~~O que o PO entende por "Copilot"?~~ | — | — | **Respondida (D4, 2026-12-22):** "é o padrão do OpenAI"; `openai_compatible` cobre; sem integração GitHub Copilot |
| ~~Q2~~ | ~~Quem pode cadastrar provedores?~~ | — | — | **Respondida (D5, 2026-12-22):** somente ADMIN do tenant |
| ~~Q3~~ | ~~`api_key` obrigatória para todos os kinds?~~ | — | — | **Respondida (D6, 2026-12-22):** SIM, para todos os kinds (incl. Ollama local); observação/risco registrado |
| ~~Q4~~ | ~~Fallback/retry entre provedores ou seleção única?~~ | — | — | **Respondida (D7, 2026-12-22):** NÃO; seleção única por tenant |
| ~~Q5~~ | ~~Allowlist de modelos ou modelo livre?~~ | — | — | **Respondida (D8, 2026-12-22):** modelo livre, sem allowlist |
| ~~Q6~~ | ~~Observabilidade de uso (tokens/custo) entra no escopo?~~ | — | — | **Respondida (D9, 2026-12-22):** SIM, entra no escopo |
| ~~Q7~~ | ~~Migração do readiness-worker imediata ou convivência com env var?~~ | — | — | **Respondida (D10, 2026-12-22):** migração total; env var deixa de ser o caminho |
| ~~Q8~~ | ~~A granularidade do cadastro é por tenant ou por workspace?~~ | — | — | **Respondida (D11, 2026-12-22):** por tenant — cadastro único por tenant, visível a ADMIN no `/admin` |
| ~~Q9~~ | ~~Chave-mestra via env var aceitável no piloto?~~ | — | — | **Respondida (D12, 2026-12-22):** sim — `FLUXIUM_AI_KEYS_SECRET`; `sdd-security` antes do código permanece exigida; rotação documentada em runbook |
| ~~Q10~~ | ~~"Teste de conexão" entra na 1ª entrega?~~ | — | — | **Respondida (D13, 2026-12-22):** sim — botão "Testar conexão" na UI Admin (Should) |
| ~~Q11~~ | ~~Quem semeia o provedor default na migração total?~~ | — | — | **Respondida (D14, 2026-12-22):** seed automático no bootstrap (Ollama local default), atrelado ao runbook F2 do run `pilar-1-fechar-piloto` |

### 9.3 Registro da decisão

- **Decisão:** **`APPROVED_FOR_DELIVERY`** — o PO aprovou o Discovery Brief
  como pacote para a specification.
- **Responsável pela decisão:** Product Owner (`tiagoBarbano`)
- **Data:** 2026-12-22 (conversa OpenCode)
- **Evidência:** conversa OpenCode com o PO (`tiagoBarbano`) em 2026-12-22 —
  respostas às questões Q1–Q11 (D4–D14, seção 9.1) e aprovação do brief
  (E18).
- **Justificativa:** todas as questões levantadas no discovery foram
  respondidas pelo PO, sem bloqueadores remanescentes (Q8 granularidade por
  tenant — D11; Q11 seed no bootstrap — D14), e o escopo é coerente com a
  NFR-MVP-008 e com as restrições de segurança NFR-MVP-002/005.
- **Condições / próximos passos:** specification `to-be` criada pelo PRD
  Writer no run `cadastro-provedores-ia`, incorporando D4–D15 e a premissa
  H7 (tabela de preços por modelo para custo); avaliação `sdd-security` do
  desenho antes de qualquer código (exigência registrada em Q9/D12); F1
  (`/admin`) entregue como dependência de UI.

## 10. Transição para Delivery

O PO aprovou o brief em 2026-12-22 (seção 9.3, `APPROVED_FOR_DELIVERY`,
E18).

Rota recomendada: Etapa 0 do lifecycle SDD — o run `cadastro-provedores-ia`
já existe com `specification` em `in_progress`; o PRD Writer cria a
specification funcional `to-be` a partir deste brief, incorporando as
decisões D4–D15 e a premissa H7 (tabela de preços por modelo para custo), e
este documento passa a ser a fonte de discovery referenciada nela. Antes da
implementação, executar avaliação `sdd-security` do desenho (seção 7;
exigência registrada em Q9/D12) e vincular o relatório ao run como evidência
(`sdd/docs/security-process.md` §5).

- **Epic:** *(a definir na specification — PRD Writer)*
- **Escopo aprovado:** cadastro tenant-scoped (API + UI `/admin`, gating
  ADMIN); três adapters (Ollama, Anthropic, OpenAI-compatible); resolução
  exclusivamente pelo cadastro (migração total, Q7/D10); seed de provedor
  Ollama default no bootstrap (Q11/D14); criptografia/masking/auditoria de
  `api_key` (obrigatória para todos os kinds, Q3/D6; chave-mestra
  `FLUXIUM_AI_KEYS_SECRET`, Q9/D12); observabilidade de uso tokens/custo
  (Q6/D9, com premissa H7); botão "Testar conexão" (Q10/D13).
- **Fora de escopo:** fallback/retry entre provedores (Q4/D7); allowlist de
  modelos (Q5/D8); KMS/Vault e rotação automática de chaves (evolução
  futura).
- **Critérios de aceite:** *(virão da specification, não deste brief)*
- **Dependências:** F1 (`/admin`) entregue (UI); runbook F2 do run
  `pilar-1-fechar-piloto` (vínculo do seed, Q11/D14); premissa H7
  formalizada na specification.

## 11. Registro SDD — estado do run

O run `cadastro-provedores-ia` (`docs/plan/sdd-runs/cadastro-provedores-ia.json`)
já foi criado pelo orquestrador conforme a decisão D3, com a etapa
`specification` em `in_progress` e evidência das decisões do questionário.
Este trabalho (discovery/PDRF) foi conduzido pelo agente standalone
`sdd-discovery-manager` (`requires_lifecycle: false`, somente-leitura quanto
a registros): **este brief não alterou o run, não registrou gates e não
commitou nada.** A próxima transição (etapa `specification` →
`awaiting_approval`) ocorrerá somente após a specification existir e o PO
submetê-la, por conta do responsável pelo run.

## 12. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | v0.1 — Discovery Brief inicial a partir da demanda registrada em `sources/demanda-cadastro-provedores-ia.md`; código verificado (`ai_gateway/`, `readiness_worker.py`, `settings.py`, `docker-compose.infra.yml`, autorização/auth model, UI `/admin`); decisões D1–D3 registradas como espelho do questionário do PO; Q1–Q7 da fonte mantidas em aberto com recomendações e Q8–Q10 acrescentadas | sdd-discovery-manager (agente) |
| 2026-12-22 | v0.2 — Decisões do PO sobre Q1–Q7 incorporadas (seção 9.1, D4–D10; conversa OpenCode, decisão explícita do PO): Q1 "padrão OpenAI" (`openai_compatible` cobre); Q2 somente ADMIN; Q3 `api_key` obrigatória para todos os kinds (observação/risco registrada, decisão não revertida); Q4 sem fallback/retry (seleção única); Q5 modelo livre; Q6 observabilidade de uso (tokens/custo) entra no escopo; Q7 migração total (env var deixa de ser o caminho — substitui o fallback env de D1). Ajustes correspondentes em: estado de decisão (`READY_FOR_REVIEW`), seções 3, 4 (E17), 5 (H2/H5 atualizadas, H3/H6 substituídas, H7 nova), 6 (alternativa A, MoSCoW), 7 (migração total, seed default, observabilidade de custo, riscos) e 8 (DQF/Reviewer); Q11 acrescentada (seed do provedor default na migração total, bloqueante). Run SDD não alterado | sdd-discovery-manager (agente), decisões de tiagoBarbano (PO) |
| 2026-12-22 | v0.3 — Decisões do PO sobre Q8–Q11 incorporadas (seção 9.1, D11–D14; conversa OpenCode, decisão explícita do PO): Q8 cadastro **por tenant** visível a ADMIN no `/admin` (bloqueante resolvido); Q9 chave-mestra via env var `FLUXIUM_AI_KEYS_SECRET` no piloto, com `sdd-security` antes do código e rotação documentada; Q10 botão "Testar conexão" na UI Admin entra na 1ª entrega (Should); Q11 seed automático de Ollama local default no bootstrap, atrelado ao runbook F2 do run `pilar-1-fechar-piloto` (bloqueante resolvido). **Aprovação do brief registrada na seção 9.3** (`APPROVED_FOR_DELIVERY`, aprovador `tiagoBarbano`, evidência E18). Ajustes decorrentes: estado do documento `READY_FOR_REVIEW` → `APPROVED_FOR_DELIVERY`; Q1–Q11 marcadas como respondidas (nenhuma em aberto); escopo atualizado (teste de conexão e seed como itens do pacote); risco "worker sem configuração" mitigado pelo seed (Q11/D14); novo risco registrado para chave-mestra via env (Q9/D12) e risco da premissa H7; H7 mantida como premissa permanente para a specification (medição de custo depende de tabela de preços por modelo). Run SDD não alterado | sdd-discovery-manager (agente), decisões de tiagoBarbano (PO) |