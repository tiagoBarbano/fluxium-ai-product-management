# Specification — Fluxium AI Product Management MVP

> **Domínio:** `product-management`
>
> **Feature:** `mvp`
>
> **Status:** `rascunho`
>
> **Perfil de uso:** `to-be` (comportamento desejado)
>
> **Run SDD:** `docs/plan/sdd-runs/mvp.json`
>
> **Fontes:**
>
> - `sources/AI_Product_Management_Platform_Especificacao_v0.1.md` (v0.1, 2026-09-18)
> - `sources/AI_Product_Management_Platform_MVP_PRD_v0.1.md` (v0.1, 2026-09-18, "Proposta para validação")
> - `sources/AI_Product_Management_Platform_MVP_UX_v0.1.md` (v0.1)
> - `sources/AI_Product_Management_Platform_MVP_Wireframes_v0.1.md` + `sources/wireframe.png` (v0.1)
>
> O status definitivo e a aprovação vivem no run SDD, não neste documento.
> Nenhum dos documentos de origem possui registro de aprovação humana; esta
> consolidação não cria aprovação.

---

## 1. Objetivo

Ajudar equipes de produto a transformar uma oportunidade pouco estruturada em
uma Initiative suficientemente compreendida para ser discutida, priorizada e
aprovada para o próximo estágio, preservando contexto, expondo lacunas e
apoiando decisões de Product Management com IA explicável.

## 2. Contexto

Informações de produto normalmente estão dispersas em conversas, documentos,
chamados e ferramentas de delivery, o que dificulta responder qual problema está
sendo resolvido, para quem, com quais evidências, sob qual hipótese, como medir
valor e se a iniciativa está pronta para avançar. A IA deve acelerar a
descoberta, mas não pode inventar requisitos, evidências, dados ou decisões.

Jornada central do produto:

```text
Workspace -> Product -> Opportunity -> Discovery -> Problem -> Evidence
-> Hypothesis -> Initiative -> Product Readiness -> Aprovação humana
```

O MVP não substitui ferramentas de delivery; seu objetivo é apoiar decisões de
Product Management.

## 3. Escopo

### 3.1 Incluído

- Organização e workspace isolado (multi-tenant).
- Gestão de Product (criar, consultar, atualizar).
- Registro de Opportunity com entrada simples e estados `NEW -> DISCOVERY ->
  QUALIFIED/REJECTED -> CONVERTED`.
- Discovery Session com mensagens, perguntas, respostas e informações
  estruturadas preservadas.
- Registro e relacionamento de Problem, Evidence e Hypothesis.
- Criação de Initiative a partir do contexto da Discovery.
- Product Readiness explicável (score 0–100 por dimensão, justificativas,
  confiança, informações ausentes).
- OKR: um ou mais Objectives qualitativos com Key Results quantitativos
  (alvo e prazo), associados a Product ou Initiative.
- Business Plan com bloco 5W2H opcional, versionado e auditável.
- Copilot/IA: perguntas de Discovery, resumos, apontamento de lacunas,
  sugestões de texto, avaliação de Readiness e propostas estruturadas — sempre
  com aprovação humana antes de alterar o Product Model.
- Versionamento lógico e auditoria de alterações relevantes; assessments
  imutáveis.
- Operação manual completa sem dependência de IA (REQ-MVP-010).

### 3.2 Não incluído

- Capabilities e Features como módulos completos.
- Product Graph visual e traversals avançados; Impact Analysis e Change Impact.
- Roadmap e priorização avançada; Experiments como módulo próprio.
- Integrações Jira, GitHub, GitLab e Azure DevOps.
- Delivery, Releases e Outcomes; estados de Initiative
  `IN_DELIVERY`, `READY_FOR_RELEASE`, `RELEASED`, `MEASURING`, `COMPLETED`.
- Scope Drift e Delivery Confidence; Product Analytics e feedback loop
  histórico; Reverse Product Engineering.
- Execução automática de ações pela IA; múltiplos providers avançados e
  roteamento sofisticado.
- Quadro de delivery, release e orçamento financeiro completo no Business Plan.

## 4. Atores

| Ator | Descrição |
|------|-----------|
| Product Manager | Estrutura oportunidades e toma decisões de produto |
| Product Owner | Refina escopo e prepara a iniciativa para execução |
| Contributor | Contribui com evidências, hipóteses e informações |
| Viewer | Consulta contexto e avaliações sem alterar dados |
| Admin | Administrar workspace, membros e configurações |

Papéis do MVP: `ADMIN`, `PRODUCT_MANAGER`, `CONTRIBUTOR`, `VIEWER`.

## 5. Pré-condições

- Workspace criado e usuário autorizado no mesmo.
- Mecanismo de autenticação e autorização da plataforma de identidade.
- Persistência MongoDB; Ollama local como provider inicial de IA; Redis para
  jobs (com possibilidade de substituição por RabbitMQ).

## 6. Requisitos Funcionais

> IDs estáveis herdados do PRD v0.1 (`REQ-MVP-###`); não renumerar.

- **REQ-MVP-001** — Isolamento do workspace: impedir acesso a dados fora dos
  workspaces autorizados.
- **REQ-MVP-002** — Gestão de Product: criar, consultar e atualizar Products
  autorizados.
- **REQ-MVP-003** — Registro de Opportunity: entrada simples ("O que você está
  tentando melhorar?"), relacionada a um Product, iniciando em `NEW`.
- **REQ-MVP-004** — Sessão de Discovery: iniciar e continuar sessão associada a
  uma Opportunity, preservando mensagens e respostas; perguntas adaptativas sem
  inventar dados ausentes.
- **REQ-MVP-005** — Registro de Problem, Evidence e Hypothesis com origem,
  autor, relacionamentos e status; distinguir evidência manual de
  importada/observada e impacto informado de impacto estimado pela IA.
- **REQ-MVP-006** — Criação de Initiative usando o contexto confirmado da
  Discovery, mantendo relacionamentos e definindo escopo/fora de escopo.
- **REQ-MVP-007** — Product Readiness explicável com score, dimensões,
  justificativas, confiança estimada (determinística, intervalo `[0,1]`),
  informações ausentes e versão do contexto.
- **REQ-MVP-008** — Aprovação humana de propostas estruturadas da IA; somente
  `ADMIN` e `PRODUCT_MANAGER` aprovam; rejeição não altera dados; ambas as
  decisões são auditadas.
- **REQ-MVP-009** — Versionamento e auditoria: assessments imutáveis e
  reproduzíveis, referência ao contexto exato avaliado.
- **REQ-MVP-010** — Operação sem IA: criação e edição manuais dos artefatos
  principais quando o provider estiver indisponível.
- **REQ-MVP-011** — Gestão de OKRs: múltiplos Objectives qualitativos com Key
  Results quantitativos (alvo e prazo), associados a Product ou Initiative.
- **REQ-MVP-012** — Business Plan 5W2H opcional, versionado e auditável,
  associado à Initiative.

## 7. Requisitos Não Funcionais

- **NFR-MVP-001** — Dados isolados por organization/workspace.
- **NFR-MVP-002** — Alterações importantes auditáveis.
- **NFR-MVP-003** — Operações sem IA com latência previsível (meta inicial P95
  ≤ 500 ms, sujeita a validação).
- **NFR-MVP-004** — Operações de IA com timeout, estado de execução e
  tratamento de falha.
- **NFR-MVP-005** — Segredos e credenciais de providers nunca chegam ao
  frontend.
- **NFR-MVP-006** — API stateless sempre que possível; sessões de Discovery
  persistidas.
- **NFR-MVP-007** — CorrelationId e TraceId em todas as operações relevantes.
- **NFR-MVP-008** — Troca de provider de IA sem alterar regras do domínio.
- **NFR-MVP-009** — Dados e eventos em UTC.
- **NFR-MVP-010** — Testes cobrindo regras, erros, isolamento e fluxos
  críticos.

## 8. Regras de Negócio

- **RN-001** — A IA não pode alterar o Product Model sem aprovação humana; o
  fluxo de mutação é `IA -> AI Proposal -> Aprovação humana -> Alteração ->
  Audit Event`.
- **RN-002** — A IA não pode inventar evidências, métricas, requisitos ou
  decisões; não trata confiança como certeza; não esconde informação ausente;
  não acessa o banco diretamente; não executa ações externas.
- **RN-003** — Toda operação relevante de IA preserva `result`, `confidence`,
  `missing_information`, `open_questions`, `evidence_refs`, `provider`,
  `model`, `prompt_version` e `context_version`.
- **RN-004** — Assessments são imutáveis; nova avaliação cria novo registro.
- **RN-005** — Score de Readiness (prontidão prevista) e confiança (qualidade
  e completude das informações) não são intercambiáveis; a confiança não é
  apresentada como certeza nem como prontidão real observada.
- **RN-006** — Objective deve ser qualitativo, inspirador e ambicioso; Key
  Result deve ser quantitativo, específico, com alvo e prazo.
- **RN-007** — A conversão de Opportunity em Initiative não apaga o histórico
  da oportunidade.

## 9. Fluxos

### 9.1 Fluxo principal

1. Usuário seleciona ou cria um Workspace (REQ-MVP-001).
2. Usuário cria ou seleciona um Product (REQ-MVP-002).
3. Usuário registra uma Opportunity (REQ-MVP-003).
4. Usuário inicia Discovery (REQ-MVP-004).
5. Sistema faz perguntas e registra respostas (REQ-MVP-004).
6. Usuário confirma Problem, Evidence e Hypothesis (REQ-MVP-005).
7. Usuário cria uma Initiative a partir do contexto (REQ-MVP-006).
8. Sistema calcula Product Readiness (REQ-MVP-007).
9. Usuário revisa lacunas e sugestões.
10. Usuário aprova, corrige ou mantém a Initiative em Discovery (REQ-MVP-008).
11. Sistema registra a versão e o evento de auditoria (REQ-MVP-009).

### 9.2 Fluxos alternativos

- **Informação insuficiente:** IA informa `missing_information`, reduz a
  confiança e formula pergunta objetiva; não preenche campo automaticamente
  (REQ-MVP-007).
- **Sugestão rejeitada:** permanece registrada com o resultado da decisão
  humana, sem alterar o Product Model (REQ-MVP-008).
- **Conflito de versão:** sobrescrita silenciosa rejeitada com aviso de que o
  conteúdo mudou; comportamento de merge ainda a definir (REQ-MVP-009).
- **Falha do provider de IA:** edição manual continua; falha registrada sem
  perda do conteúdo salvo (REQ-MVP-010).
- **Falha de persistência:** alteração não é apresentada como concluída;
  mensagem acionável e operação rastreável por CorrelationId (NFR-MVP-007).

## 10. Dados

Entidades centrais: Workspace, Product, Opportunity, Discovery Session,
Business Problem, Evidence, Hypothesis, Initiative, OKR (Objective + Key
Result), Business Plan (5W2H opcional), AI Proposal, Assessment, Audit Event.
Campos mínimos e invariantes detalhados nas fontes em `sources/` (seções 5 e 7
do PRD). Política de retenção de cinco anos para mensagens, contexto,
assessments e auditoria (decisão confirmada nas fontes).

## 11. Estados

- **Opportunity:** `NEW -> DISCOVERY -> QUALIFIED | REJECTED -> CONVERTED`.
- **Hypothesis:** `DRAFT`, `TESTING`, `VALIDATED`, `INVALIDATED`, `ABANDONED`.
- **Initiative (MVP):** `DRAFT -> DISCOVERY -> READY_FOR_PRIORITIZATION ->
  PRIORITIZED -> READY_FOR_DELIVERY | CANCELLED`.

## 12. Permissões

Somente `ADMIN` e `PRODUCT_MANAGER` podem aprovar propostas geradas pela IA.
`VIEWER` é somente leitura; `CONTRIBUTOR` cria e complementa dados permitidos
no Discovery. Product Manager pode apenas arquivar dados (sem exclusão física,
seção 18.1); 1 ciclo de OKR ativo por Product (seção 18.1).

## 13. Integrações

- Provider de IA inicial: Ollama local (decisão confirmada); troca de provider
  sem alterar regras do domínio (NFR-MVP-008).
- Plataforma de identidade: autenticação integrada ao mecanismo desenvolvido
  nela (decisão confirmada).
- Redis para jobs iniciais, com possibilidade de substituição por RabbitMQ
  (decisão confirmada).

## 14. Critérios de Aceite

> Derivados dos critérios de aceite do PRD v0.1; IDs estáveis.

- **AC-MVP-001** — Tentativa de acesso cruzado entre workspaces retorna erro de
  autorização ou recurso inexistente sem revelar dados do workspace protegido
  (REQ-MVP-001).
- **AC-MVP-002** — Product válido é salvo, aparece no workspace correto e
  possui identificação, status e datas (REQ-MVP-002).
- **AC-MVP-003** — Opportunity válida inicia em `NEW`, pertence ao workspace
  correto e mantém autor e timestamps (REQ-MVP-003).
- **AC-MVP-004** — Mensagens e respostas permanecem disponíveis após recarregar
  a sessão; perguntas não inventam dados ausentes (REQ-MVP-004).
- **AC-MVP-005** — Cada artefato de Discovery preserva origem, autor,
  relacionamentos e status; evidência manual é distinguida de
  importada/observada (REQ-MVP-005).
- **AC-MVP-006** — Initiative mantém relacionamentos com Opportunity, Problem,
  Evidence e Hypothesis e permite definir escopo e fora de escopo
  (REQ-MVP-006).
- **AC-MVP-007** — Avaliação de Readiness apresenta score, dimensões,
  justificativas, confiança, informações ausentes e versão do contexto
  (REQ-MVP-007).
- **AC-MVP-008** — Somente aprovação autorizada (`ADMIN`/`PRODUCT_MANAGER`)
  altera o Product Model; rejeição não altera dados; decisões auditadas
  (REQ-MVP-008).
- **AC-MVP-009** — Assessment antigo permanece reproduzível e não é alterado
  por edições posteriores (REQ-MVP-009).
- **AC-MVP-010** — Falha ou indisponibilidade do provider não impede salvar
  conteúdo manual já validado (REQ-MVP-010).
- **AC-MVP-011** — Objective qualitativo é salvo com Key Results quantitativos
  (alvo e prazo) e pode ser associado ao Product ou à Initiative autorizada
  (REQ-MVP-011).
- **AC-MVP-012** — Initiative pode ser salva sem 5W2H; quando informado, o
  conteúdo fica associado à Initiative, versionado e auditável (REQ-MVP-012).

## 15. Impactos

- Equipes piloto passam a registrar oportunidade, concluir Discovery, gerar
  Initiative estruturada, identificar lacunas e recuperar histórico de
  alterações e avaliações.
- Metas iniciais do piloto (a validar no ciclo): 1 equipe piloto ativa, ≥ 5
  oportunidades registradas e ≥ 3 Discovery concluídas (decisão de
  2026-12-21, seção 18.1).

## 16. Alternativas de Produto e Decisões

Decisões confirmadas nas fontes: autenticação via plataforma de identidade;
provider inicial Ollama local; Redis para jobs (RabbitMQ como alternativa);
retenção de cinco anos; dados do MVP não classificados como sensíveis;
operação inicial local. Business Plan é visão estruturada da Initiative, não
módulo financeiro completo.

## 17. Riscos, Limites e Mitigações Funcionais

- Escopo de Discovery crescer além do MVP.
- Avaliações de IA parecerem mais precisas do que realmente são (mitigação:
  confiança distinta de score, RN-005).
- Versionamento insuficiente para reproduzir assessments.
- Baixa qualidade das evidências inseridas.
- Custo e latência de chamadas de IA.
- Permissões incompletas permitindo vazamento entre workspaces.

## 18. Questões em Aberto

| Questão | Responsável | Status |
|---------|-------------|--------|
| Reconciliar a numeração legada de `traceability.md` (REQ-MVP-003..014 com semânticas distintas) com os IDs estáveis desta specification | Engenharia | `resolvida` (2026-12-21, etapa `traceability` do run; mapeamento na seção 2 de `traceability.md`) |

### 18.1 Decisões confirmadas (2026-12-21, clarificação conduzida na conversa)

Decisões registradas com confirmação humana explícita do aprovador `tiagoBarbano`:

1. **Score mínimo de Readiness:** Initiative avança para `READY_FOR_DELIVERY`
   com Product Readiness ≥ 70 (valor inicial, ajustável via configuração).
2. **Pesos de Readiness:** provisórios e **parametrizáveis** — os pesos ficam em
   configuração; alterá-los não exige mudança de código.
3. **UX e Technical Discovery:** avaliados no MVP **apenas como dimensões e
   perguntas** dentro do Readiness, sem módulos dedicados.
4. **Versionamento:** **snapshot do Product Model** — cada assessment referencia
   um snapshot imutável do contexto avaliado (RN-004), garantindo reprodução.
5. **Exclusão de dados:** Product Manager pode **somente arquivar** (soft
   delete/arquivo); não há exclusão física, consistente com a retenção de cinco
   anos e a auditoria.
6. **Contrato de identidade:** congelar na implementação o **contrato de claims
   já adotado no código do backend** (roles e `workspace_ids`, com
   `FLUXIUM_DEFAULT_WORKSPACE_ID` como fallback); documentar o contrato na
   etapa de implementation plan.
7. **Metas do piloto (inicial, a validar):** 1 equipe piloto ativa, ≥ 5
   oportunidades registradas e ≥ 3 Discovery concluídas no ciclo do piloto.
8. **Ciclos de OKR:** **1 ciclo ativo por Product** no MVP; múltiplos
   Objectives permitidos dentro do ciclo ativo.
9. **Aprovação desta specification:** registrada no run `mvp`
   (`docs/plan/sdd-runs/mvp.json`), gate `specification` aprovado em
   2026-12-21 por `tiagoBarbano`.

## 19. Rastreabilidade

> Atualizada pela etapa `traceability` do run SDD (2026-12-21). A matriz
> completa (implementação, testes por suíte, RN e NFR, reconciliação da
> numeração legada e checklist) está em `traceability.md`; aqui ficam os
> critérios de aceite e seus testes representativos.

| Critério | Requisito | Teste | Status |
|----------|-----------|-------|--------|
| AC-MVP-001 | REQ-MVP-001 | `test_auth.py`; testes cross-workspace das features; integração `test_mongodb_filters_isolate_tenant_and_workspace` | `concluido` |
| AC-MVP-002 | REQ-MVP-002 | `tests/unit/features/products/` (24); E2E `flow-01-product-objective` | `concluido` |
| AC-MVP-003 | REQ-MVP-003 | `tests/unit/features/opportunities/` (21); E2E `flow-02-opportunity-discovery` | `concluido` |
| AC-MVP-004 | REQ-MVP-004 | `tests/unit/features/discovery/` (10); integração `test_discovery_service_transitions_opportunity_and_persists_messages`; E2E `flow-02`, `flow-03-discovery-manual` | `concluido` |
| AC-MVP-005 | REQ-MVP-005 | `business_problems` (13), `evidence` (3), `hypotheses` (3); integrações de escopo e versões | `concluido` |
| AC-MVP-006 | REQ-MVP-006 | `tests/unit/features/initiatives/` (20); E2E `flow-04`, `flow-09`, `flow-10` | `concluido` |
| AC-MVP-007 | REQ-MVP-007 | `readiness` (11), `ai_gateway` (8), `shared/test_jobs.py` (7), `workers` (1); integração `test_readiness_redis` (2); E2E `flow-06-readiness-result` | `concluido` |
| AC-MVP-008 | REQ-MVP-008 | `proposals/test_service.py` (10), `test_router.py` (2); `test_approval_policy_contains_only_allowed_roles`; E2E `flow-07`, `flow-08-contributor-blocked` | `concluido` |
| AC-MVP-009 | REQ-MVP-009 | `shared/test_audit.py` (7); imutabilidade em `proposals/test_service.py`; E2E `flow-09`, `flow-10` | `concluido` |
| AC-MVP-010 | REQ-MVP-010 | `test_provider_timeout_is_typed_and_manual_content_is_preserved`; E2E `flow-03` (zero chamadas de provider), `flow-04`, `flow-05` | `concluido` |
| AC-MVP-011 | REQ-MVP-011 | `tests/unit/features/okrs/` (19); E2E `flow-01` (dois KRs) | `concluido` |
| AC-MVP-012 | REQ-MVP-012 | `tests/unit/features/business_plans/` (5); E2E `flow-04` (vazio), `flow-05-canvas-5w2h` (parcial) | `concluido` |

## 20. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-21 | Consolidação do rascunho a partir das fontes v0.1 em `sources/` (reorganização SDD para o novo padrão) | agente-sdd |
| 2026-12-21 | Clarificação: questões em aberto resolvidas e registradas na seção 18.1 (confirmação humana do aprovador `tiagoBarbano` na conversa) | agente-sdd |
| 2026-12-21 | Etapa `traceability`: seção 19 preenchida (AC-MVP-001..012) e questão de reconciliação da numeração legada resolvida (seção 18); matriz completa em `traceability.md` | agente-sdd |