# Runbook — Bootstrap do primeiro acesso (F2)

> **Domínio:** `product-management` • **Feature:** `pilar-1-fechar-piloto`
>
> **Requisitos:** REQ-P1-006 (runbook de bootstrap) • AC-P1-007 (runbook
> documentado e executável)
>
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json` (este documento
> não registra gate nem altera o run)
>
> **Artefatos relacionados:**
>
> - `docs/domains/product-management/pilar-1-fechar-piloto/specification.md`
>   (aprovada; REQ-P1-006, §3.2, §9.2);
> - `docs/domains/product-management/pilar-1-fechar-piloto/implementation-plan.md`
>   (aprovado; §1.3, §2.7, risco R-10);
> - `docs/domains/product-management/pilar-1-fechar-piloto/security-assessment.md`
>   (achados SEC-001, SEC-002, SEC-003, SEC-006, SEC-010 — materializados
>   neste runbook);
> - `backend/scripts/seed_first_admin.py` (script de seed do passo 9);
> - UI Admin (F1) — gestão de membros (REQ-P1-001..REQ-P1-004);
> - `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`
>   (seed do provedor de IA default — decisão D14: passo adicional deste mesmo
>   fluxo de bootstrap, sem duplicação de processo manual).

---

## 1. Objetivo e escopo

Este runbook documenta o bootstrap do primeiro acesso da plataforma Fluxium AI
Product Management para a operação do piloto (REQ-P1-006):

- **(a)** seed do primeiro `ADMIN` via script operacional
  (`backend/scripts/seed_first_admin.py`), que reutiliza
  `IdentityService.create_user` (hash de senha scrypt, validações e auditoria
  existentes) — sem inserção direta de documentos de usuário;
- **(b)** onboard dos demais membros da equipe piloto exclusivamente pelos
  recursos de gestão do F1 (UI Admin: listar, criar com papel, alterar papel,
  desativar — REQ-P1-001..REQ-P1-004);
- **(c)** seed do provedor de IA Ollama default do tenant
  (`backend/scripts/seed_default_provider.py`) — passo adicional do mesmo
  fluxo de bootstrap (decisão D14 do plano `cadastro-provedores-ia`); o
  procedimento completo (envs, códigos de saída, verificação de auditoria) está
  documentado em
  `docs/domains/product-management/cadastro-provedores-ia/runbook-ai-providers.md`
  §3 — **não** é duplicado aqui (D14: um único processo de bootstrap).

**Fora do escopo** (specification §3.2; decisão do PO Q4): fluxos *first-run* e
auto-registro (F2-B2/B3) permanecem desativados — a criação do primeiro acesso
é sempre por seed operacional documentado aqui. Convites por e-mail e SSO
(QO-003) também ficam fora.

## 2. Pré-requisitos

### 2.1 Stack e configuração

1. Stack local/ambiente de destino no ar (`docker/docker-compose.infra.yml`:
   MongoDB rs0, Redis, backend na porta 8000).
2. Variáveis de ambiente do backend (prefixo `FLUXIUM_`) corretas para o
   ambiente, em especial `FLUXIUM_MONGO_URI` e `FLUXIUM_MONGO_DATABASE`.
3. **Configuração de segurança (SEC-010)** — decisão operacional obrigatória
   antes do bootstrap:
   - **Algoritmo e origem do segredo JWT:** `FLUXIUM_IDENTITY_JWT_ALGORITHM`
     (`HS256` com `FLUXIUM_IDENTITY_JWT_SECRET`, ou `RS256` com
     `FLUXIUM_IDENTITY_JWT_PRIVATE_KEY`/`FLUXIUM_IDENTITY_JWT_PUBLIC_KEY`).
     Sem configuração, emissão/verificação de tokens falham com 503
     (*fail-closed* — o seed em si não assina tokens e funciona sem isso, mas
     nenhum usuário poderá logar). Registrar no ambiente qual algoritmo foi
     escolhido e a origem do secret; **não** reutilizar o secret de
     desenvolvimento do compose (`local-compose-secret-change-me-32-bytes`)
     fora dele.
   - **Rotação de chave:** trocar o secret/chave em janelas planejadas; após a
     troca, tokens emitidos com a chave anterior deixa de ser verificado —
     orientar re-login da equipe. Procedimento formal de rotação é candidato a
     decisão futura (registrado junto a SEC-002).
   - **TTLs:** `FLUXIUM_IDENTITY_ACCESS_TOKEN_TTL_SECONDS` (padrão 7200) e
     `FLUXIUM_IDENTITY_REFRESH_TOKEN_TTL_SECONDS` (padrão **0** = refresh
     desabilitado). A interação com a propagação de desativação/papel está na
     seção 6 (SEC-001).
   - **Política de senha:** mínimo de 12 caracteres (imposto pelo
     `CreateUserRequest`); a senha do admin semeado deve ser **forte, única e
     de uso restrito** (não reutilizar senhas de outros sistemas).

### 2.2 Índices de banco (pré-requisito operacional — achado #5 da revisão `mvp`)

Criar os índices **antes do uso do piloto** e **antes da medição de
NFR-MVP-003 (F6)**:

```bash
# a partir do diretório backend/
# (PYTHONPATH=. é necessário para importar o pacote app a partir de scripts/)
PYTHONPATH=. uv run python scripts/create_feature_indexes.py
PYTHONPATH=. uv run python scripts/create_identity_indexes.py
```

`create_identity_indexes.py` inclui o índice de listagem de membros
`(tenant_id, workspace_ids)` (plano §1.16, REQ-P1-001). O modelo adotado é
"scripts no deploy" (decisão do plano §2.6): não há hook de startup no
backend.

## 3. Seed do primeiro ADMIN (SEC-003)

### 3.1 Formato de invocação

O script `backend/scripts/seed_first_admin.py` aceita **apenas**:

- `--username` — username do primeiro `ADMIN`;
- `--workspace-id` — ID do workspace do piloto (criado se não existir, via
  `WorkspaceRepository`; cobre o caso "workspace a ser criado" da
  specification §5);
- `--tenant-id` — ID do tenant (mesmo valor digitado no login da UI; padrão
  `tenant-1`);
- `--workspace-name` — opcional, nome de exibição do workspace quando criado.

**A senha NUNCA é aceita por argumento de linha de comando** (SEC-003 —
evita exposição em `ps` e no shell history). Fontes aceitas, nesta ordem:

1. variável de ambiente `FLUXIUM_SEED_ADMIN_PASSWORD`;
2. prompt interativo (`getpass`, com confirmação) quando a variável não está
   definida.

O script não registra a senha em log/saída em nenhum caminho.

### 3.2 Passo a passo

1. Definir a senha **apenas** por variável de ambiente ou prompt — nunca em
   arquivo temporário persistente nem em histórico de shell. Ao usar a
   variável de ambiente inline, limpar o histórico após a operação
   (`history -d <n>` ou shell sem gravação, ex.: prefixar com espaço em
   shells com `HISTCONTROL=ignorespace`):

   ```bash
   # a partir do diretório backend/
   FLUXIUM_SEED_ADMIN_PASSWORD='<senha-forte-unica>' \
     PYTHONPATH=. uv run python scripts/seed_first_admin.py \
     --username admin-piloto \
     --workspace-id workspace-piloto \
     --tenant-id tenant-1 \
     --workspace-name "Workspace Piloto"
   ```

   Alternativa sem variável de ambiente (prompt interativo, recomendado para
   não gravar nada):

   ```bash
   PYTHONPATH=. uv run python scripts/seed_first_admin.py \
     --username admin-piloto --workspace-id workspace-piloto --tenant-id tenant-1
   ```

2. Verificar a saída:
   - workspace criado ou já existente (mensagem explícita);
   - `Primeiro ADMIN semeado com sucesso: username=..., tenant=...,
     workspace_ids=..., roles=[ADMIN]`;
   - evento de auditoria `identity.user.created` gravado (NFR-MVP-002; ator
     `system:seed-first-admin`; sem material de credencial — SEC-007).

3. **Idempotência:** executar novamente com o mesmo `--username` exibe mensagem
   clara ("username já existe... nenhum usuário foi criado ou sobrescrito") e
   encerra com exit code 1 — sem duplicar nem sobrescrever (SEC-003). Outros
   códigos de saída: `2` para parâmetros/senha inválidos (ex.: senha < 12
   caracteres), `130` para interrupção.

4. Login de verificação: acessar a UI com o username semeado, o tenant informado
   e a senha do seed; confirmar papel `ADMIN`. **Não registrar a senha em
   documento, ticket ou log.**

### 3.3 Observações

- O script roda **server-side** (operação de infra/operador), sem passar pela
  API nem pelo frontend — credenciais não trafegam por essas superfícies
  (NFR-MVP-005).
- O seed **não** exige segredo JWT configurado (não emite token), mas o login
  posterior exige a configuração da seção 2.1.
- Em caso de comprometimento da senha do admin semeado, seguir a seção 7
  (SEC-002 — não existe rotação de senha pela API).

## 4. Onboard dos demais membros (F1 — UI Admin)

Feito **exclusivamente** pela UI Admin (primeiro acesso: seção 3):

1. `ADMIN` acessa a área **Admin** da aplicação (rota `/admin`).
2. **Criar usuário com papel** (REQ-P1-002): informar username, senha e papel
   (`PRODUCT_MANAGER`, `CONTRIBUTOR` ou `VIEWER` conforme a função no piloto).
   Credenciais não são expostas no frontend além do formulário de criação
   (NFR-MVP-005); duplicidade é rejeitada com 409.
3. **Alterar papel** (REQ-P1-003) quando a função do membro mudar — a
   alteração é auditada e passa a valer nas operações subsequentes (seção 6
   para a janela de propagação).
4. **Desativar membro** (REQ-P1-004) quando sair da equipe — sem exclusão
   física; histórico e auditoria preservados (seções 5 e 6).
5. Todas as operações são auditadas (NFR-MVP-002) e restritas ao workspace
   autorizado (NFR-MVP-001).

Papéis do piloto (specification `mvp` §4): `ADMIN` (gestão),
`PRODUCT_MANAGER` (decide propostas — RN-001), `CONTRIBUTOR` (descobre),
`VIEWER` (consulta).

## 5. Garantia R-10 — manter ao menos um ADMIN ativo (SEC-006)

**Não existe guard de código** para este controle (R-10: guard seria regra de
negócio nova, não aprovada — candidato a controle futuro a submeter ao PO). O
controle é **operacional** e obrigatório:

1. Antes de desativar qualquer membro, confirmar que restará **ao menos um
   `ADMIN` ativo** no workspace (a listagem de membros na UI Admin mostra a
   situação ativo/inativo — REQ-P1-001).
2. **Nunca desativar o próprio `ADMIN`** nem o último `ADMIN` ativo sem um
   substituto já criado e validado (criar primeiro o novo `ADMIN` via F1,
   confirmar login, só então desativar o antigo).

### 5.1 Recuperação de lockout (sem ADMIN ativo)

**Reativação não existe na API** (R-14; specification §11 prevê apenas
`ATIVO -> DESATIVADO` — reativar exigiria nova decisão do PO). Caminhos de
recuperação, em ordem de preferência:

- **Opção A (recomendada, sem intervenção no banco):** semear um novo `ADMIN`
  com username diferente via `seed_first_admin.py` (seção 3) no mesmo
  workspace/tenant. O workspace já existente é reaproveitado (idempotente).
- **Opção B (intervenção no banco, operador de infra, excepcional):** reativar
  o documento do usuário desativado:

  ```javascript
  // mongosh "<FLUXIUM_MONGO_URI>" <FLUXIUM_MONGO_DATABASE>
  db.identity_users.updateOne(
    { username: "<username>", tenant_id: "<tenant-id>" },
    { $set: { active: true, updated_at: new Date(), updated_by: "system:lockout-recovery" } }
  )
  ```

  Procedimento excepcional (não há rota de reativação — R-14); registrar a
  intervenção. Após reativar, o usuário loga novamente (`find_user` volta a
  encontrá-lo); se refresh estiver habilitado, o próximo refresh já reconsulta
  o documento (seção 6).

## 6. Propagação de desativação/alteração de papel (SEC-001)

A desativação (REQ-P1-004) e a alteração de papel (REQ-P1-003) **não são
imediatas** para tokens já emitidos — limite inerente de JWT stateless
(NFR-MVP-006), aceito no plano (§3, limite (i)). Janela real:

- **Reconsulta no refresh** (plano §2.4, SEC-008): papel novo e desativação
  valem no **próximo refresh** de token (o refresh reconsulta o documento do
  usuário; usuário desativado recebe 401 — fail-closed).
- **Com `FLUXIUM_IDENTITY_REFRESH_TOKEN_TTL_SECONDS = 0` (padrão):** o caminho
  de refresh **não existe**; a desativação passa a valer apenas no **próximo
  login** (bloqueado pelo filtro `active` em `find_user`), e tokens já emitidos
  seguem válidos até expirar.
- **Pior caso real:** as rotas de token de usuário aceitam
  `expires_in_seconds` até **86400 s (24 h)** — um access token emitido com o
  TTL máximo permanece válido por até 24 h após a desativação. (A UI solicita
  3600 s; a rota OIDC usa o TTL das settings, padrão 7200 s.) O limite
  anteriormente documentado como "7200 s" refere-se apenas ao caminho
  OIDC/padrão das settings — o pior caso real é 86400 s (SEC-001).
- **Login bloqueado na desativação:** usuário desativado não consegue novo
  login (filtro `active` em `find_user`) — controle já existente.

**Mitigação operacional recomendada:** para encurtar a janela em produção,
reduzir `FLUXIUM_IDENTITY_ACCESS_TOKEN_TTL_SECONDS` (decisão operacional) e/ou
habilitar refresh com TTL adequado para que a reconsulta no refresh encerre a
renovação. Alterar o `le=86400` das rotas de token é alteração de contrato —
decisão futura/PO (registrada junto a SEC-001).

## 7. Rotação de senha (SEC-002)

**Não existe rota de API para rotação de senha de usuário** (lacuna
existente; `POST /identity/consumers/{client_id}/credentials` cobre apenas
consumers). Enquanto não houver decisão de produto para "rotação de senha de
usuário" (candidata a novo requisito/run — registrar no backlog pós-piloto):

- Senha do admin semeado e dos membros: **forte, única, de uso restrito**
  (seção 2.1).
- **Em caso de comprometimento de senha:**
  1. desativar o usuário comprometido pela UI Admin (REQ-P1-004) — encerra
     novos logins imediatamente; tokens já emitidos seguem válidos dentro da
     janela da seção 6 (considerar também a mitigação de TTL);
  2. rotação manual da credencial **somente por operador de infra via banco**
     (procedimento excepcional, documentar): recalcular `password_hash`/
     `password_salt` do documento em `identity_users` com a nova senha usando
     scrypt (mesmos parâmetros de `IdentityService._hash_secret`: `n=2^14,
     r=8, p=1`, salt aleatório por usuário) — ou, preferencialmente, desativar
     o usuário e criar um substituto via F1/seed (evita intervenção no banco);
  3. revisar a trilha de auditoria do usuário (`audit_events`) para avaliar o
     impacto.

## 8. First-run / auto-registro (fora de escopo)

Os fluxos first-run e auto-registro (F2-B2/B3) **não existem e não devem ser
ativados** (specification §3.2; decisão do PO Q4). Toda criação de usuário
passa pelo seed operacional (primeiro `ADMIN`) ou pela UI Admin restrita a
`ADMIN` (demais membros). Qualquer mudança nisso exige nova decisão do PO.

## 9. Walkthrough de verificação (AC-P1-007)

Evidência de que o runbook é **executável** em ambiente limpo: seed do
primeiro `ADMIN` conforme a seção 3, índices conforme a seção 2.2 e onboard dos
demais membros via UI Admin (F1), sem passos manuais fora deste documento.

> Walkthrough executado em 2026-12-22 em ambiente limpo controlado
> (MongoDB local rs0, `mongodb://localhost:27017/?directConnection=true`,
> database dedicado `fluxium_seed_walkthrough`, tenant `tenant-walkthrough`;
> instância do backend iniciada via uvicorn na porta 8001 apontando para esse
> database, com segredo JWT de teste; invocações conforme as seções 2.2 e 3.2,
> com `PYTHONPATH=.`; dados de teste removidos após a execução).

| # | Passo do runbook | Resultado |
|---|------------------|-----------|
| 1 | Índices criados (`create_feature_indexes.py` + `create_identity_indexes.py`) no database de teste | OK — índices de feature e de identidade (incl. `(tenant_id, workspace_ids)`) criados sem erro |
| 2 | Seed com `FLUXIUM_SEED_ADMIN_PASSWORD` via env var (seção 3.2, forma 1): `--username admin.walkthrough --workspace-id ws-walkthrough --tenant-id tenant-walkthrough --workspace-name "Workspace Walkthrough"` | OK — workspace criado; `Primeiro ADMIN semeado com sucesso: username=admin.walkthrough, tenant=tenant-walkthrough, workspace_ids=['ws-walkthrough'], roles=['ADMIN']` |
| 3 | Verificação no banco: documento em `identity_users` com `roles=['ADMIN']`, `active=true`, `workspace_ids=['ws-walkthrough']`; documento em `workspaces` com `id=ws-walkthrough`; evento `identity.user.created` em `audit_events` (ator `system:seed-first-admin`, sem material de credencial) | OK — documentos conferidos; evento de auditoria presente |
| 4 | Reexecução do seed com o mesmo username (idempotência, SEC-003) | OK — mensagem "username já existe... nenhum usuário foi criado ou sobrescrito", exit code 1, nenhum documento duplicado (contagem de usuários inalterada) |
| 5 | Reexecução com senha < 12 caracteres | OK — falha antecipada (exit 2), sem escrita no banco |
| 6 | Login do admin semeado via API (`POST /identity/users/token`) | OK — token emitido com `roles=['ADMIN']` e `workspace_ids=['ws-walkthrough']` |
| 7 | Onboard de demais membros via recursos do F1 — criação de usuário com papel, alteração de papel, desativação (exercido contra a instância do backend em execução, pelos endpoints de gestão de membros usados pela UI Admin: `POST /identity/users`, `GET /identity/users?workspace_id=...`, `PATCH /identity/users/{id}`) | OK — membro `CONTRIBUTOR` criado (201); papel alterado para `PRODUCT_MANAGER`; membro desativado (`active=false`); operações auditadas (`identity.user.created/roles_updated/deactivated`, atores corretos) |
| 8 | Recuperação de lockout (seção 5.1, Opção A): após cenário simulado de lockout (único `ADMIN` desativado — login passa a responder 401), seed de novo `ADMIN` com username diferente | OK — novo ADMIN semeado no mesmo workspace (reaproveitado, mensagem "já existe"), login do novo ADMIN bem-sucedido; recuperação sem intervenção no banco |
| 9 | Limpeza dos dados de teste (`fluxium_seed_walkthrough` removido; nenhum dado remanescente no banco local) | OK — database de teste removido |

Conclusão: o runbook é executável ponta a ponta; o primeiro `ADMIN` é criado
conforme o documento e os demais membros são onboardados via F1, sem passos
manuais fora do runbook (AC-P1-007).

## 10. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | Criação do runbook de bootstrap (passo 9 da ordem de implementação, REQ-P1-006/AC-P1-007): seed do primeiro ADMIN (`seed_first_admin.py`, SEC-003), onboard via F1, R-10/SEC-006 (≥1 ADMIN ativo + recuperação de lockout), SEC-001 (janela real de propagação), SEC-002 (rotação de senha), SEC-010 (chaves/TTL); walkthrough de verificação registrado; first-run/auto-registro fora de escopo | sdd-implementation (agente) via sessão orquestradora |