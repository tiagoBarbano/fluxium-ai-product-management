# Dados de teste — piloto Fluxium AI Product Management

Gerados em 2026-12-24 para cadastro manual no front end (`http://localhost:3000`).
Alinhados às metas do piloto (MVP §18.1.7): **1 equipe piloto, ≥5 oportunidades,
≥3 discoveries concluídos**. Todos os valores são fictícios (teste).

## Ordem de cadastro (respeitar dependências de IDs)

1. Produto → 2. OKRs (objetivos + KRs) → 3. Oportunidades → 4. Problemas de
negócio → 5. Evidências → 6. Hipóteses → 7. Sessões de discovery (iniciar,
preencher contexto, enviar mensagens, concluir) → 8. Iniciativas → 9. Readiness.

Os IDs são gerados pelo backend; copie o ID criado ao cadastrar itens que o
referenciam (oportunidade → produto/objetivos; iniciativa → produto/problema/
hipóteses/objetivos/evidências).

---

## 1. Produto (Workspace → Products)

| Campo | Valor |
|---|---|
| Name | Fluxium Product Management |
| Description | Plataforma de gestão de produto com fluxo SDD: descoberta, problemas de negócio, hipóteses, evidências, iniciativas e readiness. |
| Vision | Ser a camada de gestão de produto que transforma pedidos fragmentados em iniciativas prontas para entrega, com rastreabilidade completa. |

---

## 2. OKRs (Workspace → OKRs)

### Objetivo 1 — O1
| Campo | Valor |
|---|---|
| Title | Validar o fluxo de descoberta com a equipe piloto |
| Description | Conduzir ao menos 3 discoveries completos com a equipe piloto, validando o fluxo problema → hipótese → evidência → iniciativa. |
| Product | Fluxium Product Management (selecionar) |
| Cycle | 2026-Q4 |

Key Results:
| Metric | Target | Due date | Current | Unit |
|---|---|---|---|---|
| Discoveries concluídos | 3 | 2026-12-31 | 0 | sessões |
| Oportunities registradas | 5 | 2026-12-31 | 0 | oportunidades |

### Objetivo 2 — O2
| Campo | Valor |
|---|---|
| Title | Estabelecer readiness confiável para iniciativas priorizadas |
| Description | Avaliar readiness das iniciativas priorizadas com as 8 dimensões e confidence documentada. |
| Product | Fluxium Product Management (selecionar) |
| Cycle | 2026-Q4 |

Key Results:
| Metric | Target | Due date | Current | Unit |
|---|---|---|---|---|
| Iniciativas com assessment completo | 2 | 2026-12-31 | 0 | iniciativas |
| Score médio de readiness | 60 | 2026-12-31 | 0 | pontos |

---

## 3. Oportunidades (Workspace → Opportunities)

Cadastrar 5. Associar produtos/objetivos aos IDs criados.

| # | Title | Description |
|---|---|---|
| OP-1 | Centralização de pedidos de produto | Equipe de produto recebe pedidos por e-mail, planilha e chat; não há visão única de status e priorização. |
| OP-2 | Rastreabilidade requisito → entrega | Times relatam perda de rastreabilidade entre o pedido original e a funcionalidade entregue; auditoria manual consome horas. |
| OP-3 | Onboarding de novos membros do time | Novos membros levam ~2 semanas para entender o fluxo de produto; documentação está desatualizada. |
| OP-4 | Priorização baseada em evidência | Decisões de priorização dependem de opinião; faltam dados de evidência e impacto estimado por problema. |
| OP-5 | Métricas de adoção da plataforma | Não há visibilidade de quanto o time usa o próprio fluxo (descobertas concluídas, initiatives prontas, tempo de ciclo). |

---

## 4. Problemas de negócio (dentro da oportunidade OP-1 ou OP-4)

| Campo | BP-1 | BP-2 | BP-3 |
|---|---|---|---|
| Description | Pedidos de produto chegam por três canais sem triagem única, gerando duplicidade e esquecimento. | Decisões de priorização sem base de evidência; stakeholders discordam do critério. | Time gasta ~4h/semana consolidando status manual para a revisão quinzenal. |
| Audience | Equipe de produto (PMs e leads) | Stakeholders e liderança de produto | Equipe de produto e liderança |
| Reported impact | 30% dos pedidos sem retorno ao solicitante em 5 dias | 2 revertem decisão por falta de dados na revisão quinzenal | 16h/mês em consolidação manual |
| Estimated impact | Reduzir sem retorno para <10% | Reduzir reversões para ≤1 | Reduzir consolidação para <2h/mês |

---

## 5. Evidências (Evidences)

| # | Type | Origin | Description | Source/Reference |
|---|---|---|---|---|
| EV-1 | INTERVIEW | MANUAL | Entrevista com PM sênior: pedidos chegam por 3 canais; triagem manual consome 2h/dia. | Entrevista interna, 2026-12-18 |
| EV-2 | ANALYTICS | OBSERVED | Planilha de pedidos: 42% dos itens criados há >30 dias sem atualização de status. | Planilha de pedidos (out/nov/2026) |
| EV-3 | SUPPORT | MANUAL | 7 tickets de stakeholders pedindo visibilidade de status de pedidos. | Fila de suporte, nov–dez/2026 |
| EV-4 | RESEARCH | MANUAL | Benchmark: ferramentas de gestão de produto com fluxo de discovery estruturado reduzem tempo de triagem em ~40%. | Pesquisa de mercado, dez/2026 |

Vincular EV-1/EV-2 ao BP-1 e EV-3 ao BP-2 quando o formulário permitir
(`problem_id`); senão, cadastrar sem vínculo e associar depois na iniciativa.

---

## 6. Hipóteses (Hypotheses)

| # | Statement | Expected behavior | Expected outcome | Confidence |
|---|---|---|---|---|
| H-1 | Se houver canal único de entrada de pedidos, a equipe triará 100% dos pedidos em até 1 dia. | Solicitantes registram pedido no fluxo; PM tria no mesmo dia. | <10% dos pedidos sem retorno em 5 dias. | 0.7 |
| H-2 | Se decisões usarem evidências vinculadas ao problema, reversões de priorização cairão. | Priorização cita evidências; revisão quinzenal valida com dados. | ≤1 reversão por trimestre. | 0.6 |
| H-3 | Se o status for consolidado automaticamente, a revisão quinzenal levará <2h. | Relatório gerado a partir dos dados do fluxo. | 16h/mês → <2h/mês. | 0.8 |

---

## 7. Sessões de discovery (Opportunity detail → Discovery)

Concluir **3 sessões** (meta do piloto). Para cada: iniciar sessão → preencher
contexto → enviar 2–3 mensagens → concluir.

### DS-1 (OP-1 — Centralização de pedidos)
Contexto:
| Campo | Valor |
|---|---|
| Affected audience | Equipe de produto (PMs e leads) |
| Observed problem | Pedidos chegam por e-mail, planilha e chat sem triagem única |
| Occurrence | Contínuo; picos no início do mês |
| Reported impact | 30% dos pedidos sem retorno em 5 dias |
| Mentioned evidence | EV-1 (entrevista), EV-2 (analytics) |
| Expected outcome | Canal único com triagem em ≤1 dia |
| Measurement | % de pedidos sem retorno em 5 dias |
| Open questions | Qual canal migrar primeiro? Como notificar solicitantes? |

Mensagens:
1. "PM relata que a planilha de pedidos é a fonte oficial, mas 3 canais alimentam cópias diferentes."
2. "Solicitantes não sabem onde acompanhar o status; isso gera novos tickets."
3. "Hipótese H-1 parece suportada por EV-1 e EV-2; falta validar com o time de suporte."

### DS-2 (OP-4 — Priorização baseada em evidência)
Contexto:
| Campo | Valor |
|---|---|
| Affected audience | Stakeholders e liderança |
| Observed problem | Priorização por opinião; evidências não vinculadas ao problema |
| Occurrence | Revisão quinzenal |
| Reported impact | 2 decisões revertidas por falta de dados |
| Mentioned evidence | EV-3 (suporte), EV-4 (pesquisa) |
| Expected outcome | Priorização com evidências vinculadas |
| Measurement | Reversões por trimestre |
| Open questions | Quem valida a evidência? Qual o mínimo aceitável? |

Mensagens:
1. "Liderança pediu critério explícito de priorização; hoje é verbal."
2. "EV-4 indica ganho de ~40% em tempo de triagem com fluxo estruturado."
3. "H-2 conecta-se diretamente ao BP-2; validar com a liderança na próxima revisão."

### DS-3 (OP-5 — Métricas de adoção)
Contexto:
| Campo | Valor |
|---|---|
| Affected audience | Equipe de produto e liderança |
| Observed problem | Sem visibilidade de adoção do próprio fluxo |
| Occurrence | Mensal |
| Reported impact | Impossível demonstrar valor do fluxo |
| Mentioned evidence | EV-2 (analytics parcial) |
| Expected outcome | Dashboard de adoção (descobertas, initiatives, ciclo) |
| Measurement | Discoveries concluídos/semana; initiatives prontas |
| Open questions | Quais métricas são acionáveis? Qual a cadência de revisão? |

Mensagens:
1. "Métricas atuais exigem consolidação manual; dados já existem no banco."
2. "Definir 3 métricas acionáveis: discoveries concluídos, initiatives prontas, tempo médio de ciclo."
3. "Proposta: relatório automático quinzenal a partir dos dados do fluxo."

---

## 8. Iniciativas (Initiatives)

| Campo | IN-1 | IN-2 |
|---|---|---|
| Title | Canal único de entrada e triagem de pedidos | Priorização baseada em evidência |
| Objective | Centralizar pedidos e garantir triagem em ≤1 dia, reduzindo pedidos sem retorno para <10%. | Vincular evidências aos problemas e reduzir reversões de priorização para ≤1/trimestre. |
| Scope | Entrada única de pedidos, triagem pelo PM, notificação ao solicitante, status visível. | Tela de priorização com evidências vinculadas, critérios explícitos, trilha de auditoria. |
| Product | Fluxium Product Management | Fluxium Product Management |
| Problem | BP-1 | BP-2 |
| Hypotheses | H-1 | H-2 |
| Objectives | O1 | O1 |
| Evidence | EV-1, EV-2 | EV-3, EV-4 |
| Out of scope | Migração histórica de planilhas; integração com e-mail externo. | Machine learning para sugestão de prioridade. |

---

## 9. Readiness (Readiness → assessment da iniciativa)

Preencher as 8 dimensões (score 0–100 + justificativa) para IN-1:

| Dimensão | Score | Justificativa |
|---|---|---|
| problem | 80 | BP-1 bem descrito; impacto reportado por 3 fontes (EV-1/2/3). |
| evidence | 75 | 2 evidências diretas + 1 indireta; falta amostra maior de tickets. |
| hypothesis | 70 | H-1 formulada e testável; validação pendente com suporte. |
| value | 70 | Redução de 30%→<10% sem retorno; valor claro para solicitantes. |
| kpi | 65 | Métrica definida (% sem retorno em 5 dias); baseline parcial. |
| scope | 85 | Escopo e out-of-scope explícitos; dependência de notificação externa removida. |
| ux | 60 | Fluxo de entrada simples; notificação ao solicitante a desenhar. |
| technical_discovery | 55 | Sem POC técnica; viável com stack atual, validação pendente. |

Campos do assessment:
| Campo | Valor |
|---|---|
| Confidence | 0.7 |
| Context version | mvp-v2 |
| Missing information | Amostra de tickets de suporte; decisão de canal de notificação |
| Open questions | Qual canal migrar primeiro? Como medir o baseline de retorno? |

---

## Observações

- Valores fictícios; não contêm dados reais de clientes.
- `api_key` do provedor Strata já cadastrada (`strata-local`); não recriar.
- Sessões de discovery concluídas contam para a meta do piloto (≥3).
- Se algum formulário rejeitar um campo, o schema de backend aplicável está em
  `backend/app/features/<feature>/schemas/requests.py`.