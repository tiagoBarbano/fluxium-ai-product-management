# PDRF — Discovery Brief: Pilar 1 — Fechar o piloto

> **Domínio:** `product-management` • **Feature:** `pilar-1-fechar-piloto`
>
> **Agente:** `sdd-discovery-manager` (Product Discovery Manager — PDRF),
> conduzindo os papéis do pacote `sdd/discovery-manager/` (intake, problem,
> business, evidence, hypothesis, solution, technical, DQF, reviewer).
>
> **Fonte da demanda:** `sources/demanda-pdrf-pilar-1.md` (registro da
> demanda recebida em 2026-12-22).
>
> **Estado de decisão:** `APPROVED_FOR_DELIVERY` — decisão do Product
> Owner registrada em 2026-12-22 (seção 9). **Nenhuma decisão foi tomada
> por este agente;** a decisão é humana e foi confirmada na conversa.
>
> **Run SDD:** não criado para este trabalho. Justificativa na seção 11.
> O run `mvp` (`docs/plan/sdd-runs/mvp.json`) é terminal e **não foi
> alterado**.

---

## 1. Identificação

- **Demanda / iniciativa:** Pilar 1 — Fechar o piloto: qualificar as
  features necessárias para que o piloto do Fluxium AI Product Management
  atinja as metas da specification `mvp` §18.1 (1 equipe piloto ativa,
  ≥5 oportunidades registradas, ≥3 Discovery concluídas).
- **Origem:** análise pós-MVP conduzida na sessão orquestradora; registrada
  em `sources/demanda-pdrf-pilar-1.md`.
- **Responsável pela decisão:** Product Owner (aprovador designado no
  histórico do run `mvp`: `tiagoBarbano`).
- **Data / versão:** 2026-12-22, v0.2 (decisão do PO registrada).
- **Status do Discovery:** `APPROVED_FOR_DELIVERY` (avaliação DQF: **Pronto com
  ressalvas**, seção 8; decisão humana na seção 9).

## 2. Problema

- **Problema observado:** a jornada central do produto está implementada e
  validada (run `mvp` terminal), mas a plataforma ainda não é autossuficiente
  para operar um piloto com uma equipe real: não há forma de a equipe se
  cadastrar/ser onboardada sem intervenção manual, ninguém é avisado quando
  uma decisão depende de aprovação humana (gargalo do fluxo RN-001), e não
  há instrumentação para validar metas não funcionais do piloto.
- **Usuários / stakeholders afetados:** equipe piloto (Product Manager,
  Product Owner, Contributor, Viewer — papéis da specification `mvp` §4),
  administrador do workspace, e o Product Owner (meta do piloto).
- **Contexto:** o MVP foi entregue e roda em Docker local; o piloto é o
  primeiro uso com uma equipe real. As metas do piloto foram confirmadas em
  2026-12-21 (specification `mvp` §18.1.7) e são **critérios de sucesso, não
  contrato de implementação** (implementation-plan `mvp` §17.3).
- **Evidências do problema:** ver seção 4. Ressalva central: **não há
  evidência de usuário direto** (o piloto ainda não ocorreu); o problema é
  inferido da lacuna entre o escopo entregue e os pré-requisitos operacionais
  de um piloto com equipe real.

## 3. Objetivos e valor

- **Objetivo de negócio:** destravar a execução do piloto — reduzir barreiras
  de entrada (onboarding de membros e primeiro acesso), remover gargalos do
  fluxo de aprovação humana e gerar evidência mensurável (NFR-MVP-003) para
  que o ciclo do piloto seja avaliável.
- **Resultado esperado:** uma equipe piloto consegue (a) ter todos os seus
  membros com papéis corretos criados sem depender de seed manual,
  (b) operar a jornada completa incluindo aprovação de propostas sem depender
  de verificá-la passivamente, e (c) o Product Owner obtém medição de
  latência das operações sem IA.
- **Métricas de sucesso (já definidas e confirmadas — specification `mvp`
  §18.1.7):** 1 equipe piloto ativa; ≥5 oportunidades registradas; ≥3
  Discovery concluídas. Métricas adicionais sugeridas por este discovery
  (hipóteses, não decisões): tempo médio entre proposta `PENDING` e decisão
  humana; latência P95 das operações sem IA.
- **Restrições e dependências:**
  - Contrato de identidade congelado na implementação (specification `mvp`
    §18.1.6): extensões da superfície administrativa são decisão de produto.
  - Sem infraestrutura de e-mail ativa no app (ver seção 6, F3).
  - Piloto roda em Docker local; medição de P95 sofre interferência do
    ambiente (F6).
  - Escopo do piloto (quando começa, quem é a equipe) **não está registrado
    no workspace** — pergunta aberta Q8.

## 4. Evidências

| # | Evidência | Fonte | Data | Confiabilidade | O que sustenta |
|---|-----------|-------|------|----------------|----------------|
| E1 | Metas do piloto confirmadas (1 equipe, ≥5 opps, ≥3 Discovery) | specification `mvp` §15, §18.1.7 | 2026-12-21 | Alta (decisão humana registrada) | Define o que "fechar o piloto" significa |
| E2 | Run `mvp` terminal; deployment `not_applicable`; código implementado e testado (200 unitários, 13 integração, 12 E2E) | `docs/plan/sdd-runs/mvp.json`; revisão independente `mvp-independent-review.md` §8 | 2026-12-21/22 | Alta | Base madura para a próxima entrega; discovery não reabre o run |
| E3 | Papéis `ADMIN/PRODUCT_MANAGER/CONTRIBUTOR/VIEWER` definidos; aprovação de propostas restrita a ADMIN/PM | specification `mvp` §4, §12; RN-001 §8 | 2026-12-21 | Alta | Gargalo de aprovação é regra de negócio, não opcional |
| E4 | Superfície de identidade ativa: `POST /identity/users` (ADMIN), emissão/refresh de token; **não há** listagem, edição, desativação de usuários | `backend/app/shared/auth/identity_router.py` (verificado por grep: nenhum `@router.get` de usuários) | verificado 2026-12-22 | Alta (código) | F1: gestão de membros não existe na API nem na UI |
| E5 | Frontend não possui feature de administração (diretórios: `audit, auth, business-plans, business-problems, discovery, evidence, hypotheses, initiatives, okrs, opportunities, overview, products, proposals, readiness, workspace, workspaces`) | `frontend/src/features/` (listado) | verificado 2026-12-22 | Alta (código) | F1: ausência de UI Admin confirmada |
| E6 | `backend/app/shared/auth/auth.py` (SMTP, confirmação de e-mail) é **legacy e propositalmente não montado** ("must not be imported by new code") | cabeçalho do módulo (lido) | verificado 2026-12-22 | Alta (código) | F3: e-mail como canal de notificação exigiria infraestrutura nova; não há SMTP ativo |
| E7 | Nenhum módulo de notificações existe no backend (`backend/app/features/`: ai_gateway, business_plans, business_problems, discovery, evidence, hypotheses, initiatives, okrs, opportunities, products, proposals, readiness, workspaces) | diretórios listados | verificado 2026-12-22 | Alta (código) | F3: ninguém é avisado de propostas `PENDING` |
| E8 | KR possui `target`/`current_value`; atualização de `current_value` existe na API (`okrs/service.py:135-136`) e no formulário frontend (`okr-management.tsx`) | código verificado | verificado 2026-12-22 | Alta (código) | **Corrige a premissa da demanda** para F4: falta *visão de progresso*, não a atualização |
| E9 | Questão em aberto "Business Plan somente no Canvas ou também visão expandida na Detail — Product Owner; não bloqueante" | `implementation-plan.md` §15 item 2 e §18.5 | 2026-12-21 | Alta (documento) | F5: é decisão de produto pendente, não um bug. **Nota:** a demanda atribuiu a questão à revisão independente; ela não está lá (a revisão traz achados de auditoria/worker/índices) |
| E10 | NFR-MVP-003 (P95 ≤ 500 ms, "sujeita a validação") permanece pendente; índices não criados no startup (achado #5 da revisão, adiado conforme recomendação) | specification `mvp` §7; `mvp-independent-review.md` §6 e §8; `traceability.md` §4 | 2026-12-21/22 | Alta | F6: medição nunca foi feita; pré-requisito operacional (índices) já recomendado no deploy |
| E11 | Sugestões agendadas da revisão independente: transição automática de Opportunity para `CONVERTED` exige confirmação do PO (#6); filtro de `proposal` na tela de auditoria (#7) | `mvp-independent-review.md` §3 e §8 | 2026-12-21 | Alta | Perguntas Q9/Q10 herdam da revisão e dependem do PO |
| E12 | Demanda com 7 features candidatas (lista bruta de análise pós-MVP, sem evidência de usuário) | `sources/demanda-pdrf-pilar-1.md` | 2026-12-22 | Média (inferência de análise, não feedback de usuário) | Origem do escopo; sustenta a ressalva DQF sobre ausência de voz do usuário |

**Fatos vs. inferências:** E1–E11 são fatos documentais/código verificados
nesta sessão. A lista de 7 candidatas (E12) é insumo da demanda; a
priorização proposta na seção 7 é **inferência/recomendação** deste agente,
não decisão.

## 5. Hipóteses

| # | Hipótese | Tipo | Evidência atual | Como validar | Critério de sucesso |
|---|----------|------|-----------------|--------------|---------------------|
| H1 | Sem gestão de membros na UI, a equipe piloto só entra na plataforma com intervenção manual, atrasando o início do piloto | Causal | E4, E5; seed manual relatado na demanda | Perguntar ao PO/operador como os membros da equipe piloto seriam criados hoje | Equipe onboardada sem acesso direto ao container/banco |
| H2 | Propostas `PENDING` sem notificação ficam paradas até alguém abrir a tela, atrasando a meta "≥3 Discovery concluídas" (que depende de aprovação humana — RN-001) | Causal | E3, E7 | Medir tempo entre criação da proposta e decisão durante o piloto (mesmo sem feature: rotina de verificação manual como linha de base) | Tempo médio de decisão reduzido vs. linha de base |
| H3 | Notificação in-app (badge/lista de pendências) é suficiente para uma equipe pequena; e-mail não é necessário no piloto | Escopo de solução | E6 (sem SMTP ativo); equipe piloto = 1 equipe | Validar com o PO; observar no piloto se decisões continuam paradas | Zero propostas `PENDING` sem decisão por > X dias (X a definir com o PO) |
| H4 | A ausência de visão de progresso dos KRs não impede as metas do piloto (que se medem por oportunidades/Discovery, não por OKRs) | Impacto | E8; metas E1 | Confirmar com o PO se OKRs serão usados como instrumento do piloto | Decisão registrada pelo PO |
| H5 | Medir P95 ≤ 500 ms no ambiente Docker local é viável e representativo o suficiente para "validar" a NFR (que é explicitamente "sujeita a validação") | Viabilidade | E10 | Experimento de carga controlado (ex.: k6/locust) com índices criados | Relatório de medição com cenário documentado, aprovado pelo PO como evidência |
| H6 | Busca/filtros em listas não são necessários para volumes do piloto (≥5 oportunidades) | Escopo | E12; volume mínimo de E1 | Confirmar volume esperado com o PO | PO confirma que volume do piloto não exige busca |

## 6. Alternativas de solução (por feature)

### F1 — Gestão de usuários/membros com UI Admin

- **Problema do usuário:** Admin/PM não conseguem convidar, listar ou
  gerenciar membros e papéis pela interface; onboarding da equipe piloto
  depende de seed manual via IdentityService no container (E4, E5).
- **Origem da demanda:** análise pós-MVP (E12); lacuna confirmada em código.
- **Valor esperado:** onboarding autônomo da equipe piloto; habilita testar
  de verdade os papéis CONTRIBUTOR/VIEWER (especificação `mvp` §4/§12).
- **Alternativas:**
  - **A1 (recomendada para o piloto — mínima):** UI Admin com listagem de
    membros, criação de usuário com papel e alteração de papel. Exige
    endpoints de listagem/edição na API de identidade (**extensão da
    superfície congelada por §18.1.6 — decisão do PO required**, Q3).
  - **A2:** somente UI de listagem + criação (sem edição de papel pós-
    criação); recriação/role troca via API. Menor escopo, menor valor.
  - **A3:** nada na UI; runbook documentado de seed via API/curl. Custo
    operacional permanece; não resolve H1 de forma sustentável.
- **Riscos:** ampliação do contrato de identidade sem decisão explícita;
  segurança (escalação de privilégio, atribuição de papel); escopo escorregar
  para "gestão completa de usuários" (convites por e-mail, SSO etc. — fora
  do piloto).
- **Dependências:** contrato de identidade (§18.1.6); papéis já existem no
  backend (`require_roles`); auditoria de mudanças já existe.
- **MoSCoW sugerido:** **Must** (forma de entrada para a meta "1 equipe
  piloto ativa").

### F2 — Bootstrap do primeiro acesso

- **Problema do usuário:** não há auto-registro nem fluxo "primeiro admin";
  o primeiro acesso exige operação manual (barreira de adoção).
- **Origem da demanda:** análise pós-MVP (E12).
- **Valor esperado:** reduz dependência operacional para iniciar o piloto e
  futuros workspaces.
- **Alternativas:**
  - **B1 (recomendada para o piloto):** runbook documentado de bootstrap
    (seed do primeiro admin via IdentityService) + convite do primeiro
    membro já coberto por F1-A1. Sem código novo ou mínimo.
  - **B2:** fluxo "first-run" (primeiro acesso cria admin automaticamente).
    Risco de segurança se a instância ficar exposta; decide-se fora do
    piloto.
  - **B3:** auto-registro aberto. **Não recomendado** — contraria o modelo de
    workspace isolado e o controle de papéis (§4/§12); exige decisão de
    segurança do PO.
- **Riscos:** B2/B3 ampliam a superfície de ataque; B1 não resolve adoção
  self-service fora do piloto (aceitável enquanto POC local).
- **Dependências:** F1 (se B1 incluir convite).
- **MoSCoW sugerido:** **Should** (B1: runbook, custo quase zero); B2/B3
  **Won't** (próximos ciclos, com decisão de segurança).

### F3 — Notificações de decisões pendentes

- **Problema do usuário:** propostas `PENDING` exigem aprovação humana
  (RN-001), mas ninguém é avisado; o gargalo trava a meta "≥3 Discovery
  concluídas" (H2).
- **Origem da demanda:** análise pós-MVP (E12); regra de negócio E3.
- **Valor esperado:** reduzir tempo de espera em decisões; fluidez da jornada
  central.
- **Alternativas:**
  - **C1 (recomendada):** notificação **in-app** — contador/badge de
    propostas `PENDING` no shell e na tela de propostas, por workspace.
    Reutiliza API existente (`proposals`); sem infraestrutura nova.
  - **C2:** C1 + e-mail. Exige infraestrutura SMTP **nova** (o módulo legacy
    com smtplib não é montado e não deve ser importado — E6); novo segredo,
    novo ponto de falha; fora do escopo do MVP (§3.2 não o menciona).
  - **C3:** nada; rotina manual de verificação. Linha de base para H2.
- **Riscos:** C2 adiciona dependência e operação não preparadas para POC;
  notificação mal dimensionada vira ruído (limitar a `PENDING` não
  resolvidas).
- **Dependências:** nenhuma para C1 (endpoint de listagem de propostas já
  existe).
- **MoSCoW sugerido:** C1 **Should**; C2 **Won't** (piloto); C3 é o status
  quo.

### F4 — Progresso dos Key Results

- **Problema do usuário:** há `target`/`current_value` editáveis (E8), mas
  não há visualização de andamento (percentual, tendência, histórico) nem
  visão do ciclo OKR ativo (1 ciclo por Product — §18.1.8).
- **Correção de premissa:** a demanda afirmava ausência de "atualização de
  progresso"; a atualização existe na API e no formulário. A lacuna real é
  **visualização/agregação**.
- **Valor esperado:** OKRs deixam de ser registro estático e passam a apoiar
  acompanhamento do ciclo — relevante se o piloto usar OKRs como instrumento.
- **Alternativas:**
  - **D1:** barra de progresso current/target por KR na tela de OKR existente
    (`okr-management.tsx`), sem histórico. Mínimo.
  - **D2:** D1 + histórico de atualizações (timeline). Mais escopo;
    auditoria já cobre alterações, possivelmente redundante.
  - **D3:** nada no piloto (H4: metas do piloto não dependem de KRs).
- **Riscos:** escopo crescer para "módulo de OKR completo" (fora do MVP).
- **Dependências:** nenhuma técnica forte; decisão de valor é do PO.
- **MoSCoW sugerido:** **Could** (D1 se o PO confirmar uso de OKRs no
  piloto; caso contrário D3/Won't).

### F5 — Business Plan: Canvas vs Detail view

- **Problema:** questão de produto **em aberto desde o planejamento**
  (implementation-plan `mvp` §15.2 e §18.5): "Business Plan somente no
  Canvas ou também como visão expandida na Detail — Product Owner; não
  bloqueante; UI inicia no Canvas". **Não é um defeito**: AC-MVP-012 está
  satisfeito no Canvas (traceability `mvp` §; revisão independente sem
  achado sobre isso).
- **Correção de origem:** a demanda atribuiu a questão à revisão
  independente; a referência correta é o plano (E9).
- **Alternativas:**
  - **E-1 (recomendada):** manter **somente Canvas** no piloto; registrar a
    decisão e fechar o item em aberto do plano §15.2.
  - **E-2:** implementar visão expandida na Initiative Detail agora (trabalho
    de frontend sem problema de usuário comprovado).
- **Riscos:** E-2 consome capacidade de uma entrega cujo objetivo é destravar
  o piloto.
- **MoSCoW sugerido:** decisão **E-1 = Won't** para este ciclo (fechar a
  questão); reabrir com evidência de uso.

### F6 — Medir NFR-MVP-003 (P95 ≤ 500 ms sem IA)

- **Problema:** NFR "sujeita a validação" nunca foi medida (E10); o piloto é
  o ponto natural de validação, e o plano da revisão já recomenda executar os
  scripts de índices no deploy (achado #5).
- **Valor esperado:** evidência objetiva de desempenho para o Product Owner;
  valida ou corrige a meta de 500 ms.
- **Alternativas:**
  - **F-1 (recomendada):** plano de medição simples durante o piloto:
    criar índices (script existente), definir 3–5 cenários representativos
    (listagens, CRUD de oportunidade, read do overview), ferramenta de carga
    leve (k6/locust), relatório com ambiente documentado (Docker local —
    H5).
  - **F-2:** medir apenas anonimamente via logs/CorrelationId (NFR-MVP-007),
    sem ferramenta de carga. Menos rigor, custo baixo.
  - **F-3:** adiar novamente (não recomendado: a NFR fica eternamente
    pendente).
- **Riscos:** resultado de Docker local não é produção; tratar como
  aproximação documentada, não como comprovação de SLO.
- **MoSCoW sugerido:** **Should** (F-1; é tarefa de medição, não feature de
  produto — não exige specification nova, exige acordo de escopo com o PO).

### F7 — Busca e filtros em listas

- **Problema:** usabilidade conforme volume cresce; porém o volume mínimo do
  piloto é ≥5 oportunidades (E1) — a dor não se materializa nesse escala
  (H6).
- **Alternativas:** G1 nada agora; G2 busca textual mínima em
  opportunities/initiatives/products depois do piloto, com evidência de
  volume.
- **MoSCoW sugerido:** **Won't** (este ciclo) / **Could** (pós-piloto).

## 7. Avaliação técnica e recomendação de priorização

- **Viabilidade geral:** alta para F1 (API quase pronta), F3-C1, F4-D1, F6;
  F5 é decisão, não trabalho; F2-B1 é documental; F3-C2 e F2-B2/B3 têm
  custos/dependências desproporcionais ao piloto.
- **Arquitetura/integrações:** tudo dentro do stack existente (FastAPI,
  Next.js, Mongo, Redis); nenhuma integração externa nova é necessária para
  o pacote recomendado.
- **Segurança/privacidade:** F1 e F2 ampliam a superfície administrativa —
  exigem decisão explícita (Q2/Q3) e testes de autorização/isolamento
  (padrão já estabelecido: `require_roles`, tenant-scoped). Dados do MVP não
  são sensíveis (§16), mas credenciais permanecem fora do frontend (NFR-005).
- **Riscos técnicos:** extensão do contrato de identidade (§18.1.6) sem
  decisão; medição de carga em ambiente compartilhado; ruído de notificação.

### Recomendação MoSCoW (sugestão deste agente — decisão final do PO)

| Feature | Classificação sugerida | Escopo sugerido para o piloto |
|---|---|---|
| F1 Gestão de membros/UI Admin | **Must** | A1 mínima: listar, criar com papel, alterar papel |
| F2 Bootstrap primeiro acesso | **Should** | B1 runbook + convite via F1 |
| F3 Notificações pendentes | **Should** | C1 in-app apenas |
| F4 Progresso KRs | **Could** | D1 se OKRs forem usados no piloto; senão Won't |
| F5 BP Canvas vs Detail | **Won't** (decisão E-1) | Manter Canvas; fechar questão do plano §15.2 |
| F6 Medir NFR-MVP-003 | **Should** | F-1 plano de medição com índices criados |
| F7 Busca/filtros | **Won't** (piloto) | Reavaliar pós-piloto com evidência de volume |

**Ranking de execução sugerido (destravar o piloto primeiro):**
1. F1-A1 (bloqueia onboarding da equipe);
2. F6-F1 (barato, gera evidência para o PO durante o piloto);
3. F3-C1 (remove gargalo de aprovação);
4. F2-B1 (runbook, custo quase nulo);
5. F4-D1 (somente se H4 confirmar uso de OKRs no piloto);
6. F5-E1 (decisão administrativa, sem código);
7. F7 (fora deste ciclo).

**Recomendação geral:** pacote mínimo de piloto = F1-A1 + F3-C1 + F6-F1 +
F2-B1 + decisão F5-E1. Itens agendados da revisão independente (#6 CONVERTED
automático, #7 filtro de auditoria) podem entrar como micro-ajustes se o PO
os confirmar (Q9/Q10).

## 8. Qualidade e revisão

### DQF Assessor (checklist qualitativo proposto — não há rubrica DQF formal
no workspace; avaliado conforme `sdd/discovery-manager/agents/dqf-assessor.md`)

| Critério | Resultado | Evidência |
|---|---|---|
| Problema claro e sustentado | Parcialmente atendido | Problema bem delimitado por lacunas de código/documentos (E4–E10), mas **sem evidência de usuário direto** (piloto ainda não ocorreu; E12 é inferência) |
| Usuários/stakeholders identificados | Parcialmente atendido | Papéis conhecidos (§4 da spec `mvp`); identidade, quantidade e datas da equipe piloto desconhecidas (Q8) |
| Resultados de negócio e métricas | Atendido | Metas §18.1.7 confirmadas (E1); métricas sugeridas marcadas como hipóteses |
| Hipóteses explícitas e testáveis | Atendido | Seção 5, com critérios de validação |
| Alternativas e trade-offs | Atendido | Seção 6, por feature |
| Considerações técnicas/segurança/dependências proporcionais | Atendido | Seção 7 |
| Lacunas e inconsistências identificadas | Atendido | Seções 4 (correções E8/E9), 9 e 10 |

**Prontidão geral: Pronto com condições.** Condições: responder Q1–Q8 (seção
9) antes de transformar este brief em specification; validar H1/H2 com o PO
(piloto ainda não gerou dados de usuário).

### Discovery Reviewer (revisão crítica — conforme papel do pacote)

- **Veredito: Aceitável com ressalvas.**
- **Partes mais fortes:** rastreabilidade fato→fonte para cada feature;
  correção honesta de duas premissas da demanda (E8: atualização de KR
  existe; E9: questão do BP está no plano, não na revisão independente);
  recomendações proporcionais ao objetivo "destravar o piloto".
- **Objeções/riscos de decisão:**
  1. **Viés de confirmação:** as 7 candidatas vêm de análise interna
     pós-MVP; nenhuma foi validada com usuário. O pacote recomenda construir
     antes de provar demanda — mitigar com o piloto como experimento (H1–H4)
     e com a linha de base C3/F-3.
  2. **Risco de sobreescopo disfarçado de "piloto":** F1 pode crescer para
     gestão completa de usuários; a contenção (A1 mínima) depende de aceite
     explícito do PO (Q2).
  3. **F6 pode invalidar a hipótese de viabilidade:** se a medição Docker
     local mostrar P95 muito acima de 500 ms, a conclusão pode ser "NFR não
     atingível no ambiente atual", não "feature a construir" — isso deve ser
     comunicado ao PO sem suavização.
- **Alegações sem suporte remanescentes:** nenhum fato do brief carece de
  fonte; as hipóteses estão explicitamente como hipóteses.
- **Perspectivas ausentes:** voz do futuro usuário piloto (inexistente por
  definição neste momento); postura de segurança sobre F1/F2 (recomenda-se
  avaliação `sdd-security` antes de implementar, conforme `sdd/docs/ai/
  instructions.md`).
- **Mudanças necessárias antes da revisão do PO:** nenhuma bloqueante; as
  ressalvas acima devem ser lidas junto com a recomendação.

## 9. Decisão do Product Owner

> Preenchida com base na confirmação humana explícita do PO na conversa
> (respostas Q1–Q10 + confirmação da interpretação, 2026-12-22).

- **Decisão:** `APPROVED_FOR_DELIVERY` — com ajustes de escopo definidos
  abaixo (F1 escopo completo; F5 visão expandida na Detail).
- **Responsável pela decisão:** Product Owner (`tiagoBarbano`)
- **Data:** 2026-12-22
- **Justificativa:** pacote necessário para destravar o piloto (1 equipe,
  ≥5 oportunidades, ≥3 Discovery — specification `mvp` §18.1); o PO
  confirmou cada item individualmente e a interpretação consolidada.
- **Condições / próximos passos:** Etapa 0 do lifecycle SDD — novo run e
  specification `to-be` da próxima entrega (PRD Writer), com este brief como
  fonte de discovery; questão do piloto (Q8) registrada como aberta na
  specification.

### Respostas do PO (2026-12-22)

| # | Pergunta (resumo) | Resposta do PO |
|---|-------------------|----------------|
| Q1 | Aprovar o pacote mínimo recomendado ou ajustar? | **Aprova, com ajustes:** F1 com escopo completo (Q2) e F5 com visão expandida na Detail (Q6); demais itens conforme recomendação. |
| Q2 | Escopo mínimo de F1 (listar + criar + alterar papel) basta? | **Não** — o piloto exige mais; considerar o **escopo completo de gestão de membros** (incluindo desativação, convites por e-mail e SSO como levantados na pergunta). Detalhes a concretizar na specification `to-be`. |
| Q3 | Autoriza extensão aditiva da superfície de identidade (§18.1.6)? | **Sim** — extensão aditiva, sem alterar claims existentes. |
| Q4 | F2: runbook de bootstrap (B1) aceitável? | **Sim** — coberto pela aprovação do Q1 (B1; B2/B3 ficam para depois, com decisão de segurança). |
| Q5 | F3: in-app apenas (C1)? | **Sim** — notificação in-app apenas; e-mail pós-piloto. |
| Q6 | F5: Business Plan só no Canvas (E-1) ou visão expandida na Detail? | **Visão expandida na Detail** — fecha a pendência do plano §15.2 com esta decisão. |
| Q7 | F6: quem mede a NFR-MVP-003 e em qual ambiente? | Ambiente: **sempre o ambiente produtivo** (não Docker local). Responsável: **ainda a definir** pelo PO. Meta P95 ≤ 500 ms permanece como alvo de validação. |
| Q8 | Piloto: data/equipe definidas? | **Sem nada definido até o momento** — questão aberta; registrar na specification da próxima entrega. |
| Q9 | Micro-ajuste revisão `mvp` #6: Opportunity → `CONVERTED` automático? | **Sim, entra** como micro-ajuste da próxima entrega. |
| Q10 | Micro-ajuste revisão `mvp` #7: filtro `proposal` na auditoria? | **Sim, entra** como micro-ajuste da próxima entrega. |

### Perguntas em aberto para o Product Owner

| # | Pergunta | Classificação | Recomendação do agente (não é decisão) |
|---|----------|---------------|----------------------------------------|
| Q1 | O PO aprova o pacote mínimo de piloto recomendado (F1-A1 + F3-C1 + F6-F1 + F2-B1 + decisão F5-E1) ou quer ajustar o escopo? | Bloqueante (para iniciar a próxima entrega) | Aprovar o pacote mínimo da seção 7 |
| Q2 | Escopo mínimo de F1: listar + criar com papel + alterar papel é suficiente, ou o piloto exige mais (desativação, convites por e-mail, SSO)? | Bloqueante para F1 | Somente o mínimo A1 |
| Q3 | F1 exige estender a superfície de identidade congelada (§18.1.6) com listagem/edição de usuários. O PO autoriza essa extensão aditiva? | Bloqueante para F1 | Autorizar extensão aditiva, sem alterar claims existentes |
| Q4 | F2: o PO confirma runbook de bootstrap manual + convite via F1 como aceitável para o piloto (B2/B3 ficam para depois, com decisão de segurança)? | Relevante | Sim (B1) |
| Q5 | F3: confirmado in-app apenas (C1)? E-mail exigiria infraestrutura SMTP nova (módulo legacy não é montado — E6). | Relevante | Sim (C1); e-mail pós-piloto |
| Q6 | F5: o PO decide manter Business Plan somente no Canvas (fechando o item em aberto do plano §15.2) ou quer a visão expandida na Detail? | Relevante (fecha pendência documental) | Manter Canvas (E-1) |
| Q7 | F6: quem executa a medição, em qual ambiente (Docker local confirmado?) e a meta P95 ≤ 500 ms permanece como alvo de validação? | Relevante | PO define responsável; ambiente Docker com índices criados |
| Q8 | O piloto tem data de início/fim e equipe definida? Como e onde as metas (≥5 opps, ≥3 Discovery) serão registradas/medidas? | Não crítica agora; bloqueante para planejar o piloto | Registrar a resposta na specification da próxima entrega |
| Q9 | Da revisão independente `mvp` (#6): a Opportunity deve transicionar automaticamente para `CONVERTED` na criação da Initiative? | Não crítica (micro-ajuste agendado) | Confirmar comportamento com o PO, como sugeriu a própria revisão |
| Q10 | Da revisão independente `mvp` (#7): adicionar `proposal` ao filtro da tela de auditoria? | Não crítica | Pode entrar como micro-ajuste da próxima entrega |

## 10. Transição para Delivery

Preenchido após aprovação explícita do PO (2026-12-22, seção 9).

- **Epic:** "Fechar o piloto" — pacote pós-MVP do Fluxium AI Product
  Management.
- **Escopo aprovado:**
  - **F1** gestão de usuários/membros com UI Admin — **escopo completo**
    (listar, criar com papel, alterar papel, desativação; convites por
    e-mail e SSO a concretizar na specification), com extensão aditiva da
    superfície de identidade (§18.1.6) autorizada;
  - **F2-B1** runbook de bootstrap do primeiro acesso (+ convite via F1);
  - **F3-C1** notificação in-app de decisões pendentes (e-mail pós-piloto);
  - **F5** Business Plan com **visão expandida na Detail view** (fecha plano
    §15.2);
  - **F6** plano de medição NFR-MVP-003 (P95 ≤ 500 ms) — medição **no
    ambiente produtivo**, responsável a definir;
  - **Micro-ajustes revisão `mvp`:** #6 Opportunity → `CONVERTED`
    automático na criação da Initiative; #7 filtro `proposal` na tela de
    auditoria;
  - **F4-D1** (progresso dos KRs) — Could: entra somente se o uso de OKRs
    for confirmado no piloto.
- **Fora de escopo:** F7 busca/filtros (reavaliar pós-piloto); F3-C2 e-mail
  (pós-piloto); F2-B2/B3 first-run/auto-registro (decisão de segurança
  futura); SSO completo além do que a specification `to-be` concretizar.
- **Critérios de aceite:** *(virão da specification `to-be` da próxima
  entrega, não deste brief)*
- **Dependências:** contrato de identidade (§18.1.6, extensão aditiva
  aprovada); ambiente produtivo definido para a medição da NFR (Q7);
  data/equipe do piloto em aberto (Q8).

Rota recomendada após aprovação: Etapa 0 do lifecycle SDD — o PRD Writer
cria a specification funcional `to-be` da próxima entrega (novo run SDD), e
este brief passa a ser fonte de discovery referenciada nela.

## 11. Registro SDD — justificativa de não criação de run

Este trabalho foi conduzido pelo agente standalone `sdd-discovery-manager`
(`requires_lifecycle: false`, operação somente-leitura quanto a registros).
O schema `sdd/schemas/sdd-run.schema.json` só modela etapas de delivery
(`specification`..`deployment`) e a primeira transição válida é
`specification -> in_progress`; criar um run agora simularia o início do
lifecycle SDD antes da aprovação do PO, o que contraria o PDRF ("a transição
para Delivery só começa após aprovação explícita do Product Owner"). O run
da próxima entrega será criado no momento da Etapa 0, conforme
`sdd/core/governance.md`. O run `mvp` permanece intocado.

## 12. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | v0.1 — Discovery Brief inicial a partir da demanda registrada em `sources/demanda-pdrf-pilar-1.md`; fatos verificados em código e documentos do run `mvp` | sdd-discovery-manager (agente) |
| 2026-12-22 | v0.2 — Decisão do Product Owner registrada (seção 9): `APPROVED_FOR_DELIVERY` com ajustes (F1 escopo completo, F5 visão expandida na Detail, Q9/Q10 entram, Q7 ambiente produtivo, Q8 em aberto); transição para delivery preenchida (seção 10) | tiagoBarbano (PO) via conversa, registrado pelo orquestrador |