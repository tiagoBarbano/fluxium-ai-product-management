# Fonte — Decisão do Product Owner: permitir `http` para `openai_compatible` em rede privada

> **Natureza da fonte:** registro de **decisão em conversa** com o Product
> Owner (`tiagoBarbano`), registrada pelo orquestrador do processo SDD.
> **Não existe documento externo** (Jira, e-mail, PDF) como origem desta
> decisão; este arquivo é o registro da evidência, não um source file externo.

## Contexto da decisão

- Demanda: backlog `AI-06` (`docs/plan/backlog.md`) — descobrir como usar
  provider local HTTP (Strata em `http://192.168.0.238:8080/v1`) no piloto
  interno.
- Motivação real (fato verificado na execução do cadastro, 2026-12-23): o PO
  tentou cadastrar um servidor Strata local (API compatível com OpenAI) em
  `http://192.168.0.238:8080/v1` e foi bloqueado pelo erro
  `base_url must use https for cloud provider kinds`
  (`backend/app/features/ai_providers/validation.py`, regra SEC-002).
- Opções apresentadas ao PO na conversa de 2026-12-23/24:
  - **(A)** TLS no Strata via reverse proxy + CA confiada pelo backend;
  - **(B)** decisão de produto permitindo `http` para `openai_compatible` em
    rede privada RFC1918 (relaxa SEC-002 para RFC1918);
  - **(C)** manter Ollama no piloto.

## Decisão

O PO respondeu explicitamente **"B"**. As opções A e C **não** foram
escolhidas.

## Evidência

- Conversa com `tiagoBarbano` (PO), registrada pelo orquestrador (2026-12-23/24);
- reflexo registrado em `docs/plan/backlog.md` (item AI-06: "**Decidido**
  (PO 2026-12-24: opção B — permitir `http` para `openai_compatible` em rede
  privada; SDD run `allow-http-private-network-openai-compatible`, spec em
  elaboração)");
- run SDD `docs/plan/sdd-runs/allow-http-private-network-openai-compatible.json`
  (etapa `specification` `in_progress`).

## Limites desta fonte

- A decisão cobre **apenas** a escolha entre A/B/C; as questões de escopo
  fino (DNS rebinding, hostnames, teste de conexão, worker, aviso na UI) não
  foram decididas nesta conversa e permanecem como questões em aberto na
  specification.
- Nenhum gate foi aprovado com base neste registro; a aprovação da
  specification é humana e fica no run.