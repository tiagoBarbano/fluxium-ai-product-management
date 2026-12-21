# PDRF — Product Discovery & Refinement Framework
## Pacote de agentes para Atlassian Rovo

Este pacote reúne a arquitetura de agentes PDRF discutida para apoiar um processo de Product Discovery e a atuação de um Discovery Product Manager.

### Importante sobre a origem do conteúdo
- A arquitetura, os nomes dos agentes, suas responsabilidades, o fluxo e os princípios de governança foram recuperados do contexto da conversa anterior.
- O prompt do **Intake Analyst** foi recuperado com maior precisão.
- Os demais prompts deste pacote são **reconstruções funcionais**, elaboradas a partir das responsabilidades e limites da arquitetura recuperada. Não devem ser tratados como transcrições literais dos prompts originais.
- Recomenda-se validar e versionar o conteúdo antes de publicar os agentes no Rovo.

### Estrutura
- `agents/`: instruções individuais para os 11 agentes.
- `architecture/`: arquitetura, fluxo, governança e matriz inicial de ferramentas.
- `templates/`: modelos de saída e critérios comuns.

### Agentes
1. [PDRF — Product Discovery Manager](agents/product-discovery-manager.md) (orquestrador)
2. [Intake Analyst](agents/intake-analyst.md)
3. [Problem Analyst](agents/problem-analyst.md)
4. [Business Analyst](agents/business-analyst.md)
5. [Evidence Analyst](agents/evidence-analyst.md)
6. [Hypothesis Analyst](agents/hypothesis-analyst.md)
7. [Solution Analyst](agents/solution-analyst.md)
8. [Technical Analyst](agents/technical-analyst.md)
9. [DQF Assessor](agents/dqf-assessor.md)
10. [Discovery Reviewer](agents/discovery-reviewer.md)
11. [Story Refinement Agent](agents/story-refinement-agent.md)

### Princípios de uso
- Agentes analisam, estruturam e recomendam; não substituem decisões humanas.
- O Product Owner mantém autoridade sobre aprovação, priorização e direcionamento.
- Nenhum agente deve criar ou alterar itens no Jira sem autorização explícita e permissões adequadas.
- A transição para Delivery depende de aprovação explícita do Product Owner.
- Toda saída deve distinguir fatos, hipóteses, inferências, riscos e recomendações.

### Como cadastrar no Rovo
Para cada arquivo em `agents/`, utilize:
- **Name:** título do arquivo.
- **Instructions:** conteúdo a partir de `## Role`.
- **Trigger / Description:** seção `## When to use`.
- **Tools:** conceder somente as ferramentas necessárias, conforme `architecture/tool-permissions.md`.

A disponibilidade e os nomes exatos das ferramentas podem variar conforme a configuração do Rovo e as permissões do site Atlassian.
