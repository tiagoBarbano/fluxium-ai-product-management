# Manual do usuário — Fluxium AI Product Management

Versão 1.0 — 2026-12-24. Capturas de tela geradas com Playwright a partir da
instância local (`http://localhost:3000`), com dados reais do workspace de
teste. Para regenerar as capturas: `cd frontend && node scripts/capture-manual.mjs`
(requer a stack no ar e credenciais de ADMIN em `FLUXIUM_MANUAL_USERNAME` /
`FLUXIUM_MANUAL_PASSWORD`).

---

## 1. Acesso e login

![Tela de login](manual-assets/01-login.png)

1. Abra `http://localhost:3000` (ou a URL do ambiente).
2. Preencha:
   - **ID do tenant**: `tenant-1` (valor do seu tenant; peça ao administrador).
   - **Usuário** e **Senha** (criados pelo administrador na tela de Administração).
3. Clique em **Entrar**. Após o login, você cai na **Visão geral**.

> A senha nunca é exibida nem registrada em logs. Para criar o primeiro ADMIN
> do piloto, use o script `backend/scripts/seed_first_admin.py` (ver runbook de
> bootstrap).

---

## 2. Navegação (barra lateral)

A barra lateral esquerda traz, na ordem do fluxo de produto:

| Item | Rota | Função |
|---|---|---|
| Visão geral | `/` | Painel de indicadores e mapa de como os itens se conectam |
| 01 Produto | `/workspace/products` | Cadastro e listagem de produtos |
| 02 OKRs | `/workspace/okrs` | Objetivos e key results por produto |
| 03 Oportunidades | `/workspace/opportunities` | Oportunidades, discovery, problemas, evidências e hipóteses |
| 04 Iniciativas | `/workspace/initiatives` | Iniciativas e seus canvases |
| 05 Propostas | `/proposals` | Propostas de mudança e histórico |
| Trilha de auditoria | `/audit` | Eventos auditados do workspace |
| Administração | `/admin` | Gestão de membros e provedores de IA (somente ADMIN) |

No rodapé da barra lateral há o usuário conectado, o workspace ativo e o link
de sair. No topo direito há o seletor de idioma (Português/English).

![Visão geral](manual-assets/02-visao-geral.png)

**Visão geral** mostra: produtos no workspace, OKRs, iniciativas em andamento e
propostas pendentes; o mapa "Como os itens se conectam" (produto → oportunidade
→ iniciativa → proposta) e os últimos produtos/revisões de prontidão.

---

## 3. Contexto do produto (ordem de cadastro)

O fluxo recomendado é: **Produto → OKRs → Oportunidade → Iniciativa**. A
própria tela reforça: "Crie produto, oportunidade e iniciativa na ordem certa
para manter a revisão de prontidão ligada a dados reais."

### 3.1 Produto

![Produto](manual-assets/03-workspace-produto.png)

- Clique em **Cadastrar produto** e preencha **Nome**, **Descrição** e
  **Visão (opcional)**.
- Produtos existentes aparecem em cards com situação (`ACTIVE`).

### 3.2 OKRs

![OKRs](manual-assets/04-workspace-okrs.png)

- Crie um **objetivo** (título, descrição, produto, ciclo) e adicione **key
  results** (métrica, alvo, data-limite, valor atual, unidade).
- Os objetivos podem ser vinculados a oportunidades e iniciativas.

### 3.3 Oportunidade

![Oportunidades](manual-assets/05-workspace-oportunidades.png)

- Clique em **Cadastrar oportunidade**: título, descrição e produto.
- Situações possíveis: `NEW`, `DISCOVERY`, `QUALIFIED`, `REJECTED`,
  `CONVERTED` (alteradas na tela de detalhe).

### 3.4 Iniciativa

![Iniciativas](manual-assets/07-workspace-iniciativas.png)

- Clique em **Criar iniciativa**: título, objetivo, escopo, fora do escopo
  (opcional), produto e oportunidade vinculados.
- A iniciativa nasce em `DRAFT` e percorre: `DRAFT → DISCOVERY →
  READY_FOR_PRIORITIZATION → PRIORITIZED → READY_FOR_DELIVERY` (ou `CANCELLED`).

---

## 4. Detalhe da oportunidade (descoberta estruturada)

![Detalhe da oportunidade](manual-assets/06-oportunidade-detalhe.png)

A tela da oportunidade concentra o fluxo de descoberta:

1. **Discovery**: botão **Iniciar discovery** cria a sessão; preencha o
   contexto (público afetado, problema observado, ocorrência, impacto relatado,
   evidências mencionadas, resultado esperado, medição, questões abertas) e
   envie mensagens até **concluir** a sessão.
2. **Problemas de negócio**: registre descrição, público afetado, impacto
   relatado e impacto estimado. Cada problema pode ser expandido para
   associar **evidências**.
3. **Evidências**: tipo (`INTERVIEW`, `ANALYTICS`, `SUPPORT`, `RESEARCH`,
   `DOCUMENT`, `EXPERIMENT`, `OPERATIONAL_DATA`, `CUSTOMER_FEEDBACK`), origem
   (`MANUAL`, `IMPORTED`, `OBSERVED`), descrição e vínculo com problema/
   hipótese.
4. **Hipóteses**: afirmação, comportamento esperado, resultado esperado e
   confiança (0–1).

> Cada sessão de discovery concluída conta para a meta do piloto (≥3).

---

## 5. Iniciativa: canvas e propostas

![Detalhe da iniciativa](manual-assets/08-iniciativa-detalhe.png)

- O **canvas** da iniciativa reúne objetivo, escopo, fora do escopo,
  objetivos/OKRs vinculados, evidências e hipóteses.
- Mudanças sensíveis geram **propostas** (seção 7) em vez de edição direta,
  mantendo trilha de decisão.

---

## 6. Revisão de prontidão (readiness)

![Revisão de prontidão](manual-assets/09-readiness.png)

- Acesse em **Iniciativas → [iniciativa] → Revisão** (ou `/readiness/<id>`).
- Preencha as **8 dimensões** (problema, evidência, hipótese, valor, KPI,
  escopo, UX, descoberta técnica), cada uma com score 0–100 e justificativa.
- Informe informações faltantes e questões abertas; o sistema calcula **score**
  e **confiança** ponderados.
- A revisão pode ser manual ou assistida por IA (provedor cadastrado na
  Administração); sugestões de IA **sempre podem ser revisadas** antes de
  valer.

---

## 7. Propostas

![Propostas](manual-assets/10-propostas.png)

- Propostas de mudança em iniciativas aparecem em `/proposals`, com situação
  (`pending`, aprovada, rejeitada) e histórico.
- Somente perfis com papel de decisão aprovam/rejeitam; a decisão fica
  auditada.

---

## 8. Trilha de auditoria

![Trilha de auditoria](manual-assets/13-auditoria.png)

- Registra eventos do workspace (criações, alterações, decisões) com ator,
  data e contexto. Sem material de credencial (senhas e chaves nunca aparecem).

---

## 9. Administração

### 9.1 Gestão de membros

![Administração — membros](manual-assets/11-admin-membros.png)

- Crie usuários, ajuste papéis (ADMIN/CONTRIBUTOR) e situações. Desativações
  preservam histórico (sem exclusão física).

### 9.2 Provedores de IA

![Administração — provedores de IA](manual-assets/12-admin-provedores-ia.png)

- Provedores pertencem ao **tenant** (independem do workspace).
- Cadastre **Nome**, **Tipo** (`ollama`, `openai_compatible`, `anthropic`),
  **URL base**, **Modelo** e **Chave de API**.
- **Testar conexão** valida o endpoint sem alterar o estado do cadastro.
- A chave é criptografada em repouso e exibida mascarada (`sk-***`); nunca é
  reexibida após o cadastro.

> **Nota de segurança (rede privada):** para `openai_compatible`, URLs `http`
> são aceitas **somente** com IP literal em faixas privadas (RFC1918:
> `10/8`, `172.16/12`, `192.168/16`) — exemplo do piloto:
> `http://192.168.0.238:8080` (sem `/v1`; o sistema acrescenta
> `/v1/chat/completions`). Hostnames exigem `https`; `anthropic` exige `https`
> em qualquer faixa. O tráfego em `http` em rede privada é um risco aceito e
> documentado (runbook `cadastro-provedores-ia/runbook-ai-providers.md` §6.3):
> use chave de baixa sensibilidade e reavalie nos gatilhos ali listados.

---

## 10. Fluxo recomendado para o piloto

1. Crie o **produto** e os **OKRs** do ciclo.
2. Cadastre **oportunidades** (meta: ≥5).
3. Para cada oportunidade prioritária: inicie **discovery**, registre
   **problemas**, **evidências** e **hipóteses**; conclua ≥3 sessões.
4. Crie a **iniciativa** vinculada à oportunidade.
5. Faça a **revisão de prontidão** (8 dimensões) e decida via **propostas**.
6. Acompanhe tudo pela **trilha de auditoria**.

Os valores prontos para cadastro estão em `docs/plan/test-data-piloto.md`.

---

## 11. Solução de problemas

| Sintoma | Causa provável | Ação |
|---|---|---|
| "Não foi possível entrar" | Credenciais ou tenant incorretos | Confira tenant (`tenant-1`), usuário e senha |
| Tela de login sem dados após entrar | Sessão expirada | Recarregue a página e faça login novamente |
| Provedor com "Testar conexão" falhando | URL base/chave/serviço indisponível | Confira URL (sem `/v1` para `openai_compatible`), chave e se o serviço está no ar |
| `base_url must use https for cloud provider kinds` | Hostname ou IP fora de RFC1918 em `http` | Use IP literal privado (ex.: `192.168.x.x`) ou `https` |
| Aba Administração invisível | Usuário sem papel ADMIN | Peça ao administrador para ajustar o papel |

---

## 12. Referências

- `docs/plan/test-data-piloto.md` — dados de teste prontos para cadastro.
- `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`
  — operação e riscos dos provedores de IA (§6.3: limite aceito de `http` em
  rede privada).
- `docs/domains/product-management/allow-http-private-network-openai-compatible/`
  — specification, plano e rastreabilidade da regra RFC1918.
- `frontend/scripts/capture-manual.mjs` — script de regeneração das capturas.