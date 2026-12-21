# Matriz inicial de ferramentas e permissões

Princípio: começar com acesso mínimo, predominantemente de leitura. Ajustar conforme as ferramentas efetivamente disponíveis no Rovo.

| Agente | Ferramentas sugeridas | Permissão inicial |
|---|---|---|
| Product Discovery Manager | Search JQL, Get Work Item Details, Search Confluence, Write PRD, Create Action Plan | Leitura; criação de documentos somente com autorização |
| Intake Analyst | Search JQL, Get Work Item Details | Leitura |
| Problem Analyst | Search JQL, Get Work Item Details, Search Confluence | Leitura |
| Business Analyst | Search JQL, Get Work Item Details, Search Confluence | Leitura |
| Evidence Analyst | Search JQL, Get Work Item Details, Search Confluence | Leitura |
| Hypothesis Analyst | Search JQL, Get Work Item Details | Leitura |
| Solution Analyst | Search JQL, Get Work Item Details, Search Confluence | Leitura |
| Technical Analyst | Search JQL, Get Work Item Details, Search Confluence | Leitura |
| DQF Assessor | Search JQL, Get Work Item Details | Leitura |
| Discovery Reviewer | Search JQL, Get Work Item Details, Search Confluence | Leitura |
| Story Refinement Agent | Search JQL, Get Work Item Details, Create Work Items | Leitura; criação somente após aprovação explícita |

## Restrições
- Não conceder por padrão permissões de transição de status, edição, exclusão ou alteração em massa.
- A criação de Epic/Story deve exigir autorização explícita e estar limitada ao projeto e aos tipos de item aprovados.
- Acesso ao Confluence deve respeitar permissões existentes e classificação da informação.
- Não presumir que o agente consegue acessar conteúdo que o usuário solicitante não pode acessar.
- Validar os nomes das ferramentas no tenant: os rótulos acima são referências funcionais e podem variar.
