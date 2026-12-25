# Specification — Pilar 1 — Fechar o piloto

> **Domínio:** `product-management`
>
> **Feature:** `pilar-1-fechar-piloto`
>
> **Status:** rascunho
>
> **Perfil de uso:** to-be
>
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json`
>
> **Fontes:**
>
> - `discovery-brief.md` (PDRF — Discovery Brief v0.2, 2026-12-22, estado
>   `APPROVED_FOR_DELIVERY`; decisão do Product Owner na seção 9 e escopo
>   aprovado na seção 10) — **fonte de discovery desta specification**;
> - `sources/demanda-pdrf-pilar-1.md` (registro da demanda recebida em
>   2026-12-22);
> - `docs/domains/product-management/mvp/specification.md` (baseline aprovada
>   do run `mvp`: RN-001..007, NFR-MVP-001..010, decisões da seção 18.1);
> - `docs/domains/product-management/mvp/implementation-plan.md` (§15 item 2
>   e §18.5 — pendência Business Plan Canvas vs Detail, resolvida pelo PO a
>   favor da visão expandida na Detail);
> - `docs/domains/product-management/mvp/reviews/mvp-independent-review.md`
>   (itens #6 e #7 — micro-ajustes confirmados pelo PO).
>
> O status definitivo e a aprovação vivem no run SDD, não neste documento.
> Esta specification **não cria aprovação**: o gate `specification` do run
> aguarda pedido de aprovação humana. Perfil `to-be`: descreve o comportamento
> desejado desta entrega, não uma baseline `as-is`.

---

## 1. Objetivo

Destravar a execução do piloto do Fluxium AI Product Management, qualificando
as features necessárias para que o piloto atinja as metas confirmadas na
specification `mvp` §18.1.7 (1 equipe piloto ativa, ≥5 oportunidades
registradas, ≥3 Discovery concluídas): permitir que a equipe pilote onboard
membros com papéis corretos sem depender de seed manual, garantir que
decisões humanas pendentes (propostas `PENDING`) sejam visíveis sem
verificação passiva, fechar questões de produto pendentes do MVP e gerar
evidência mensurável (NFR-MVP-003) para que o ciclo do piloto seja avaliável.

## 2. Contexto

- O run `mvp` está terminal: a jornada central (Workspace → Product →
  Opportunity → Discovery → Problem → Evidence → Hypothesis → Initiative →
  Product Readiness → aprovação humana) está implementada e validada.
- A plataforma ainda não é autossuficiente para operar um piloto com equipe
  real: não há gestão de membros na API nem na UI (brief E4/E5); ninguém é
  avisado quando uma proposta `PENDING` depende de aprovação humana (RN-001,
  brief E7); não há bootstrap documentado de primeiro acesso; NFR-MVP-003
  (P95 ≤ 500 ms sem IA) nunca foi medida (brief E10).
- Fonte desta entrega: Discovery Brief v0.2 (2026-12-22), aprovado pelo
  Product Owner (`tiagoBarbano`) com estado `APPROVED_FOR_DELIVERY` (brief
  §9) e escopo aprovado/fora de escopo na seção 10. **Esta specification não
  reabre essa decisão.**
- As metas do piloto (`mvp` §18.1.7) são critérios de sucesso, não contrato
  de implementação. O escopo do piloto (quando começa, quem é a equipe) não
  está definido — ver QO-001.
- Ressalva registrada no brief (DQF/Reviewer): não há evidência de usuário
  direto (o piloto ainda não ocorreu); o piloto próprio é o experimento de
  validação das hipóteses H1–H4 do brief.

## 3. Escopo

### 3.1 Incluído

- **F1 — Gestão de usuários/membros com UI Admin, escopo completo:** listar
  membros, criar usuário com papel, alterar papel e desativação
  (REQ-P1-001..REQ-P1-004), como **extensão aditiva** da superfície de
  identidade congelada (`mvp` §18.1.6), sem alterar claims existentes
  (REQ-P1-005), com testes de autorização/isolamento no padrão estabelecido
  do backend (NFR-MVP-010).
- **F2-B1 — Bootstrap do primeiro acesso:** runbook documentado (seed do
  primeiro admin via IdentityService) + onboard dos demais membros via F1
  (REQ-P1-006).
- **F3-C1 — Notificações de decisões pendentes:** contador/badge in-app de
  propostas `PENDING` não resolvidas, por workspace (REQ-P1-007).
- **F5 — Business Plan:** visão expandida na Initiative Detail view, em
  adição ao Canvas (REQ-P1-008) — fecha a pendência do implementation-plan
  `mvp` §15 item 2 e §18.5 (decisão do PO, 2026-12-22).
- **F6 — Medição de NFR-MVP-003:** plano de medição com índices de banco
  criados, executado **no ambiente produtivo**, com relatório ao PO
  (REQ-P1-009); a meta P95 ≤ 500 ms permanece como alvo de validação.
- **Micro-ajustes da revisão independente `mvp`:** #6 Opportunity transiciona
  automaticamente para `CONVERTED` na criação da Initiative quando está
  `QUALIFIED` (REQ-P1-010, RN-P1-001); #7 filtro `proposal` na tela de
  auditoria (REQ-P1-011).
- **F4 (condicional) — Progresso dos Key Results:** barra de progresso
  current/target por KR na tela de OKR existente; ativa **somente** se o uso
  de OKRs for confirmado no piloto (REQ-P1-012, QO-004).

### 3.2 Não incluído

- **F7 busca/filtros** em listas — reavaliar pós-piloto com evidência de
  volume (brief §10; hipótese H6).
- **E-mail como canal de notificação** (F3-C2) — pós-piloto (decisão do PO,
  Q5 do brief); não há infraestrutura SMTP ativa (brief E6).
- **First-run/auto-registro** (F2-B2/B3) — decisão de segurança futura, fora
  do piloto (decisão do PO, Q4 do brief).
- **Convites por e-mail e SSO como mecanismos concretos do F1** — a
  concretização está pendente (QO-003); enquanto não concretizados, ficam
  fora do escopo desta entrega (brief §10: "SSO completo além do que a
  specification `to-be` concretizar").
- Histórico/timeline de atualizações de Key Result (F4-D2) e expansão para
  "módulo de OKR completo".
- Quadro de delivery, release e orçamento financeiro completo no Business
  Plan; estados de Initiative fora do MVP; quaisquer itens além do escopo
  aprovado do brief §10.
- Reabertura ou alteração do run `mvp` e de seus artefatos.

## 4. Atores

| Ator | Descrição nesta entrega |
|------|-------------------------|
| Admin | Opera a UI Admin: lista membros, cria usuários com papel, altera papéis e desativa membros (F1); executa o bootstrap documentado (F2) |
| Product Manager | Beneficiário da notificação de decisões pendentes; participa do piloto como decisor junto ao Admin |
| Contributor | Onboardado via F1; contribui com dados no Discovery (sem gestão de membros) |
| Viewer | Onboardado via F1; consulta sem alterar dados (sem gestão de membros) |
| Responsável pela medição | Executa o plano de medição de NFR-MVP-003 no ambiente produtivo (F6); responsável a definir — QO-002 |

Papéis do produto (herdados da specification `mvp` §4): `ADMIN`,
`PRODUCT_MANAGER`, `CONTRIBUTOR`, `VIEWER`. A restrição das operações de
gestão de membros ao `ADMIN` é derivada do contrato de identidade existente
(`POST /identity/users` é restrito a ADMIN — brief E4) e da definição do ator
Admin (`mvp` §4) — classificação DERIVED.

## 5. Pré-condições

- Plataforma do run `mvp` implementada e operante, com isolamento de
  workspace e contrato de identidade da `mvp` §18.1.6 vigente.
- Um workspace de piloto existente ou a ser criado conforme o runbook de
  bootstrap (REQ-P1-006).
- Para REQ-P1-009: ambiente produtivo definido e índices de banco criados
  (pré-requisito operacional do achado #5 da revisão independente).
- A equipe e as datas do piloto não estão definidas (QO-001); isso não
  bloqueia o desenvolvimento, mas bloqueia a medição das metas do piloto.

## 6. Requisitos Funcionais

> IDs estáveis novos desta entrega (`REQ-P1-###`). Os IDs `REQ-MVP-###` da
> specification `mvp` permanecem válidos e são referenciados, não
> renumerados. Observação do kit: o validador `validate_specification.py`
> reconhece apenas IDs `REQ-\d{3}`; este projeto adota IDs com sufixo de
> feature (precedente: `REQ-MVP-###` do run `mvp`, ver nota em
> `mvp/traceability.md` §1), com verificação manual na etapa `traceability`.

### F1 — Gestão de usuários/membros com UI Admin

- **REQ-P1-001** — Listagem de membros: o sistema deve permitir que um
  `ADMIN` liste os membros do workspace autorizado, com papel e situação
  (ativo/inativo) de cada membro, apenas do próprio workspace
  (isolamento de `REQ-MVP-001`/NFR-MVP-001).
  **Origem:** brief §6 F1 (A1 ampliada) e §10; decisão do PO Q2 (2026-12-22).
  **Classificação:** EXPLICIT.

- **REQ-P1-002** — Criação de usuário com papel: o sistema deve permitir que
  um `ADMIN` crie um usuário no workspace autorizado com um dos papéis
  existentes (`ADMIN`, `PRODUCT_MANAGER`, `CONTRIBUTOR`, `VIEWER` —
  specification `mvp` §4). Credenciais e segredos não devem chegar ao
  frontend (NFR-MVP-005).
  **Origem:** brief §6 F1 e §10; PO Q2. **Classificação:** EXPLICIT.

- **REQ-P1-003** — Alteração de papel: o sistema deve permitir que um
  `ADMIN` altere o papel de um membro do workspace autorizado; a alteração
  deve ser auditada (NFR-MVP-002) e passa a valer para as operações
  subsequentes do membro.
  **Origem:** brief §6 F1 e §10; PO Q2. **Classificação:** EXPLICIT.

- **REQ-P1-004** — Desativação de membro: o sistema deve permitir que um
  `ADMIN` desative um membro do workspace autorizado. A desativação não
  exclui dados fisicamente (consistente com `mvp` §18.1.5 — arquivamento
  apenas — e com a retenção de cinco anos da `mvp` §10); o membro desativado
  perde o acesso ao workspace e seus dados, histórico e auditoria são
  preservados.
  **Origem:** brief §10 ("desativação"); PO Q2. Perda de acesso e preservação
  de histórico: DERIVED do princípio de arquivamento (`mvp` §18.1.5) e de
  retenção. **Classificação:** EXPLICIT (desativação) + DERIVED (efeitos).

- **REQ-P1-005** — Extensão aditiva da superfície de identidade: as
  operações de gestão do F1 constituem extensão **aditiva** da superfície de
  identidade congelada na implementação (`mvp` §18.1.6), sem alterar claims
  existentes (roles, `workspace_ids`, fallback `FLUXIUM_DEFAULT_WORKSPACE_ID`)
  e sem quebrar os fluxos de autenticação/autorização existentes (emissão e
  refresh de token).
  **Origem:** brief §10; PO Q3 ("Sim — extensão aditiva, sem alterar claims
  existentes"). **Classificação:** EXPLICIT.

- **Convites por e-mail e SSO no F1:** subescopo candidato levantado na
  decisão do PO ("considerar td"), com concretização pendente — ver QO-003.
  Enquanto não concretizados, ficam fora do escopo desta entrega (seção 3.2).
  Fatos relevantes registrados no brief: não há infraestrutura de e-mail ativa
  no app (E6 — módulo legacy com SMTP propositalmente não montado) e a
  superfície OIDC existente exige decisão de segurança. Nenhuma decisão foi
  tomada por esta specification.

### F2 — Bootstrap do primeiro acesso

- **REQ-P1-006** — Runbook de bootstrap documentado: deve existir runbook
  documentado para o primeiro acesso, cobrindo (a) seed do primeiro `ADMIN`
  via IdentityService e (b) onboard dos demais membros da equipe via
  recursos de gestão do F1 (REQ-P1-001..REQ-P1-004). Os fluxos first-run e
  auto-registro (B2/B3) ficam fora (seção 3.2).
  **Origem:** brief §6 F2 (B1) e §10; PO Q1/Q4. **Classificação:** EXPLICIT.

### F3 — Notificações de decisões pendentes

- **REQ-P1-007** — Notificação in-app de decisões pendentes: o sistema deve
  expor, in-app apenas, a contagem de propostas `PENDING` não resolvidas por
  workspace, em contador/badge no shell da aplicação e na tela de propostas,
  para os papéis autorizados a decidir (RN-001: `ADMIN` e
  `PRODUCT_MANAGER`); a contagem deve refletir decisões realizadas e não deve
  vazar dados entre workspaces (NFR-MVP-001). A visibilidade restrita aos
  decisores é DERIVED de RN-001 e da `mvp` §12. Reutiliza a API existente de
  propostas; nenhuma infraestrutura nova de notificação é criada.
  **Origem:** brief §6 F3 (C1) e §10; PO Q5 ("in-app apenas; e-mail
  pós-piloto"). **Classificação:** EXPLICIT (escopo) + DERIVED (visibilidade
  por papel decisor).

### F5 — Business Plan na Detail view

- **REQ-P1-008** — Visão expandida do Business Plan na Initiative Detail: a
  Initiative Detail deve apresentar o conteúdo do Business Plan associado
  (incluindo o bloco 5W2H quando presente), em visão expandida, em adição ao
  Canvas existente; o conteúdo permanece versionado e auditável conforme
  REQ-MVP-012. Esta decisão fecha a pendência do implementation-plan `mvp`
  §15 item 2 e §18.5.
  **Origem:** brief §6 F5 e §10; PO Q6 ("Visão expandida na Detail — fecha a
  pendência do plano §15.2 com esta decisão", 2026-12-22).
  **Classificação:** EXPLICIT.

### F6 — Medição de NFR-MVP-003

- **REQ-P1-009** — Medição da NFR-MVP-003 (P95 ≤ 500 ms em operações sem IA):
  a entrega deve produzir um plano de medição e executá-lo, contemplando:
  (a) índices de banco de dados criados como pré-requisito (achado #5 da
  revisão independente); (b) 3 a 5 cenários representativos (listagens, CRUD
  de oportunidade, leitura do overview — brief F-1); (c) execução **sempre no
  ambiente produtivo** (decisão do PO Q7 — não Docker local); (d) relatório
  documentando ambiente, cenários e resultados P95; (e) a meta P95 ≤ 500 ms
  permanece como alvo de validação; (f) resultados desfavoráveis à meta
  devem ser comunicados ao PO sem suavização, podendo indicar "NFR não
  atingível no ambiente atual" em vez de nova feature (ressalva do Reviewer,
  brief §8). O responsável pela medição está a definir — QO-002.
  **Origem:** brief §6 F6 (F-1) e §10; PO Q7; revisão independente (achado
  #5). **Classificação:** EXPLICIT.

### Micro-ajustes da revisão independente `mvp`

- **REQ-P1-010** — Transição automática da Opportunity para `CONVERTED`: na
  criação de uma Initiative vinculada a uma Opportunity **em estado
  `QUALIFIED`**, o sistema deve transicionar automaticamente a Opportunity
  para o estado `CONVERTED`, sem apagar o histórico da oportunidade (RN-007);
  ver RN-P1-001. Se a Opportunity estiver em qualquer outro estado, o estado
  atual é mantido (nenhuma transição automática). A atualização manual de
  estado permanece disponível (a mudança é aditiva).
  **Origem:** revisão independente `mvp` item #6; PO Q9 ("Sim, entra como
  micro-ajuste"); clarification da máquina de estados por decisão do PO em
  2026-12-22 (opção "transicionar somente quando permitido").
  **Classificação:** EXPLICIT.

- **REQ-P1-011** — Filtro `proposal` na tela de auditoria: o filtro de
  recursos da tela de auditoria deve passar a incluir `proposal`, permitindo
  filtrar eventos de aprovação/rejeição de propostas da IA (hoje o filtro
  oferece apenas `readiness_assessment` e `initiative`, além de "todos os
  recursos").
  **Origem:** revisão independente `mvp` item #7; PO Q10 ("Sim, entra como
  micro-ajuste"). **Classificação:** EXPLICIT.

### F4 — Progresso dos Key Results (condicional)

- **REQ-P1-012** — Progresso dos Key Results na tela de OKR (alternativa D1
  do brief): **requisito condicional** — entra em vigor somente se o Product
  Owner confirmar (QO-004) o uso de OKRs como instrumento do piloto. Quando
  ativo, a tela de OKR existente deve apresentar o progresso de cada Key
  Result (valor atual em relação ao alvo), sem histórico/timeline (D2 fica
  fora). Quando não confirmado, o requisito não é ativado e fica fora do
  escopo da entrega, com registro da não aplicação na rastreabilidade.
  Correção de premissa registrada no brief (E8): a atualização de
  `current_value` já existe na API e no formulário; a lacuna é de
  visualização/agregação.
  **Origem:** brief §6 F4 e §10 ("Could: entra somente se o uso de OKRs for
  confirmado no piloto"); hipótese H4. **Classificação:** EXPLICIT
  (condicional).

## 7. Requisitos Não Funcionais

> Nenhum NFR novo é necessário nesta entrega. Os NFRs `NFR-MVP-001..010` da
> specification `mvp` §7 permanecem válidos e são referenciados, não
> renumerados. Aplicações relevantes para esta entrega:

- **NFR-MVP-001** (isolamento por workspace): aplica-se a todas as operações
  do F1 e à contagem de `PENDING` do F3.
- **NFR-MVP-002** (alterações auditáveis): criação de usuário, alteração de
  papel e desativação devem gerar eventos de auditoria.
- **NFR-MVP-003** (latência P95 ≤ 500 ms sem IA, sujeita a validação): alvo
  de validação do REQ-P1-009; a meta permanece conforme decisão do PO (Q7).
- **NFR-MVP-005** (segredos fora do frontend): aplica-se à criação de
  usuários do F1.
- **NFR-MVP-007** (CorrelationId/TraceId): aplica-se às novas operações.
- **NFR-MVP-010** (testes cobrindo regras, erros, isolamento e fluxos
  críticos): o F1 deve ser entregue com testes de autorização/isolamento no
  padrão estabelecido do backend (o padrão técnico — `require_roles`,
  tenant-scoped — será detalhado na Analysis/Implementation Plan; citado aqui
  como contexto do brief §7).

## 8. Regras de Negócio

> As regras `RN-001..007` da specification `mvp` §8 permanecem válidas e são
> referenciadas, não renumeradas. Em especial: **RN-001** (aprovação humana
> de propostas — base do gargalo tratado pelo F3), **RN-007** (conversão de
> Opportunity não apaga histórico — base do REQ-P1-010). Regra nova desta
> entrega:

- **RN-P1-001** — Na criação de uma Initiative vinculada a uma Opportunity
  **em estado `QUALIFIED`**, a Opportunity transiciona automaticamente para
  `CONVERTED` (única origem permitida pela máquina de estados do MVP); se a
  Opportunity estiver em outro estado (`NEW`, `DISCOVERY` etc.), o estado é
  mantido e nenhuma transição automática ocorre. A conversão não apaga o
  histórico da oportunidade (RN-001..007 seguem válidas; RN-007 permanece
  aplicável a esta transição).
  **Origem:** revisão independente `mvp` item #6; confirmação do PO (Q9,
  2026-12-22); clarification por decisão do PO em 2026-12-22 (conflito
  RN-P1-001 × máquina de estados registrado na análise §7, resolvido com a
  opção "transicionar somente quando permitido").
  **Classificação:** EXPLICIT.

## 9. Fluxos

### 9.1 Fluxo principal — gestão de membros (F1)

1. `ADMIN` acessa a área de administração do workspace (REQ-P1-001).
2. `ADMIN` lista os membros do workspace com papéis e situações (REQ-P1-001).
3. `ADMIN` cria um usuário com papel existente (REQ-P1-002).
4. `ADMIN` ajusta papéis conforme a necessidade da equipe (REQ-P1-003).
5. `ADMIN` desativa membros que não integram mais a equipe (REQ-P1-004).
6. Todas as operações são auditadas (NFR-MVP-002) e restritas ao workspace
   autorizado (NFR-MVP-001).

### 9.2 Fluxo alternativo — bootstrap do primeiro acesso (F2-B1)

1. Operador segue o runbook documentado e cria o primeiro `ADMIN` via seed
   do IdentityService (REQ-P1-006).
2. O primeiro `ADMIN` onboard os demais membros da equipe piloto pelos
   recursos de gestão do F1 (REQ-P1-001..REQ-P1-004).
3. A equipe inicia a jornada do produto conforme a specification `mvp` §9.1.

### 9.3 Fluxo principal — decisão de proposta pendente (F3-C1)

1. A IA gera uma proposta estruturada; a proposta nasce `PENDING` (RN-001).
2. `ADMIN`/`PRODUCT_MANAGER` visualizam a contagem de pendências no badge do
   shell e/ou na tela de propostas (REQ-P1-007).
3. O decisor abre a proposta e aprova ou rejeita pelo fluxo existente
   (REQ-MVP-008); a decisão não é feita por esta entrega.
4. A contagem de pendências é atualizada após a decisão (REQ-P1-007).

### 9.4 Fluxo alternativo — Business Plan na Detail (F5)

1. Usuário abre a Initiative Detail (REQ-P1-008).
2. A Detail apresenta a visão expandida do Business Plan (incluindo 5W2H
   quando presente), consistente com o conteúdo versionado e auditado
   (REQ-MVP-012).
3. O Canvas permanece disponível para edição conforme o fluxo existente.

### 9.5 Fluxo alternativo — conversão automática (micro-ajuste #6)

1. Usuário cria uma Initiative vinculada a uma Opportunity
   (REQ-MVP-006/RN-P1-001).
2. Se a Opportunity estiver em estado `QUALIFIED`, o sistema transiciona
   automaticamente para `CONVERTED` (REQ-P1-010), preservando o histórico
   (RN-007).
3. Se a Opportunity estiver em qualquer outro estado, o estado atual é
   mantido — nenhuma transição automática.
4. A atualização manual de estado de Opportunity permanece disponível.

### 9.6 Fluxo de medição — NFR-MVP-003 (F6)

1. Criar os índices de banco de dados (pré-requisito, achado #5).
2. Definir os 3–5 cenários representativos e documentar o ambiente (sempre o
   ambiente produtivo — decisão Q7).
3. Executar a medição com carga controlada e coletar P95 por cenário.
4. Emitir relatório com ambiente, cenários e resultados; entregar ao PO.
5. Se a meta P95 ≤ 500 ms não for atingida, comunicar sem suavização
   (REQ-P1-009).

### 9.7 Fluxos de erro e alternativa

- **Acesso não autorizado à gestão de membros:** papéis diferentes de
  `ADMIN` não acessam as operações do F1; o sistema rejeita sem revelar
  dados de outros workspaces (mesmo padrão de AC-MVP-001).
- **Tentativa cross-workspace:** tratamento conforme REQ-MVP-001/AC-MVP-001
  (erro de autorização ou recurso inexistente).
- **Convite por e-mail/SSO indisponíveis:** nesta entrega o onboard é feito
  pela criação direta pelo `ADMIN` (F1); convites por e-mail e SSO dependem
  de QO-003.
- **Proposta decidida por papel não autorizado:** fluxo existente de
  rejeição (REQ-MVP-008, RN-001) permanece sem alteração.
- **Medição fora do ambiente produtivo:** não é aceita como evidência para a
  validação de NFR-MVP-003 (decisão do PO Q7); o relatório deve documentar o
  ambiente.

## 10. Dados

Modelo conceitual (sem schema físico; detalhes na Analysis/Implementation
Plan):

- **Membro** (novo para a superfície de gestão): usuário, papel, workspace,
  situação (ativo/inativo), datas de criação e da última alteração, autor da
  alteração (via auditoria).
- **Proposta AI** (existente): estado `PENDING`/`APPROVED`/`REJECTED`; a
  contagem de pendências do F3 é derivada das propostas `PENDING` não
  resolvidas por workspace (dado derivado, não novo registro).
- **Business Plan** (existente): conteúdo 5W2H opcional, versionado e
  auditável, associado à Initiative; a Detail passa a apresentá-lo em visão
  expandida.
- **Key Result** (existente): `target` e `current_value`; a visualização de
  progresso (REQ-P1-012, condicional) agrega valores existentes.
- **Evento de auditoria** (existente): passa a cobrir as operações de
  gestão de membros (criação, alteração de papel, desativação) e a telas de
  auditoria com novo filtro de recurso `proposal`.

## 11. Estados

- **Membro** (nova dimensão de estado da superfície de gestão):
  - `ATIVO` — membro com acesso ao workspace;
  - `DESATIVADO` — membro sem acesso; dados/histórico preservados.
  Transição: `ATIVO -> DESATIVADO` (REQ-P1-004); sem remoção física.
- **Opportunity** (specification `mvp` §11, inalterada):
  `NEW -> DISCOVERY -> QUALIFIED | REJECTED -> CONVERTED`. Novidade: `CONVERTED`
  também é alcançado automaticamente na criação da Initiative vinculada
  quando a Opportunity está `QUALIFIED` (RN-P1-001); a máquina de estados
  existente não é alterada, além da atualização manual.
- **Proposta AI** (existente): `PENDING`, `APPROVED`, `REJECTED` — sem
  alteração de estados nesta entrega; o F3 apenas as expõe em contagem.

## 12. Permissões

| Ação | Papel | Observação |
|------|-------|------------|
| Listar membros do workspace | `ADMIN` | DERIVED do contrato existente (brief E4) e `mvp` §4 |
| Criar usuário com papel | `ADMIN` | Idem; NFR-MVP-005 (segredos fora do frontend) |
| Alterar papel de membro | `ADMIN` | DERIVED; operação auditada |
| Desativar membro | `ADMIN` | DERIVED; sem exclusão física (`mvp` §18.1.5) |
| Visualizar contagem de propostas `PENDING` | `ADMIN`, `PRODUCT_MANAGER` | DERIVED de RN-001 e `mvp` §12 (papéis decisores) |
| Aprovar/rejeitar proposta | `ADMIN`, `PRODUCT_MANAGER` | Existente (REQ-MVP-008) — sem alteração |

Papéis `CONTRIBUTOR` e `VIEWER` não recebem operações de gestão de membros
(comportamento existente preservado).

## 13. Integrações

- **Nenhuma integração externa nova** no pacote aprovado (brief §7): tudo
  dentro do stack existente.
- **Superfície de identidade:** extensão aditiva do contrato já adotado
  (`mvp` §18.1.6), sem alterar claims existentes (REQ-P1-005).
- **Convites por e-mail e SSO:** pendentes de concretização (QO-003). Se
  concretizados, configuram novas integrações (provedor de e-mail com
  infraestrutura ativa — hoje inexistente, brief E6 — e/ou provedor de
  identidade externo) a serem analisadas na etapa de Analysis, com decisão de
  segurança.
- **Provider de IA:** sem alteração (Ollama local e regras do domínio
  conforme NFR-MVP-008).

## 14. Critérios de Aceite

> IDs estáveis novos (`AC-P1-###`). Cada critério referencia ao menos um
> requisito; testes serão vinculados na etapa `traceability` do run.

- **AC-P1-001** — `ADMIN` lista os membros do próprio workspace com papel e
  situação; membros de outros workspaces não são listados nem acessíveis
  (padrão de isolamento de AC-MVP-001) (REQ-P1-001, REQ-P1-005).
- **AC-P1-002** — Papéis diferentes de `ADMIN` não acessam as operações de
  gestão de membros (UI e API); a tentativa é rejeitada sem revelar dados de
  outros workspaces (REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004).
- **AC-P1-003** — A criação de usuário com papel válido é concluída, o
  usuário aparece na listagem com papel e workspace corretos; papel
  inexistente ou duplicidade são rejeitados com erro adequado (REQ-P1-002).
- **AC-P1-004** — A alteração de papel é auditada e passa a ser aplicada nas
  operações subsequentes do membro sob o novo papel (REQ-P1-003).
- **AC-P1-005** — Membro desativado perde o acesso ao workspace; dados,
  histórico e auditoria são preservados; não há exclusão física (REQ-P1-004).
- **AC-P1-006** — A extensão da superfície de identidade é aditiva: claims
  existentes não mudam e os fluxos de emissão/refresh de token continuam
  operando sem alteração após a extensão (REQ-P1-005).
- **AC-P1-007** — O runbook de bootstrap existe, está documentado e é
  executável: o primeiro `ADMIN` é criado conforme o runbook e os demais
  membros são onboardados via F1, sem passos manuais fora do documento
  (REQ-P1-006).
- **AC-P1-008** — `ADMIN`/`PRODUCT_MANAGER` visualizam a contagem de
  propostas `PENDING` não resolvidas no shell e na tela de propostas, por
  workspace; a contagem é atualizada após decisões; não há vazamento entre
  workspaces (REQ-P1-007).
- **AC-P1-009** — A Initiative Detail apresenta o Business Plan (incluindo
  5W2H quando presente) em visão expandida, consistente com o conteúdo
  versionado e auditável; o Canvas permanece disponível (REQ-P1-008,
  REQ-MVP-012).
- **AC-P1-010** — O plano de medição está documentado (índices criados,
  cenários representativos, ambiente produtivo) e o relatório é entregue ao
  PO com P95 por cenário; a meta P95 ≤ 500 ms é validada ou o desvio é
  comunicado sem suavização (REQ-P1-009, NFR-MVP-003).
- **AC-P1-011** — Na criação de uma Initiative vinculada a uma Opportunity
  `QUALIFIED`, a Opportunity transiciona automaticamente para `CONVERTED`; o
  histórico é preservado (RN-007), a atualização manual de estado continua
  disponível e, para Opportunities em outros estados, o estado atual é
  mantido (REQ-P1-010, RN-P1-001).
- **AC-P1-012** — O filtro de recursos da tela de auditoria inclui
  `proposal` e exibe os eventos de aprovação/rejeição de propostas (REQ-P1-011).
- **AC-P1-013** — (Condicional) Confirmado o uso de OKRs no piloto (QO-004),
  a tela de OKR apresenta o progresso (atual/alvo) de cada Key Result; não
  confirmado, o requisito não é ativado e a não aplicação é registrada na
  rastreabilidade (REQ-P1-012).

## 15. Impactos

### 15.1 Funcionalidades e superfícies afetadas

- **Superfície de identidade (backend):** extensão aditiva para listagem,
  criação, alteração de papel e desativação (REQ-P1-001..REQ-P1-005); claims
  existentes inalterados.
- **Opportunity:** mudança de comportamento na criação de Initiative
  (transição automática para `CONVERTED` apenas quando a Opportunity está
  `QUALIFIED`) — ver compatibilidade abaixo.
- **Tela de auditoria:** novo filtro `proposal` (aditivo).
- **Initiative Detail:** nova visão expandida do Business Plan (aditivo;
  Canvas mantido).
- **Shell/navegação e tela de propostas:** nova contagem de pendências (F3).
- **Tela de OKR:** mudança condicional (REQ-P1-012, somente se QO-004 for
  confirmado).
- **Operação:** novo runbook de bootstrap (F2) e nova atividade de medição de
  desempenho no ambiente produtivo (F6).

### 15.2 Compatibilidade — transição automática de Opportunity (micro-ajuste #6)

- **Comportamento anterior:** `CONVERTED` era alcançável apenas por
  atualização manual de estado; a criação de Initiative apenas referenciava a
  Opportunity (revisão independente `mvp` item #6).
- **Novo comportamento:** a criação de Initiative vinculada transiciona a
  Opportunity automaticamente para `CONVERTED` **somente quando a
  Opportunity está em estado `QUALIFIED`** (RN-P1-001, decisão do PO em
  2026-12-22); nos demais estados, o estado é mantido.
- **Impacto:** histórico preservado (RN-007); atualização manual permanece;
  testes e integrações existentes que verificam o estado da Opportunity após
  a criação da Initiative devem ser revistos na Analysis/Implementation Plan;
  nenhuma perda de dados é esperada.

## 16. Alternativas de Produto e Decisões

Decisões registradas com o Product Owner (`tiagoBarbano`), 2026-12-22
(brief §9); esta specification apenas as consolida:

| Item | Alternativas consideradas | Decisão do PO | Fonte |
|------|---------------------------|---------------|-------|
| F1 escopo | A1 mínima (listar/criar/alterar papel) vs escopo completo | **Escopo completo** (listar, criar com papel, alterar papel, desativação); convites por e-mail e SSO a concretizar | Q1/Q2 |
| F1 superfície de identidade | Congelar vs estender | **Extensão aditiva autorizada**, sem alterar claims existentes | Q3 |
| F2 bootstrap | B1 runbook vs B2 first-run vs B3 auto-registro | **B1** (runbook + onboard via F1); B2/B3 depois, com decisão de segurança | Q4 |
| F3 notificação | C1 in-app vs C2 in-app+e-mail vs C3 nada | **C1 in-app apenas**; e-mail pós-piloto | Q5 |
| F4 progresso KRs | D1 barra current/target vs D2+histórico vs D3 nada | **Condicional**: D1 somente se OKRs confirmados no piloto (QO-004) | brief §10 / H4 |
| F5 Business Plan | E-1 somente Canvas vs E-2 visão expandida na Detail | **E-2 — visão expandida na Detail**; fecha plano §15.2/§18.5 | Q6 |
| F6 ambiente de medição | Docker local vs ambiente produtivo | **Sempre o ambiente produtivo**; meta P95 ≤ 500 ms permanece; responsável a definir (QO-002) | Q7 |
| F7 busca/filtros | G1 nada vs G2 pós-piloto | **Fora desta entrega**; reavaliar pós-piloto com evidência de volume | brief §10 |
| Micro-ajustes #6/#7 | Manter agendados vs entrar | **Entram** como micro-ajustes da entrega | Q9/Q10 |

## 17. Riscos, Limites e Mitigações Funcionais

- **F1 amplia a superfície administrativa** (risco de escalação de
  privilégio/atribuição indevida de papel). Mitigações confirmadas: extensão
  aditiva sem alterar claims (Q3); testes de autorização/isolamento no padrão
  do backend (NFR-MVP-010); avaliação de segurança (`sdd-security`) antes da
  implementação, conforme recomendação do Reviewer (brief §8) e
  `sdd/docs/ai/instructions.md`.
- **Escopo do F1 crescer** para "gestão completa de usuários" (risco
  apontado pelo Reviewer). Mitigação: limites explícitos (REQ-P1-001..005) e
  portão de decisão QO-003 para convites/SSO.
- **Ruído de notificação** (F3). Mitigação: contagem limitada a propostas
  `PENDING` não resolvidas e restrita aos papéis decisores.
- **F6 pode invalidar a hipótese de viabilidade:** medição no ambiente
  produtivo pode indicar NFR não atingível no ambiente atual; a conclusão deve
  ser comunicada ao PO sem suavização (ressalva do Reviewer, brief §8).
  Dependências: ambiente produtivo definido e responsável a definir (QO-002).
- **Piloto não agendado/definido** (QO-001): a entrega pode ser planejada e
  implementada, mas a medição das metas do piloto (≥5 oportunidades, ≥3
  Discovery) depende da execução do piloto.
- **Ausência de evidência de usuário direto** (ressalva DQF, brief §8): as
  features apoiam hipóteses H1–H4; o piloto próprio é o experimento de
  validação.
- **F4 condicional sem confirmação:** evitar construir visualização de OKRs
  não usada; ativação somente via QO-004.
- **Limites:** esta entrega não altera regras de negócio do MVP (RN-001..007
  permanecem), não reabre o run `mvp` e não cria aprovação.

## 18. Questões em Aberto

| Questão | Responsável | Status |
|---------|-------------|--------|
| **QO-001** — Piloto: data de início/fim, equipe e como as metas (≥5 oportunidades registradas, ≥3 Discovery concluídas) serão medidas (herdada de Q8 do brief §9; nada definido até 2026-12-22) | Product Owner (`tiagoBarbano`) | `aberta` |
| **QO-002** — Medição de NFR-MVP-003 no ambiente produtivo: quem é o responsável (herdada de Q7 do brief §9; ambiente já decidido pelo PO) | Product Owner (`tiagoBarbano`) | `aberta` |
| **QO-003** — F1: concretização de convites por e-mail e SSO — infraestrutura disponível (não há SMTP ativo no app — brief E6) e decisão de segurança; enquanto não decididos, ficam fora do escopo (seção 3.2) | Product Owner (`tiagoBarbano`), com avaliação de segurança | `aberta` |
| **QO-004** — Confirmação do uso de OKRs como instrumento do piloto: condição para ativar REQ-P1-012 (hipótese H4 do brief). Resolvida em 2026-12-22: PO confirmou uso de OKRs, F4 ativado (commit `432eadf`, traceability §4) | Product Owner (`tiagoBarbano`) | `resolvida` |

## 19. Rastreabilidade

> Matriz critério → requisito → teste. A coluna de testes será preenchida na
> etapa `traceability` do run SDD (marcadores `SDD:` no código/testes).
> Observação do kit (mesmo precedente do run `mvp`, ver `mvp/traceability.md`
> §1): o validador reconhece apenas IDs `REQ-\d{3}`; os IDs desta entrega são
> `REQ-P1-\d{3}`/`AC-P1-\d{3}`, com verificação manual na etapa de
> rastreabilidade.

### 19.1 Critérios → Requisitos

| Critério | Requisito | Teste | Status |
|----------|-----------|-------|--------|
| AC-P1-001 | REQ-P1-001, REQ-P1-005 | pendente | `pendente` |
| AC-P1-002 | REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004 | pendente | `pendente` |
| AC-P1-003 | REQ-P1-002 | pendente | `pendente` |
| AC-P1-004 | REQ-P1-003 | pendente | `pendente` |
| AC-P1-005 | REQ-P1-004 | pendente | `pendente` |
| AC-P1-006 | REQ-P1-005 | pendente | `pendente` |
| AC-P1-007 | REQ-P1-006 | pendente | `pendente` |
| AC-P1-008 | REQ-P1-007 | pendente | `pendente` |
| AC-P1-009 | REQ-P1-008, REQ-MVP-012 | pendente | `pendente` |
| AC-P1-010 | REQ-P1-009, NFR-MVP-003 | pendente | `pendente` |
| AC-P1-011 | REQ-P1-010, RN-P1-001 | pendente | `pendente` |
| AC-P1-012 | REQ-P1-011 | pendente | `pendente` |
| AC-P1-013 | REQ-P1-012 (condicional) | pendente | `pendente` |

### 19.2 Requisitos → Fontes

| Requisito | Fonte |
|-----------|-------|
| REQ-P1-001..REQ-P1-005 | Brief §6 F1, §9 (Q2/Q3), §10 |
| REQ-P1-006 | Brief §6 F2 (B1), §9 (Q4), §10 |
| REQ-P1-007 | Brief §6 F3 (C1), §9 (Q5), §10 |
| REQ-P1-008 | Brief §6 F5, §9 (Q6), §10; implementation-plan `mvp` §15 item 2 e §18.5 |
| REQ-P1-009 | Brief §6 F6 (F-1), §9 (Q7), §10; revisão independente `mvp` achado #5 |
| REQ-P1-010 / RN-P1-001 | Revisão independente `mvp` item #6; brief §9 (Q9) |
| REQ-P1-011 | Revisão independente `mvp` item #7; brief §9 (Q10) |
| REQ-P1-012 | Brief §6 F4 (D1), §10 (condicional), hipótese H4 |

## 20. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | Criação do rascunho a partir do Discovery Brief v0.2 aprovado (`APPROVED_FOR_DELIVERY`, decisão do PO `tiagoBarbano` em 2026-12-22), da baseline `mvp` (specification, implementation-plan §15.2/§18.5) e dos micro-ajustes #6/#7 da revisão independente; questões em aberto QO-001..QO-004 registradas; nenhum gate ou aprovação criado | PRD Writer (agente) via sessão orquestradora |
| 2026-12-22 | Clarification do micro-ajuste #6 conforme decisão do PO (opção "transicionar somente quando permitido", resolvendo o conflito RN-P1-001 × máquina de estados da análise §7): REQ-P1-010, RN-P1-001, AC-P1-011 e §15.2 passam a condicionar o auto-`CONVERTED` a Opportunity em estado `QUALIFIED`; máquina de estados do MVP inalterada | tiagoBarbano (PO) via conversa, registrado pelo orquestrador |
| 2026-12-23 | Correção documental (DOC-01 do backlog): §18 QO-004 marcada como `resolvida` — PO confirmou uso de OKRs em 2026-12-22 e F4 foi ativado (commit `432eadf`, traceability §4); sem alteração de requisitos, regras ou escopo | tiagoBarbano (PO) via conversa, registrado pelo orquestrador |
