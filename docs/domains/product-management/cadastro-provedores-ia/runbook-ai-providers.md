# Runbook — Operação de provedores de IA (cadastro, seed, rotação e corte D10)

> **Domínio:** `product-management` • **Feature:** `cadastro-provedores-ia`
>
> **Requisitos:** REQ-AI-007 (criptografia da api_key), REQ-AI-011/012 (resolução
> por cadastro + seed do Ollama default), REQ-AI-013 (auditoria), RN-AI-002
> (placeholder Ollama), RN-AI-006 (tabela de preços manual) •
> **Achados materializados:** SEC-003 (rotação obrigatória), SEC-009 (segredos
> só via env; janela de corte documentada)
>
> **Run SDD:** `docs/plan/sdd-runs/cadastro-provedores-ia.json` (este documento
> não registra gate nem altera o run)
>
> **Artefatos relacionados:**
>
> - `docs/domains/product-management/cadastro-provedores-ia/specification.md`
>   (aprovada; REQ-AI-001..014, RN-AI-001..007, NFR-AI-001/002, D1–D15);
> - `docs/domains/product-management/cadastro-provedores-ia/implementation-plan.md`
>   (aprovado; §1.4 rotação, §1.6 preços, §1.7 corte A-9, §1.8 seed/compose, §7
>   passo 8);
> - `docs/domains/product-management/cadastro-provedores-ia/security-assessment.md`
>   (SEC-003, SEC-009);
> - `docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md`
>   (bootstrap F2 — o seed de provedor default é um passo adicional desse mesmo
>   fluxo, decisão D14; não há aqui um segundo processo manual);
> - `backend/scripts/seed_default_provider.py` (seed, passo 6),
>   `backend/scripts/rotate_ai_keys_secret.py` (rotação, passo 8),
>   `backend/scripts/create_feature_indexes.py` (índices).

---

## 1. Objetivo e escopo

Este runbook documenta a operação do cadastro de provedores de IA por tenant no
piloto: bootstrap do provedor default (seed), rotação da chave-mestra de
criptografia, janela de corte da migração D10 (decisão A-9 — drain), operações
rotineiras de gestão (API/UI) e a tabela manual de preços de modelos.

Fora do escopo: billing/allowlist/failover (specification §3.2), superfícies de
frontend entregues nos passos 9–10 (a gestão via UI Admin é citada onde já
existe; a superfície normativa é a API REST).

## 2. Pré-requisitos

### 2.1 Stack e configuração

1. Stack local/ambiente de destino no ar (`docker/docker-compose.infra.yml`:
   MongoDB rs0, Redis, backend na porta 8000, readiness-worker).
2. Variáveis de ambiente do backend/worker (prefixo `FLUXIUM_`) corretas, em
   especial `FLUXIUM_MONGO_URI` e `FLUXIUM_MONGO_DATABASE`.
3. **Chave-mestra `FLUXIUM_AI_KEYS_SECRET` configurada** (D12/SEC-003) — sem
   ela, o cadastro é *fail-closed* (API responde 503 e seed/rotação falham com
   erro tipado; nenhuma escrita em texto claro — NFR-AI-001). O compose
   (`docker/docker-compose.infra.yml`) faz **apenas a passagem** da variável
   para `backend` e `readiness-worker`
   (`FLUXIUM_AI_KEYS_SECRET: ${FLUXIUM_AI_KEYS_SECRET:-}`); o valor **nunca**
   vive em arquivo versionado (precedente: `FLUXIUM_IDENTITY_JWT_SECRET`).
4. Geração da chave-mestra (SEC-003 — entropia completa, nunca reutilizada de
   outras envs):

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   # ou, equivalente (entropia Fernet completa):
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

   O valor é usado como segredo mestra e deriva a chave Fernet
   (SHA-256 → urlsafe-base64, `crypto.py`). Não deve aparecer em logs, saídas
   de diagnóstico, tickets ou `docker inspect` sem proteção equivalente.

### 2.2 Tabela consolidada de variáveis de ambiente

| Variável | Obrigatória | Onde | Uso |
|---|---|---|---|
| `FLUXIUM_AI_KEYS_SECRET` | **Sim** | backend, readiness-worker, seed, rotação | Chave-mestra de criptografia das `api_key` dos provedores (D12/SEC-003). Sem valor: fail-closed. Passada pelo compose; valor fora do repo. |
| `FLUXIUM_SEED_AI_PROVIDER_API_KEY` (alt: `FLUXIUM_SEED_PROVIDER_API_KEY`) | Não | seed | `api_key` do Ollama default semeado. Ausente → placeholder documentado `local-not-required` (D6/RN-AI-002). **Nunca via argv** (SEC-009). |
| `FLUXIUM_OLLAMA_MODEL` | Sim para o seed | backend, worker, seed | Modelo do Ollama default (ex.: `qwen3:4b-instruct`). Seed sem valor → saída 2. |
| `FLUXIUM_OLLAMA_BASE_URL` | Não | backend, worker, seed | URL do Ollama (padrão `http://localhost:11434`; no compose `http://ollama:11434`). |
| `FLUXIUM_AI_KEYS_SECRET_OLD` / `FLUXIUM_AI_KEYS_SECRET_NEW` | Sim para rotação | script de rotação | Chaves-mestra antiga/nova na re-criptografia (§4). Exclusivamente via env (SEC-009). |
| `FLUXIUM_MONGO_URI` / `FLUXIUM_MONGO_DATABASE` | Sim | backend, worker, scripts | Conexão/banco padrão da aplicação. |

**Papel residual das env vars Ollama (D10/D14):** após o corte A-9, o runtime de
jobs resolve `base_url`/`model`/`api_key` **exclusivamente do cadastro**
(REQ-AI-011). `FLUXIUM_OLLAMA_BASE_URL`/`FLUXIUM_OLLAMA_MODEL` permanecem como
(config) apenas: (a) defaults do adapter legado sem injeção (NFR-MVP-010);
(b) fonte dos valores semeados pelo `seed_default_provider.py` (§3). Não são o
caminho de configuração dos jobs — cadastro é.

### 2.3 Índices de banco (pré-requisito operacional)

Criar os índices **antes do uso do piloto** e **antes da janela de corte** (§5):

```bash
# a partir do diretório backend/
# (PYTHONPATH=. é necessário para importar o pacote app a partir de scripts/)
PYTHONPATH=. uv run python scripts/create_feature_indexes.py
```

Inclui os índices de `ai_providers` (único `tenant_id+name`; `tenant_id+active`),
`ai_provider_selections` (único `tenant_id`) e `ai_usage_records`/
`ai_model_prices` (plano §1.11).

## 3. Bootstrap: seed do provedor default (A-6/D14 — vinculado ao F2)

### 3.1 Vínculo com o runbook do F2 (sem duplicação de processo)

O bootstrap do piloto tem **um único processo**: o do F2
(`docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md` —
seed do primeiro ADMIN, índices, stack). O seed do provedor Ollama default é um
**passo adicional desse mesmo fluxo** (decisão D14), executado na mesma janela
de bootstrap, com o mesmo padrão de invocação server-side (operação de
infra/operador, sem passar pela API nem pelo frontend — NFR-MVP-005). Não há
segundo processo manual nem pipeline separado.

Pré-requisitos do passo: seção 2.1 (chave-mestra configurada) e seção 2.3
(índices criados — o seed reutiliza o repositório e depende do índice único).

### 3.2 Formato de invocação

O script `backend/scripts/seed_default_provider.py` aceita **apenas**:

- `--tenant-id` — ID do tenant que recebe o provedor default (padrão
  `tenant-1`, mesmo valor do seed do ADMIN do F2);
- `--provider-name` — nome do provedor semeado (padrão `ollama-default`).

**A `api_key` NUNCA é aceita por argumento de linha de comando** (SEC-009 —
argv é visível em `ps`/shell history). Fontes aceitas, nesta ordem:

1. variável de ambiente `FLUXIUM_SEED_AI_PROVIDER_API_KEY` (ou
   `FLUXIUM_SEED_PROVIDER_API_KEY`);
2. placeholder documentado `local-not-required` — aceito pela validação de
   domínio para o kind `ollama`, pois o Ollama local não exige chave
   (D6/RN-AI-002). O placeholder é criptografado e mascarado como qualquer
   chave e **não** é enviado como credencial.

O script não registra a chave em log/saída em nenhum caminho; reutiliza
`AIProviderService.create_provider`/`select_provider` (validação,
criptografia e auditoria existentes — sem inserção direta de documentos).

### 3.3 Passo a passo

1. Gerar/obter a chave-mestra (seção 2.1, item 4) e exportar as envs do passo
   (limpar o histórico após a operação quando usar env inline — `history -d
   <n>` ou `HISTCONTROL=ignorespace`):

   ```bash
   # a partir do diretório backend/
   FLUXIUM_AI_KEYS_SECRET='<chave-mestra>' \
   FLUXIUM_OLLAMA_MODEL='qwen3:4b-instruct' \
   PYTHONPATH=. uv run python scripts/seed_default_provider.py
   ```

2. Verificar a saída:
   - `Provedor default semeado: name=ollama-default, kind=ollama, base_url=...,
     model=..., tenant=tenant-1 (selecionado como em uso).`
   - eventos de auditoria `ai_provider.created` e `ai_provider.selected`
     gravados em `audit_events` (REQ-AI-013; ator
     `system:seed-default-provider`; sem material de credencial — SEC-005).
     Verificação:

     ```bash
     # a partir do diretório backend/, com FLUXIUM_MONGO_* do ambiente de destino
     PYTHONPATH=. uv run python - <<'EOF'
     import asyncio
     from app.database.mongo import get_database

     async def main() -> None:
         db = get_database()
         cursor = db["audit_events"].find(
             {"action": {"$in": ["ai_provider.created", "ai_provider.selected"]}}
         ).sort("created_at", 1)
         async for event in cursor:
             print(event["action"], event["actor"], event.get("resource_id"))
         await get_database().client.close()

     asyncio.run(main())
     EOF
     ```

3. **Idempotência:** re-executar exibe mensagem clara e encerra com exit code
   **1** — seleção em uso existente é preservada (não duplica nem sobrescreve
   uma seleção intencional do operador). Se o provedor default existir e estar
   **ativo** sem seleção, ele é selecionado (exit **0**); se existir **ativo
   mas…** — caso de existência inativa, o script orienta reativação pela UI
   Admin (não reativa nem cria duplicado — nome único por tenant).

4. Códigos de saída: `0` criado+selecionado (ou existente selecionado); `1`
   seleção existente preservada / default inativo; `2` configuração ausente
   (sem `FLUXIUM_AI_KEYS_SECRET` ou sem `FLUXIUM_OLLAMA_MODEL` — erro tipado,
   nenhuma escrita em texto claro) ou parâmetros inválidos; `130` interrupção.

### 3.4 Observações

- O seed é executado **uma vez** por tenant no piloto (H1/D12: poucos tenants,
  equipe confiável). Para outros tenants, repetir com `--tenant-id`
  correspondente, após criar o tenant.
- A chave-mestra do seed é a mesma do backend/worker (A-3 — chave-mestra única
  no piloto; ver §4.5 para o gatilho de reavaliação HKDF).

## 4. Rotação da chave-mestra (SEC-003/D12)

### 4.1 Quando rotacionar

- Comprometimento (ou suspeita) de `FLUXIUM_AI_KEYS_SECRET` (vazamento do env
  do container, `docker inspect`, shell history, backup não protegido) — com a
  chave-mestra única (A-3), o vazamento decrypta as `api_key` de **todos** os
  tenants (R-2); a rotação contém o dano.
- Troca planejada de segredo do ambiente (janela combinada no momento da
  operação com o PO/equipe — sem calendário fixo, como na §5/QO-003).
- Mudança de equipe com acesso ao segredo.

A rotação é **procedimento obrigatório documentado e executável** (condição do
SEC-003 para manter a chave-mestra única no piloto). Materialização executável:
`backend/scripts/rotate_ai_keys_secret.py` (re-criptografa todos os
`api_key_ciphertext` da chave OLD para a NEW; duas fases — aborta **antes de
qualquer escrita** se algum ciphertext não decifrar com a chave OLD).

### 4.2 Procedimento (executável)

1. **Gerar a chave nova** (seção 2.1, item 4). Não reutilizar chave de outra
   env; o valor não deve ser impresso em log/saída de diagnóstico (SEC-003).

2. **Definir as envs OLD/NEW exclusivamente por variável de ambiente** (SEC-009
   — nunca argv):

   ```bash
   # a partir do diretório backend/, com FLUXIUM_MONGO_* do ambiente de destino
   export FLUXIUM_AI_KEYS_SECRET_OLD='<chave-em-uso>'
   export FLUXIUM_AI_KEYS_SECRET_NEW='<chave-nova-gerada>'
   ```

   `unset` ao final do procedimento (não gravar em arquivo persistente).

3. **Dry-run (validação prévia):**

   ```bash
   PYTHONPATH=. uv run python scripts/rotate_ai_keys_secret.py --dry-run
   # esperado: "dry-run: N api_key(s) decifram com a chave OLD e seriam
   # re-criptografadas com a chave NEW; nenhuma gravação foi feita." (exit 0)
   ```

4. **Rotação:**

   ```bash
   PYTHONPATH=. uv run python scripts/rotate_ai_keys_secret.py
   # esperado: "Rotação concluída: N/N api_key(s) re-criptografadas com a
   # chave NEW (M tenant(s) afetado(s))." (exit 0)
   ```

   Falha com a chave OLD incorreta → exit **1**, mensagem `NENHUMA alteração
   foi gravada` (nenhuma escrita parcial). Envs ausentes/iguais → exit **2**.
   Códigos de saída: `0` sucesso (ou nada a rotacionar); `1` falha de
   decifração/escrita; `2` configuração inválida; `130` interrupção.

   Nota: a rotação altera apenas `api_key_ciphertext` (não `updated_at`/
   `updated_by` — rotação não é edição de cadastro e não gera evento
   `ai_provider.updated` por documento; o registro do procedimento fica neste
   runbook e nos logs do operador).

5. **Atualizar os processos consumidores:** trocar `FLUXIUM_AI_KEYS_SECRET`
   para a chave NEW no ambiente do backend e do readiness-worker (compose:
   `FLUXIUM_AI_KEYS_SECRET=<nova> docker compose -f docker/docker-compose.infra.yml
   up -d backend readiness-worker`) e reiniciar os processos. Sem a env
   correta, decrypt falha (`AIKeyDecryptionError`) e o gateway/cadastro ficam
   indisponíveis — janela combinada como no §5 (drain).

### 4.3 Verificação pós-rotação (obrigatória — SEC-003)

1. **Teste de conexão** do provedor em uso (API `POST /ai-providers/{id}/test-connection`
   com sessão ADMIN, ou via UI Admin quando disponível — REQ-AI-009): esperado
   `ok=true` para o Ollama local. A chave é decifrada com a chave NEW durante o
   teste; qualquer falha indica rotação incompleta.
2. **Prova de revogação da chave OLD:** re-executar a rotação com
   `FLUXIUM_AI_KEYS_SECRET_OLD` = chave antiga deve falhar com exit **1**
   (`NENHUMA alteração foi gravada`) — os ciphertexts já não decifram com a
   chave revogada.
3. Registrar data, operador e resultado neste documento (seção 7/Histórico).

### 4.4 Revogação da chave antiga

1. Confirmar item 4.3 (teste de conexão ok + prova de revogação).
2. Remover `FLUXIUM_AI_KEYS_SECRET_OLD` das envs do operador
   (`unset FLUXIUM_AI_KEYS_SECRET_OLD FLUXIUM_AI_KEYS_SECRET_NEW`).
3. Garir que a chave antiga não permanece em backup/shell history não
   protegidos (se persistiu em histórico, limpar — `history -d`/`shred`).
4. Em caso de comprometimento confirmado (não apenas suspeita), tratar a chave
   antiga como vencida: todas as `api_key` dela foram re-criptografadas, mas o
   operador deve considerar as credenciais de nuvem dos tenants possivelmente
   expostas e orientar troca das chaves de API de origem (fora deste runbook —
   decisão de incidente).

### 4.5 Gatilho de reavaliação HKDF (SEC-003)

A chave-mestra é **única** (A-3): seu comprometimento afeta todos os tenants
(blast radius — R-2). A avaliação `sdd-security` (SEC-003) condicionou a
manutenção desse desenho a: **(c) aumenta-se para HKDF por tenant quando
houver mais de um tenant real ou exigência de isolamento de blast radius**
(decisão futura/PO). Este gatilho é o evento de reabertura: ao surgirem dois
ou mais tenants reais (ou exigência formal de isolamento), reabrir a decisão
com o `sdd-security` — a complexidade de rotação não se justifica com o
cenário atual do piloto (H1/D12: poucos tenants, equipe confiável).

## 5. Janela de corte D10 (decisão A-9 — drain sem data fixa; QO-003)

### 5.1 Contexto e QO-003

O corte D10 troca o caminho de configuração dos jobs de readiness (env vars
Ollama fixas → resolução dinâmica por cadastro, REQ-AI-011). A decisão A-9
escolheu **seed-first + drain** em vez de big-bang (AC-AI-013: o worker nunca
processa jobs sem configuração). **QO-003 (resolvido pelo PO em 2026-12-23):**
o drain é uma **procedura sem data fixa** — a janela concreta (data/hora) é
combinada no momento do deploy com o PO/equipe. Este runbook descreve a
procedura operacional, não uma janela agendada.

### 5.2 Procedura e checkpoints

Ordem obrigatória (cada checkpoint deve ser verificado antes do próximo):

1. **Parar o worker** (`docker compose -f docker/docker-compose.infra.yml stop
   readiness-worker`). Checkpoint: nenhum job novo é consumido.
2. **Aguardar os jobs com lease concluírem** (drain): os jobs `RUNNING` têm
   lease de `FLUXIUM_READINESS_WORKER_LEASE_SECONDS` (300s no compose);
   aguardar o fim dos processamentos em curso (fila sem jobs novos e nenhum
   processamento ativo). Checkpoint: fila vazia/estável.
3. **Seed do provedor default** (§3) — com `FLUXIUM_AI_KEYS_SECRET` já
   configurada no ambiente de destino. Checkpoint: seleção em uso registrada
   (`ai_provider.selected`) e auditoria gravada.
4. **Criar índices** (§2.3) se ainda não criados no ambiente de destino.
   Checkpoint: `create_feature_indexes.py` finalizado sem erro.
5. **Configurar `FLUXIUM_AI_KEYS_SECRET`** no ambiente do backend e do worker
   (compose: exportar a env antes do `up -d`). Checkpoint:
   `docker compose config` renderiza a variável para os dois serviços.
6. **Deploy da nova versão** (backend + readiness-worker):
   `docker compose -f docker/docker-compose.infra.yml up -d backend
   readiness-worker`. Checkpoint: healthcheck do backend ok; worker processa
   jobs com resolução por cadastro (sem env Ollama fixa como caminho de
   configuração — D10).
7. **Verificação funcional:** disparar/acompanhar um assessment de readiness
   pelo fluxo existente; confirmar uso do provedor cadastrado (registros de
   uso em `ai_usage_records` com `provider`/`model` do cadastro — D9/A-7).

### 5.3 Rollback e recuperação

- **Rollback da janela:** reter a versão anterior da imagem/commit disponível;
  reverter `up -d` com a versão anterior restaura o caminho legado (env vars
  Ollama), pois a migração não remove dados nem altera contrato de job (o
  payload já carrega `tenant_id`). O seed do provedor default é inerte para o
  caminho legado.
- **Jobs `RUNNING` órfãos:** não há re-enfileiramento automático de jobs
  `RUNNING` interrompidos pelo stop do worker (A-9 — recuperação via **retry
  manual** existente no fluxo de assessments). Em caso de jobs órfãos após a
  janela, acionar o retry manual do fluxo de readiness (operação existente;
  R-13).
- Janela mal executada afeta **disponibilidade**, não segredo (SEC-009): nunca
  expor `FLUXIUM_AI_KEYS_SECRET` em argv/log para "debugar" a janela.

## 6. Operações rotineiras (API/UI)

### 6.1 Gestão via API (superfície normativa)

Todos os endpoints exigem papel **ADMIN** (`require_roles(UserRole.ADMIN)`); o
escopo é sempre o **tenant dos claims**, nunca parâmetro do cliente (D11/SEC-008
— 404 opaco cross-tenant). Prefixo padrão `/api/v1` (REQ-AI-001..005, 009):

| Operação | Endpoint | Observações |
|---|---|---|
| Listar provedores | `GET /ai-providers?limit=` (1–200) | Sem chave em claro (masking `prefixo***` — NFR-AI-002). |
| Criar provedor | `POST /ai-providers` | 409 nome duplicado (único por tenant); 422 `kind`/`base_url`/`api_key` inválidos; auditoria `ai_provider.created`. |
| Editar provedor | `PATCH /ai-providers/{id}` | Alteração parcial auditada (`ai_provider.updated`); trocar `api_key` re-criptografa. |
| Desativar provedor | `POST /ai-providers/{id}/deactivate` | Sem DELETE/exclusão física (RN-AI-007 — arquivamento via `active`); auditoria `ai_provider.deactivated`. |
| Selecionar em uso | `POST /ai-providers/{id}/select` | Seleção **única** por tenant (A-4 — upsert atômico); provedor inativo → 409; auditoria `ai_provider.selected`. |
| Testar conexão | `POST /ai-providers/{id}/test-connection` | Não altera estado (REQ-AI-009); timeout 10s; motivo sem credencial; auditoria `ai_provider.tested`. |

Sem `FLUXIUM_AI_KEYS_SECRET` configurada, as operações de escrita/leitura com
chave retornam **503** (*fail-closed* — NFR-AI-001).

**UI Admin:** a gestão de provedores pela UI é entregue nos passos 9–10 da
ordem de implementação (frontend). Enquanto isso, a superfície de operação é a
API acima (mesmo padrão do seed do ADMIN — operação server-side).

### 6.2 Tabela manual de preços (RN-AI-006/QO-001)

- A tabela `ai_model_prices` é **manual** no piloto (premissa H7): atualização
  direta no banco pelo operador (documento único por `model + provider_kind`,
  com `input_price_per_mtok`/`output_price_per_mtok` em USD por milhão de
  tokens, `updated_at`, `updated_by`).
- **Tokens são sempre medidos** (REQ-AI-010); o custo estimado só é calculado
  com preço na tabela **e** tokens medidos (RN-AI-006 — nunca estima com dado
  inventado, RN-002 da `mvp`).
- **Sem preço cadastrado:** a superfície de consulta exibe tokens + **"custo
  indisponível"** explicitamente (QO-001 — `cost_estimated=null`,
  `price_source=null` em `ai_usage_records`).
- Não há seed nem API de preços no piloto (operação manual — REQ-MVP-010
  permanece como fallback).

### 6.3 Limite aceito — `http` para `openai_compatible` em rede privada (RN-HN-002)

> Registro do risco aceito da feature
> `allow-http-private-network-openai-compatible` (run
> `allow-http-private-network-openai-compatible`). Este ajuste documental
> **não** registra gate nem altera o run; o runbook é o registro provisório
> até a UI (§6.3, último item).

- **Risco aceito:** para provedores `openai_compatible` com `base_url` `http`
  em **IP literal** RFC1918 (`10.0.0.0/8`, `172.16.0.0/12`,
  `192.168.0.0/16`), a `api_key` (header `Authorization: Bearer`) trafega em
  **texto plano** dentro da rede privada do piloto. Aceitação é decisão
  humana do PO (opção B, 2026-12-24;
  `docs/domains/product-management/allow-http-private-network-openai-compatible/sources/decisao-po-allow-http-rede-privada.md`).
  Hostnames não contam para a relaxação — mesmo que resolvam para faixa
  privada, exigem `https` (RN-HN-001); `anthropic` continua exigindo `https`
  em qualquer faixa e `ollama` permanece inalterado.
- **Escopo correto do risco — canal inteiro:** o risco aceito cobre **o canal
  inteiro**, não só a chave: a `api_key`, o payload de generation (prompts,
  `context`, `manual_content`, output schema — `common.py:12-31`) e a
  resposta do modelo. Abrange **confidencialidade e integridade**: um ator na
  LAN pode interceptar, forjar a resposta do modelo e corromper resultados de
  readiness; `http` não autentica o servidor Strata.
- **O que NÃO muda:** criptografia em repouso da `api_key`
  (REQ-AI-007/NFR-AI-001), masking/não-eco (REQ-AI-008/NFR-AI-002),
  blocklist SSRF e verificação do IP resolvido na conexão (REQ-HN-004),
  auditoria (REQ-AI-013).
- **Orientação operacional:** provedores cadastrados via `http` devem usar
  chave de **baixa sensibilidade** (chave local do Strata); cadastrar chave
  real de nuvem em endpoint `http` somente com ciência explícita do operador
  (gatilho 4 abaixo). Em suspeita de exposição da chave, tratar como vencida
  e rotacionar a chave do provedor de origem (decisão de incidente; padrão
  do §4.4 para a chave-mestra).
- **Formato de `base_url` do Strata (sem `/v1`):** cadastrar como
  `http://192.168.0.238:8080`, **não** `http://192.168.0.238:8080/v1`. A
  validação aceita a forma com `/v1`, mas o adapter `openai_compatible`
  acrescenta `/v1/chat/completions` ao `base_url` — com o sufixo, o path
  final duplica (`.../v1/v1/chat/completions`, 404). Sem o sufixo, a URL
  final é exatamente `http://192.168.0.238:8080/v1/chat/completions`.
- **Gatilhos de reavaliação** (reavaliar com `sdd-security` antes de uso fora
  do piloto): (1) piloto sair de rede isolada (rede corporativa/compartilhada
  ou mais hosts na mesma LAN); (2) mais tenants reais — gatilho duplo:
  reavaliar a relaxação e acionar o gatilho HKDF do §4.5; (3) serviços
  sensíveis na mesma rede (ex.: mongo sem auth/redis com senha fraca, já
  registrados como amplificadores); (4) cadastro de chave real de nuvem em
  endpoint `http`; (5) uso fora do piloto/produção.
- **Aviso visual na UI:** adiado por decisão do PO (QO-HN-005, backlog P2) —
  este registro no runbook é o registro provisório até a UI.
- **Referências cruzadas:** specification
  `docs/domains/product-management/allow-http-private-network-openai-compatible/specification.md`
  (RN-HN-002, §17); security assessment de `cadastro-provedores-ia`
  (SEC-002; calibração §7.1); security assessment de
  `allow-http-private-network-openai-compatible` (SEC-HN-001, §7).

## 7. Evidência — walkthrough em ambiente de teste isolado (passo 8)

Procedimento executado em **2026-12-23** contra MongoDB local
(`directConnection=true`) com banco de teste dedicado
(`fluxium_walkthrough_20261223`), descartado ao final (cleanup registrado em
7.6). Saídas reais dos comandos, sem alteração de dados de outros bancos.
Todos os passos executaram com os códigos de saída esperados pelo procedimento:
seed `0`, idempotência `1`, auditoria `ai_provider.created/selected` gravados,
dry-run `0`, rotação `0`, teste de conexão pós-rotação `ok=True`, prova de
revogação `1` sem escrita.

### 7.1 Ambiente

```bash
cd backend
export FLUXIUM_MONGO_URI='mongodb://localhost:27017/?directConnection=true'
export FLUXIUM_MONGO_DATABASE='fluxium_walkthrough_20261223'
export FLUXIUM_OLLAMA_MODEL='qwen3:4b-instruct'
export FLUXIUM_AI_KEYS_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"  # chave OLD (gerada)
```

### 7.2 Seed e índices (passos 1–3 do procedimento)

```text
=== [1] índices (pré-requisito §2.3) ===
exit=0

=== [2] seed do provedor default (§3.3) ===
Provedor default semeado: name=ollama-default, kind=ollama, base_url=http://localhost:11434, model=qwen3:4b-instruct, tenant=tenant-1 (selecionado como em uso).
Lembre-se: a tabela de preços é atualizada manualmente no piloto (premissa H7); sem preço, o custo de uso fica indisponível (RN-AI-006).
exit=0

=== [3] seed re-executado (idempotência) ===
O tenant 'tenant-1' já possui um provedor em uso; nada a fazer (seed idempotente — seleção existente preservada).
exit=1
```

Verificação de auditoria (§3.3, passo 2):

```text
=== [4] verificação de auditoria (ai_provider.created/selected) ===
ai_provider.created system:seed-default-provider 297083e8-cff0-4dbc-960b-e32bc2157727
ai_provider.selected system:seed-default-provider 297083e8-cff0-4dbc-960b-e32bc2157727
exit=0
```

### 7.3 Rotação da chave-mestra (passos 4–6)

Chaves OLD e NEW geradas com `secrets.token_urlsafe(32)` (valores **não**
registrados — SEC-003). Envs definidas apenas por variável de ambiente
(SEC-009).

```text
=== [5] geração da chave NEW e rotação — dry-run (§4.2) ===
dry-run: 1 api_key(s) decifram com a chave OLD e seriam re-criptografadas com a chave NEW; nenhuma gravação foi feita.
exit=0

=== [6] rotação OLD→NEW (§4.2) ===
Rotação concluída: 1/1 api_key(s) re-criptografadas com a chave NEW (1 tenant(s) afetado(s)).
Próximos passos (runbook-ai-providers.md §4): validar com teste de conexão, atualizar FLUXIUM_AI_KEYS_SECRET nos processos e revogar a chave OLD.
exit=0
```

### 7.4 Verificação pós-rotação (passos 7–8)

Teste de conexão do provedor em uso com a chave NEW (`AIProviderService.test_connection`,
Ollama local no ar — REQ-AI-009):

```text
=== [7] verificação pós-rotação: teste de conexão com chave NEW (§4.3) ===
test_connection: ok=True reason=ok
exit=0
```

Prova de revogação da chave OLD (re-execução da rotação com `FLUXIUM_AI_KEYS_SECRET_OLD`
= chave antiga deve falhar sem escrita — SEC-003):

```text
=== [8] prova de revogação: rotação com chave OLD deve falhar (§4.3) ===
Falha ao decifrar uma ou mais api_key com a chave OLD (FLUXIUM_AI_KEYS_SECRET_OLD); NENHUMA alteração foi gravada. Verifique se a chave OLD corresponde à chave em uso (runbook-ai-providers.md §4).
exit=1
```

### 7.5 Compose — passagem de `FLUXIUM_AI_KEYS_SECRET` (SEC-009)

Verificação com `docker compose -f docker/docker-compose.infra.yml config`:

```text
# sem a env no ambiente — renderiza vazio (fail-closed; nenhum valor literal no arquivo versionado):
      FLUXIUM_AI_KEYS_SECRET: ""        # backend (linha 18 do config renderizado)
      FLUXIUM_AI_KEYS_SECRET: ""        # readiness-worker (linha 232)

# com a env definida no ambiente — passagem para os dois serviços (contagem 2):
$ FLUXIUM_AI_KEYS_SECRET=<valor> docker compose -f docker/docker-compose.infra.yml config | grep -c "FLUXIUM_AI_KEYS_SECRET: <valor>"
2
```

Nenhum valor literal de chave-mestra existe em `docker/docker-compose.infra.yml`
(verificado no diff do passo 8 — apenas `${FLUXIUM_AI_KEYS_SECRET:-}`).

### 7.6 Cleanup

```text
=== [9] cleanup: drop do banco de teste ===
banco de teste removido: True
bancos restantes: ['admin', 'config', 'fluxium', 'local']
exit=0
```

Banco de teste `fluxium_walkthrough_20261223` descartado; nenhum outro banco
foi tocado. Envs `FLUXIUM_AI_KEYS_SECRET*` removidas do shell após o
procedimento; nenhuma chave foi registrada em log/saída.

## 8. Histórico

- 2026-12-23 — criação (passo 8, §7 do plano de implementação): seed vinculado
  ao F2 (D14), rotação SEC-003 com script executável + testes, compose com
  passagem de `FLUXIUM_AI_KEYS_SECRET` (SEC-009), drain A-9 sem data fixa
  (QO-003), tabela de preços manual (RN-AI-006/QO-001), walkthrough §7.
- 2026-12-24 — §6.3: limite aceito RN-HN-002 (`http` para `openai_compatible`
  em IP literal RFC1918, escopo de canal inteiro, chave de baixa sensibilidade,
  formato sem `/v1`, gatilhos de reavaliação; aviso de UI adiado) a partir do
  run `allow-http-private-network-openai-compatible` (security assessment
  §7; security assessment SEC-HN-001). Ajuste documental apenas — sem gate
  nem alteração do run.