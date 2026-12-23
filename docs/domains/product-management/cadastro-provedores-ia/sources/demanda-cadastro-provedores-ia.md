# Demanda — Cadastro de provedores de IA por tenant

- **Origem**: conversa com o PO (tiagoBarbano) na sessão OpenCode, 2026-12-22.
- **Run SDD**: `cadastro-provedores-ia` (perfil full).
- **Status da demanda**: registrada; discovery em andamento.

## Texto original do PO

> "Gostaria de permitir escolher o provedor do modelo, imagina q uma empresa
> quer usar o copilot, outra o claude, outra local. Como podemos fazer isso
> via cadastro"

## Contexto técnico atual (verificado em código)

- `backend/app/features/ai_gateway/protocols.py`: Protocol `AIProvider`
  (`name` + `generate(command) → ProviderGeneration`) já existe
  (SDD: NFR-MVP-008).
- `backend/app/features/ai_gateway/providers/ollama.py`: único adapter
  concreto (`OllamaProvider`), configurado por env var
  (`FLUXIUM_OLLAMA_BASE_URL`, `FLUXIUM_OLLAMA_MODEL`).
- `backend/app/features/ai_gateway/service.py`: `AIGatewayService` recebe um
  único provedor por injeção de construtor (sem resolução dinâmica).
- Consumidores atuais: `backend/app/workers/readiness_worker.py` e
  `backend/app/features/readiness/router.py` instanciam `OllamaProvider`
  diretamente.
- Não existe coleção de cadastro de provedores; configuração é 100% por env
  var, global à instância.

## Decisões do PO (questionário, 2026-12-22)

1. **Escopo do cadastro**: **por tenant** — cada empresa/tenant escolhe seus
   provedores; admin global define fallback via env var.
2. **Provedores com adapter na primeira entrega**:
   - Local (**Ollama**) — adapter já existe, manter como default/fallback;
   - **Claude (Anthropic)** — adapter para a Messages API;
   - **OpenAI-compatible** — cobre OpenAI, Azure OpenAI e gateways
     compatíveis (onde "Copilot" se encaixa; o PO citou Copilot no texto
     original, mas GitHub Copilot não expõe API de LLM genérica — confirmar
     no discovery qual integração "Copilot" é pretendida).
3. **Processo**: iniciar novo run SDD (discovery → specification → …).

## Premissas de desenho discutidas na conversa (a confirmar no discovery)

- Cadastro (`ai_providers`, tenant-scoped): `name`, `kind`
  (`ollama|anthropic|openai_compatible|azure_openai`), `base_url`, `model`,
  `api_key` (criptografada, nunca retornada pela API), `active`,
  `is_default`.
- Adapter registry/factory por `kind`, reutilizando o Protocol `AIProvider`.
- Resolução no gateway: configuração do tenant → fallback env var.
- UI na tela Administração (`/admin`, entregue no F1 do run
  `pilar-1-fechar-piloto`): aba "Provedores de IA" com gating ADMIN —
  listar, criar, escolher padrão, testar conexão, desativar.
- Segurança: chave de API é segredo reversível (criptografia, não hash);
  masking na API; auditoria de criação/alteração/desativação; avaliação
  `sdd-security` antes do código (precedente: security-assessment de F1/F2).

## Questões em aberto (para o discovery)

- Q1: O que o PO entende por "Copilot" (Azure OpenAI? gateway compatível?
  outro)? Isso define se o adapter `openai_compatible` basta.
- Q2: Quem pode cadastrar provedores — só ADMIN global do tenant ou também
  papéis inferiores? (premissa: ADMIN, padrão do F1)
- Q3: A chave de API deve ser obrigatória para todos os kinds? (Ollama local
  normalmente não exige)
- Q4: Existe requisito de fallback automático/retry entre provedores ou
  seleção única por tenant?
- Q5: Limites de modelo por provedor (allowlist) ou modelo livre?
- Q6: Medição/observabilidade de uso por provedor (tokens, custo) entra no
  escopo ou fica fora?
- Q7: Impacto no readiness-worker atual: migração imediata para o cadastro
  ou convivência com env var como default?