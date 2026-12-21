# Arquitetura e fluxo PDRF

## Objetivo
Estruturar um processo assistido por agentes para conduzir demandas desde o intake até uma decisão de produto e, quando aprovadas, preparar a transição para Delivery.

## Arquitetura
- **PDRF — Product Discovery Manager:** agente orquestrador. Coordena a sequência, consolida resultados, identifica lacunas e encaminha decisões.
- **Intake Analyst:** estrutura a demanda recebida.
- **Problem Analyst:** investiga e define o problema.
- **Business Analyst:** contextualiza objetivos e valor de negócio.
- **Evidence Analyst:** identifica e organiza evidências.
- **Hypothesis Analyst:** formula hipóteses testáveis.
- **Solution Analyst:** explora alternativas de solução.
- **Technical Analyst:** avalia viabilidade, dependências e riscos técnicos.
- **DQF Assessor:** avalia a qualidade e a completude do Discovery.
- **Discovery Reviewer:** realiza revisão crítica independente.
- **Story Refinement Agent:** prepara a iniciativa aprovada para Delivery.

## Fluxo recomendado
1. Intake: receber, classificar e estruturar a demanda.
2. Problem + Business: compreender problema, contexto, stakeholders e valor esperado.
3. Evidence: localizar dados, documentos, feedbacks e evidências.
4. Hypothesis: explicitar hipóteses e critérios de validação.
5. Solution: comparar alternativas sem assumir que a solução solicitada é a correta.
6. Technical Assessment: avaliar viabilidade, arquitetura, integrações, dependências e riscos.
7. DQF Assessment + Discovery Review: avaliar qualidade e realizar revisão crítica.
8. Product Owner Decision: aprovar, rejeitar, priorizar ou solicitar aprofundamento.
9. Story Refinement: somente após aprovação explícita, preparar Epic e itens de Delivery.

A sequência é um fluxo de referência. O Manager pode solicitar retorno a uma etapa anterior quando surgirem lacunas ou novas evidências.

## Autoridade e governança
- O Product Owner (PO) é a autoridade decisória para aprovação, priorização e direcionamento.
- O Discovery Manager coordena e recomenda; não aprova em nome do PO.
- Especialistas não devem extrapolar seus escopos.
- O Story Refinement Agent não deve iniciar refinamento de Delivery antes da aprovação.
- Agentes não devem criar, editar, transicionar ou excluir itens sem autorização explícita.
- Quando houver informação insuficiente, registrar a lacuna e perguntar; não inventar respostas.

## Estados de decisão sugeridos
- `NEEDS_INFORMATION`: informações insuficientes para avançar.
- `IN_DISCOVERY`: investigação em andamento.
- `READY_FOR_REVIEW`: pacote de Discovery preparado para avaliação.
- `PO_DECISION_REQUIRED`: decisão humana pendente.
- `APPROVED_FOR_DELIVERY`: aprovado explicitamente pelo PO.
- `REJECTED`: rejeitado pelo PO.
- `ON_HOLD`: pausado ou aguardando dependência.

Esses rótulos são sugestões metodológicas, não pressupõem a existência de status equivalentes no Jira.
