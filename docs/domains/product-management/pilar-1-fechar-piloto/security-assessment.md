# Security Assessment — `pilar-1-fechar-piloto` (passo 1 da ordem de implementação)

> **Domínio:** `product-management` • **Feature:** `pilar-1-fechar-piloto`
>
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json` (etapa
> `implementation` em `in_progress`; este relatório **não** registra gate nem
> altera o run)
>
> **Avaliador:** agente standalone `sdd-security` (independente, somente-leitura)
>
> **Data:** 2026-12-22 • **Baseline do código:** commit `d81397c`
>
> **Entradas:** specification aprovada (`specification.md`), implementation
> plan aprovado (§1.2, §1.3, §2.3/§2.4, §3 R-02/R-16, §7 passo 1), analysis
> aprovada, discovery brief (§8 ressalva do Reviewer), standards
> (`sdd/docs/security-process.md`, `sdd/agents/sdd-security.agent.md`,
> `sdd/standards/backend/`), código real em `backend/app/shared/auth/`,
> testes de identidade existentes e scripts operacionais.
>
> **Natureza:** avaliação de **desenho** (pré-implementação — F1/F2 ainda não
> codificados) complementada por verificação do código baseline. Nenhum código
> de produção foi alterado; nenhum teste dinâmico foi executado (não há alvo
> em execução autorizado — ver Limitações).

---

## 1. Resumo executivo e veredito

A superfície administrativa proposta para F1 (listagem, criação com papel,
alteração de papel, desativação) e o bootstrap F2 (script de seed + runbook)
foram avaliados contra ameaças de escalação de privilégio, autorização,
isolamento tenant/workspace, propagação de papel/desativação, exposição de
credenciais, auditoria e validação de entrada.

**Não foi identificado nenhum achado `blocking`.** O desenho do plano atende
aos controles estruturais centrais: operações restritas a `ADMIN` via
`require_roles`, repositórios tenant-scoped, validação de workspace do
principal sem vazamento de dados, extensão aditiva de claims (REQ-P1-005),
hash de senha scrypt, refresh token hashed/single-use e infraestrutura de
auditoria existente. Os riscos identificados são contidos (severidades
MEDIUM/LOW/INFO), decorrem majoritariamente de limites inerentes já aceitos
(JWT stateless — NFR-MVP-006) ou de lacunas operacionais a documentar no
runbook, e recebem mitigação concreta antes/durante a implementação.

**Veredito: APTO para prosseguir com o código de F1 (passos 2–4 da ordem de
implementação)**, condição: os achados não bloqueantes com marcadores
"tratar durante a implementação" (SEC-001, SEC-003, SEC-004, SEC-005, SEC-007,
SEC-008) sejam incorporados como requisitos de implementação/revisão nos
passos correspondentes; SEC-002/SEC-006/SEC-009/SEC-010 são registrados como
pendências de runbook/futuras decisões. A condição do gate do passo 1
("relatório de avaliação sem achado blocking não tratado") está atendida:
**zero achados com `blocking: true`**. Conforme
`sdd/docs/security-process.md` §4, a decisão formal de bloqueio/aprovação do
gate é humana — este relatório é recomendação baseada em evidência.

**Status geral (envelope comum): `WARNING`** — achados existem, mas nenhum
problema confirmado que bloquee o release foi estabelecido.

## 2. Escopo e metodologia

### 2.1 Escopo incluído

- Superfície administrativa F1 desenhada no plano §1.2/§1.10–§1.14:
  `GET /identity/users?workspace_id=X` (novo), `PATCH
  /identity/users/{user_id}` (novo), `POST /identity/users` (existente,
  reutilizado), DTOs `MemberResponse`/`UpdateMemberRequest`, métodos de
  repositório `list_members_by_workspace`/`find_member_by_id`/`update_member`.
- Propagação de papel/desativação: reconsulta do documento de usuário no
  refresh (plano §2.4), limite do access token stateless (R-03), bloqueio de
  login via `find_user` (existente).
- F2 bootstrap: `backend/scripts/seed_first_admin.py` (desenhado no plano
  §1.3 — ainda não existe) + runbook (planejado), exposição de credenciais,
  seed em produção, rotação (NFR-MVP-005).
- Extensão aditiva do contrato de identidade (REQ-P1-005): estrutura de
  claims, fluxos de emissão/refresh, não regressão.
- Auditoria das operações de identidade (NFR-MVP-002; plano §1.2/§1.15).
- Validação de entrada: payloads (schemas Pydantic), paginação/limit da
  listagem, injection (consultas Mongo, parâmetros de query/path).
- Autorização/isolamento: `require_roles`, `_validate_workspaces`,
  tenant-scoping, papel inválido em token.

### 2.2 Escopo excluído / não avaliado

- **Testes dinâmicos (DAST):** não executados — não há aplicação em execução
  com janela autorizada (`sdd/docs/security-process.md` §1/§7). Nenhum
  ataque, fuzzing ou teste de negação de serviço foi realizado.
- Código frontend de F1 (ainda não existe); a avaliação do frontend limita-se
  aos padrões baseline (`lib/authorization.ts`, sessão em `sessionStorage`).
- Cadeia de suprimentos/dependências (atribuição do `sdd-vulnerability`),
  LGPD formal (atribuição do `sdd-lgpd`; registrado apenas que membros
  expõem username/papel — dados pseudônimos de equipe), criptografia de rede
  e hardening de infra Docker.
- Superfícies de identidade fora do escopo F1/F2 além do necessário para
  contexto (OIDC discovery/JWKS, consumers) — inspecionadas passivamente, sem
  aprofundamento.

### 2.3 Metodologia

1. Leitura integral das entradas obrigatórias (instruções do workspace,
   papel canônico do agente, specification/plan/analysis aprovados, brief).
2. Modelagem de ameaças com STRIDE como apoio (`sdd-security.agent.md` §4.2)
   sobre a superfície proposta; OWASP API Security Top 10 como checklist
   (quebra de controle de autenticação/autorização de objeto, exposição de
   dados, má configuração de autorização, injeção).
3. Verificação direta dos âncoras de código citados no plano (todos
   conferidos em `d81397c`; ver §6), distinguindo controles implementados
   (baseline) de controles planejados (F1/F2).
4. Classificação de severidade conforme `sdd-security.agent.md` §5;
   `blocking` é decisão de política separada — nenhum achado viola política
   explicitamente fornecida nem cria risco crítico para o release; portanto
   nenhum foi marcado `blocking: true`.

## 3. Componentes, interfaces e fronteiras de confiança

| Componente/Interface | Fronteira | Papel na avaliação |
|---|---|---|
| `POST /api/v1/identity/users` (existente) | externa → API; ADMIN via Bearer | criação com papel (REQ-P1-002) |
| `GET /api/v1/identity/users?workspace_id` (novo) | externa → API; ADMIN | listagem de membros (REQ-P1-001) |
| `PATCH /api/v1/identity/users/{user_id}` (novo) | externa → API; ADMIN | papel/desativação (REQ-P1-003/004) |
| `POST /identity/users/token` + `/users/token/refresh` + OIDC token (existentes) | externa → API; sem autenticação prévia | emissão/refresh; alvo de brute force e do limite de propagação |
| `IdentityService` / `MongoIdentityRepository` | serviço → MongoDB | tenant-scoping, `active`, claims |
| `OidcTokenIssuer` / `JwtTokenVerifier` | assinatura/verificação JWT | integridade de claims (HS256/RS256) |
| `AuditService` (`audit_events`) | serviço → MongoDB | repúdio/atribuição (NFR-MVP-002) |
| `seed_first_admin.py` (planejado) | operação server-side → banco/API interna | bootstrap F2; exposição de credenciais |
| Runbook (planejado) | operacional | limites residuais documentados, lockout, recovery |

Ativos cujo comprometimento causa dano: papéis/claims (controle de acesso a
todo o workspace), credenciais de usuários/consumers (autenticação), trilha de
auditoria (repúdio), disponibilidade do piloto (lockout de ADMIN).

## 4. Modelagem de ameaças (STRIDE — síntese)

- **Spoofing:** brute force em `POST /identity/users/token` (sem rate limit —
  SEC-009, existente); vazamento da senha do admin semeado via argv/shell
  history (SEC-003). Mitigação parcial: scrypt com salt por usuário torna o
  brute force caro (`identity_service.py:28-35`).
- **Tampering:** alteração não autorizada de papel/claims. Caminhos
  verificados: apenas ADMIN altera papéis (`admin_dependency`,
  `identity_router.py:50`); claims são assinados (`oidc.py:69-71`) e
  verificados com validação de papel suportado (`security.py:50-60`); não há
  caminho identified para não-ADMIN escalar a ADMIN. A alteração legítima de
  papel é user-global e pode cruzar workspaces quando há sobreposição
  (SEC-005 — contida, exige ADMIN de workspace sobreposto).
- **Repudiation:** ações administrativas sem trilha — hoje `create_user` não
  audita (verificado: `identity_service.py` não referencia `AuditService`);
  o plano corrige (eventos `identity.user.created/roles_updated/deactivated`
  + `updated_at`/`updated_by`). Requisito de não inclusão de material de
  credencial nos eventos: SEC-007.
- **Information disclosure:** listagem de membros expõe username/papel/
  workspaces/situação — restrita a ADMIN do próprio workspace; erros 403/404
  sem revelação de dados (padrão AC-MVP-001). Vazamento potencial via janela
  de token pós-desativação (SEC-001) e listagem sem limite (SEC-004 — mais
  carga/exposição de metadados do que confidencialidade).
- **Denial of service:** listagem sem limite (SEC-004); ausência de rate
  limit (SEC-009, existente); reconsulta no refresh fail-closed pode derrubar
  refresh legítimo se o banco falhar (R-12 — aceito, comportamento consistente
  com fail-closed).
- **Elevation of privilege:** o eixo central desta avaliação — ver §5
  (SEC-001, SEC-005, SEC-006) e §7 (análise dedicada de escalação).

## 5. Achados

> Formato: ID, título, categoria, severidade, confiança, `blocking`,
> momento de tratamento (**antes do código** = restrição de design imposta
> agora; **durante/depois** = implementação/operacional/futuro).

### SEC-001 — Janela residual de propagação de desativação/papel pode chegar a 24 h (não 7200 s)

- **Categoria:** authorization / architecture • **Severidade:** MEDIUM •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante a
  implementação (runbook, passo 9) e registro no relatório de entrega
- **Descrição:** o plano §2.4 documenta o limite residual como "TTL padrão
  7200 s" (`settings.py:34`). Porém os contratos existentes permitem ao
  cliente solicitar TTL de access token de até 86400 s:
  `UserTokenRequest.expires_in_seconds` e `RefreshTokenRequest.expires_in_seconds`
  têm `le=86400` (`identity_schemas.py:51-55,66-68`), e
  `POST /identity/users/token/refresh` usa o valor do request
  (`identity_router.py:128-141`). Apenas a rota OIDC usa o TTL das settings
  (`identity_router.py:165,200`). Além disso, `identity_refresh_token_ttl_seconds`
  default é `0` (`settings.py:35`) — com o default, o caminho de refresh não
  existe e a reconsulta do plano (§2.4) não tem efeito: a desativação passa a
  valer apenas no próximo **login** (bloqueado por `find_user`,
  `identity_repository.py:88-91`), e tokens já emitidos seguem válidos até
  expirar. A observação já constava na validação do plano (§9.9 item 3), mas o
  plano mantém "7200 s" como limite documentado.
- **Cenário de ataque:** ADMIN desativa membro comprometido; o membro mantém
  acesso com o access token já emitido por até o TTL do token — na prática,
  até 24 h se emitido com `expires_in_seconds=86400` (ou o TTL da settings se
  emitido via OIDC). Com refresh desabilitado (default), não há encerramento
  antes da expiração.
- **Impacto:** acesso indevido residual após desativação/alteração de papel;
  afeta REQ-P1-004/AC-P1-005 ("perde o acesso") e REQ-P1-003 dentro da janela.
- **Controles existentes:** reconsulta fail-closed no refresh (planejada)
  encerra a renovação quando o refresh está habilitado; bloqueio de login para
  desativado (implementado); JWT assinado (sem forja de claims). Insuficiente
  para tokens já emitidos — limite inerente de JWT stateless (NFR-MVP-006),
  aceito no plano (§3 limites (i)).
- **Remediação recomendada:** (a) o runbook/relatório deve documentar o
  **pior caso real (86400 s)** e o fato de que com `refresh_ttl=0` a
  desativação só vale no próximo login; (b) para encurtar a janela, reduzir
  `identity_access_token_ttl_seconds` em produção (decisão operacional) ou
  limitar `expires_in_seconds` nas rotas de token de usuário (alteração de
  contrato — decisão futura/PO); (c) manter a reconsulta no refresh como
  planejado.
- **Verificação:** seção no runbook com os números corretos; teste de
  integração: usuário desativado não renova (plano §6 AC-P1-005); teste
  unitário: refresh emite claims do documento atual (plano §6 AC-P1-004).
- **Requisitos afetados:** REQ-P1-003, REQ-P1-004, AC-P1-004/005; NFR-MVP-006.

### SEC-002 — Ausência de rotação de senha de usuário na API (lacuna existente; F1/F2 ampliam o uso)

- **Categoria:** authentication / secrets • **Severidade:** MEDIUM •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** registrar como
  futura decisão/requisito (depois; não introduzida por F1)
- **Descrição:** existe `POST /identity/consumers/{client_id}/credentials`
  (rotação de secret de consumer, `identity_router.py:81-90`,
  `identity_service.py:106-122`), mas **não existe** equivalente para usuário:
  nenhuma rota altera `password_hash` após a criação. Verificado em
  `identity_router.py` (rotas completas) e `identity_service.py` (sem método de
  atualização de credencial de usuário).
- **Cenário de ataque:** senha do primeiro ADMIN semeado (F2) ou de membro
  criado via F1 comprometida (phishing, reuso, vazamento) → sem caminho de API
  para revogar; exige intervenção direta no banco.
- **Impacto:** persistência do comprometimento de conta até intervenção
  operacional; agrava SEC-001 (janela de token) e o risco de seed (SEC-003).
- **Controles existentes:** senha mínima 12 caracteres + scrypt por usuário;
  desativação de usuário encerra novos logins (não a credencial em si).
- **Remediação recomendada:** registrar como lacuna pós-piloto com
  recomendação de requisito "rotação de senha de usuário" (novo run/demanda);
  para o piloto, o runbook deve orientar: senha do admin semeado forte, única
  e de uso restrito; em caso de comprometimento, procedimento operacional de
  desativação (F1) + troca manual via banco documentado pelo operador de infra.
- **Verificação:** decisão registrada (PO); procedimento no runbook.
- **Requisitos afetados:** NFR-MVP-005 (contexto); REQ-P1-006 (runbook).

### SEC-003 — Script de seed: risco de exposição da senha via argv/shell history (design do passo 9)

- **Categoria:** secrets / exposure • **Severidade:** LOW • **Confiança:**
  HIGH • **blocking:** `false` • **Tratar:** **antes do código** — restrição
  de design imposta agora ao script `seed_first_admin.py` (ainda não existe;
  passará a existir no passo 9)
- **Descrição:** o plano §1.3 desenha o script aceitando `--username`,
  `--password`, `--workspace-id`. Senha em argv é visível em `ps`/listagens de
  processo e tende a gravar-se no shell history do operador — exatamente a
  classe de exposição que NFR-MVP-005 quer evitar (o plano já acerta ao manter
  o script server-side, sem API/frontend).
- **Cenário de ataque:** operador semeia o admin com senha em argv; senha fica
  em history/Processo legível por outros processos/usuários do host →
  comprometimento do primeiro ADMIN.
- **Impacto:** comprometimento total da superfície administrativa (ADMIN).
- **Controles existentes:** nenhum (script não existe); a reutilização de
  `IdentityService.create_user` garante hash scrypt e validações (bom).
- **Remediação recomendada:** o script deve aceitar a senha **apenas** via
  variável de ambiente (ex.: `FLUXIUM_SEED_ADMIN_PASSWORD`) ou prompt
  interativo (`getpass`, stdin); nunca via argv; nunca registrar a senha em
  log/saída; em caso de username já existente, falhar com mensagem clara sem
  sobrescrever (evitar seed duplicado/acidental). Runbook documenta o formato
  de invocation sem senha em texto plano persistente (usar `env`/prompt e
  limpar history).
- **Verificação:** revisão de código do script (passo 9) confirmando ausência
  de `--password` em argv; walkthrough do runbook (AC-P1-007) com o formato
  adotado.
- **Requisitos afetados:** REQ-P1-006, NFR-MVP-005.

### SEC-004 — Listagem de membros sem limite/paginação (`GET /identity/users`)

- **Categoria:** abuse / availability (API) • **Severidade:** LOW •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante a
  implementação (passo 2)
- **Descrição:** o plano §1.2 op. 1 e §1.14 definem
  `list_members_by_workspace(tenant_id, workspace_id)` retornando todos os
  usuários do workspace, sem `limit`. O padrão estabelecido do backend pagina
  ou limita listagens (ex.: `GET /proposals` com `limit` `ge=1, le=100`,
  `proposals/router.py:55`; auditoria com cursor, `audit/service.py:57-92`).
- **Cenário de ataque/impacto:** workspace grande → resposta grande e consulta
  sem cota; DoS leve e degradação de latência (contra o espírito de
  NFR-MVP-003). Volume do piloto torna o risco baixo.
- **Remediação recomendada:** aplicar limite explícito (ex.: `limit` padrão
  50, máx. 200) ou paginação por cursor; documentar o comportamento; se a
  equipe decidir aceitar "sem limite" para o piloto, registrar o limite
  aceito no relatório de entrega.
- **Verificação:** teste unitário do roteador (limite aplicado); integração
  com índice `(tenant_id, workspace_ids)` (plano §1.16).
- **Requisitos afetados:** REQ-P1-001; NFR-MVP-003 (contexto).

### SEC-005 — Alteração de papel é user-global; regra de "workspace em comum" permite impacto cross-workspace

- **Categoria:** authorization • **Severidade:** LOW • **Confiança:** MEDIUM •
  **blocking:** `false` • **Tratar:** durante a implementação (passo 2:
  testes + documentação)
- **Descrição:** papéis são por usuário (documento `identity_users`,
  `identity_service.py:59-68`), não por workspace. O plano §1.2 op. 2 permite
  `PATCH` quando há "sobreposição de workspaces" entre principal e alvo — ou
  seja, um ADMIN do workspace A pode alterar os papéis de um usuário que
  pertence a A **e** B, afetando o acesso em B. A specification (§12) fala em
  "membro do workspace autorizado"; a regra de sobreposição é mais ampla.
- **Cenário de ataque:** ADMIN de A degrada/promove papéis de um usuário
  compartilhado de A∩B; efeito colateral fora do workspace que o ADMIN
  gerencia. Exige privilégio ADMIN e sobreposição de workspace — contorno
  adequado para o piloto (provavelmente single-workspace).
- **Remediação recomendada:** implementar a checagem de sobreposição como
  planejada; adicionar teste unitário do caso de sobreposição (comportamento
  documentado); documentar a semântica "papel é do usuário, vale em todos os
  workspaces do usuário" no runbook/entrega; se no futuro for necessário
  escopo por workspace → nova decisão de produto (não é desta entrega).
- **Verificação:** testes AC-P1-001/002 + caso de sobreposição.
- **Requisitos afetados:** REQ-P1-003, AC-P1-002.

### SEC-006 — Sem guard de código para auto-desativação / último ADMIN (alinhamento com R-10; runbook obrigatório)

- **Categoria:** authorization / availability • **Severidade:** LOW •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante/depois
  (runbook, passo 9)
- **Descrição:** o plano R-10 registra explicitamente que o guard de código
  ("admin não desativa a si mesmo / não desativa o último ADMIN ativo") **não
  é requisito aprovado** e que a mitigação é operacional no runbook. A
  avaliação de segurança confirma que isso é aceitável **desde que** o runbook
  materialize o controle: (a) passo obrigatório "manter ≥1 ADMIN ativo antes de
  desativar"; (b) procedimento de recuperação para lockout acidental —
  relevante porque **reativação não existe na API** (`active` aceita apenas
  `false`, plano §1.2/R-14; specification §11 prevê só `ATIVO -> DESATIVADO`),
  logo desativação acidental exige intervenção no banco.
- **Cenário de ataque/impacto:** ADMIN desativa a si mesmo ou o último admin →
  workspace sem gestão de membros até intervenção operacional (disponibilidade
  da superfície administrativa; não é escalação de privilégio).
- **Remediação recomendada:** runbook com os dois passos acima; considerar
  submeter ao PO, como candidato a controle futuro, o guard de código
  (coerente com R-10); sem alteração de escopo agora.
- **Verificação:** walkthrough do runbook (AC-P1-007) cobrindo o cenário.
- **Requisitos afetados:** REQ-P1-004, AC-P1-007; risco R-10 do plano.

### SEC-007 — Auditoria de identidade: não registrar material de credencial; exigir actor e versões

- **Categoria:** logging / repudiation • **Severidade:** INFO •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante a
  implementação (passo 2 — revisão de código + testes)
- **Descrição:** o plano §1.2 injeta `AuditService` em `IdentityService` com
  eventos `identity.user.created/roles_updated/deactivated` (before/after).
  Observação de segurança: os eventos (`audit/models.py`,
  `audit/service.py:17-55`) não devem carregar `password_hash`, `password_salt`
  ou qualquer segredo; `metadata` deve conter apenas papéis/situação/workspaces
  e identificadores. O ator de cada evento deve ser o `subject` do ADMIN
  autenticado (`updated_by` no documento + `actor` no evento), garantindo
  atribuição (NFR-MVP-002). Um evento por workspace afetado (como planejado)
  mantém a trilha visível por workspace sem vazar entre tenants.
- **Remediação recomendada:** requisitos de implementação acima; teste unitário
  asserindo conteúdo do evento (sem campos de credencial) para os três eventos.
- **Verificação:** testes de auditoria do passo 2; revisão de código.
- **Requisitos afetados:** NFR-MVP-002; REQ-P1-002/003/004.

### SEC-008 — Requisitos da reconsulta no refresh (fail-closed, tenant-scoped) — restrição de implementação

- **Categoria:** authorization / tenant isolation • **Severidade:** INFO •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante a
  implementação (passos 2–3)
- **Descrição:** a reconsulta do documento de usuário no refresh (plano §2.4)
  é o controle central de propagação e está bem desenhada; para não introduzir
  regressão, impõem-se as seguintes restrições derivadas do código baseline:
  1. o lookup do usuário deve ser **tenant-scoped pelo `tenant_id` do
     documento de refresh** (não pelo `realm` do request — a rota OIDC passa
     `realm` como `tenant_id`, `identity_router.py:166-171`; o documento de
     refresh já carrega `tenant_id`, `identity_service.py:247`);
  2. usuário ausente **ou** `active: false` → `PermissionError` → 401 sem
     revelar motivo (fail-closed, R-12);
  3. claims `roles`/`workspace_ids` emitidos do documento **atual**, mantendo
     o fallback `_resolve_workspace_ids` (default workspace) e a **estrutura**
     de claims idêntica (REQ-P1-005/AC-P1-006);
  4. manter single-use/rotação do refresh token (já existente,
     `identity_repository.py:125-145`) e o hashing (sha256,
     `identity_service.py:42-43`);
  5. o método novo de lookup por id deve ser adicionado ao `Protocol`
     (`identity_port.py`, `identity_repository.py:8-40`) e mantido
     tenant-scoped (`find_member_by_id(user_id, tenant_id)` como no plano).
- **Cenário evitado:** refresh emitindo claims de snapshot antigo (status quo —
  `identity_service.py:215-222` emite de `document["roles"]` do refresh doc) ou
  lookup não tenant-scoped (vazamento cross-tenant).
- **Verificação:** integração opt-in (passo 3): desativado não renova; papel
  novo vale pós-refresh; tenant divergente falha; suíte existente de identidade
  verde (AC-P1-006).
- **Requisitos afetados:** REQ-P1-003/004/005; NFR-MVP-001/006.

### SEC-009 — Ausência de rate limiting nas rotas de token (existente; não introduzida por F1)

- **Categoria:** abuse • **Severidade:** LOW • **Confiança:** HIGH •
  **blocking:** `false` • **Tratar:** registrar (depois/pós-piloto)
- **Descrição:** `POST /identity/users/token`, `/identity/token` e a rota OIDC
  (`identity_router.py:93-141,144-218`) não têm rate limit/lockout. F1 não
  adiciona endpoints não autenticados novos (as operações administrativas
  exigem Bearer ADMIN), portanto não amplia esta superfície.
- **Impacto:** brute force de senha viável em princípio; mitigado por scrypt
  (n=2^14, r=8 — `identity_service.py:28-35`) e por ser ambiente de piloto
  interno. Risco registrado, não bloqueante.
- **Remediação recomendada:** candidatear rate limiting (ou lockout progressivo)
  para decisão futura/PO; nada a fazer no escopo desta entrega.
- **Requisitos afetados:** nenhum direto (hardening).

### SEC-010 — Runbook deve incluir pré-requisitos de configuração de credenciais/chaves

- **Categoria:** secrets / configuration • **Severidade:** INFO •
  **Confiança:** HIGH • **blocking:** `false` • **Tratar:** durante/depois
  (conteúdo do runbook, passo 9)
- **Descrição:** `identity_jwt_secret`/chaves RS256 defaultam vazias
  (`settings.py:27-33`); sem configuração, emissão/verificação falham com
  503/RuntimeError (`oidc.py:94-105`, `security.py:71-79`) — falha segura
  (fail-closed), mas o bootstrap exige decisão operacional documentada: qual
  algoritmo (HS256 vs RS256), origem do secret, rotação de chave, e que a
  senha do admin semeado não seja reutilizada. O runbook de F2 é o lugar
  natural; nenhuma superfície nova é criada.
- **Remediação recomendada:** seção "Configuração de segurança" no runbook
  (chaves JWT, TTLs de access/refresh — vinculada a SEC-001, política de
  senha — vinculada a SEC-002/SEC-003).
- **Verificação:** revisão do runbook no walkthrough (AC-P1-007).
- **Requisitos afetados:** REQ-P1-006.

## 6. Controles existentes verificados (evidência — baseline `d81397c`)

| Controle | Evidência | Estado |
|---|---|---|
| Operações administrativas restritas a ADMIN; 403 sem revelar dados | `identity_router.py:50-64` (`admin_dependency = require_roles(UserRole.ADMIN)`); `authorization.py:10-18` | implementado (baseline) |
| Bloqueio de login de usuário desativado | `identity_repository.py:88-91` (`find_user` filtra `active: True`); teste fake correspondente `test_identity_service.py:24-34` | implementado (baseline) |
| Senha com scrypt + salt por usuário; comparação constant-time | `identity_service.py:28-35,65-69,180-182` | implementado (baseline) |
| Refresh token: opaque 48 bytes, hash sha256, single-use (`used_at`), rotação, TTL index | `identity_service.py:38-43,233-261`; `identity_repository.py:120-145`; `test_identity_service.py:164-190` | implementado (baseline) |
| Validação de payload: username pattern, senha ≥12, papéis como enum Pydantic (`422` para papel inválido), `workspace_ids` ≥1 | `identity_schemas.py:9-13`; `auth_model.py:8-12` | implementado (baseline); F1 mantém via `set[UserRole]` (plano §1.11) |
| Isolamento de workspace na criação: subconjunto dos workspaces do principal → 403 | `identity_service.py:287-290` (`_validate_workspaces`); `identity_router.py:63-64`; teste `test_identity_service.py:154-161` | implementado (baseline); F1 replica o padrão (plano §1.2) |
| Tenant-scoping em consultas de identidade | `identity_repository.py:88-101,106-118,125-145` | implementado (baseline); F1 exige nos 3 métodos novos (plano §1.14) |
| Bearer obrigatório; papel não suportado no token → 401 | `security.py:50-60,106-111` | implementado (baseline) |
| JWT assinado (HS256/RS256), verificação com `sub`/`exp` obrigatórios, audience/issuer opcionais configuráveis | `oidc.py:26-72`; `security.py:80-91` | implementado (baseline) |
| `UserResponse` não expõe segredos (NFR-MVP-005 para usuários) | `identity_schemas.py:16-22` | implementado (baseline) |
| Auditoria com actor/versões/correlation-id; índice composto por `(tenant_id, workspace_id, resource, resource_id)` | `audit/service.py:17-55`; `audit/repository.py:53` (via plano §1.16) | implementado (baseline); F1 injeta eventos (planejado) |
| `create_user` **não** audita hoje | verificado: `identity_service.py` não referencia `AuditService` | lacuna confirmada; corrigida no plano (§1.2) |
| Refresh emite de **snapshot** do documento de refresh (sem reconsulta) | `identity_service.py:215-222` (claims de `document["roles"]`/`document["workspace_ids"]` do refresh doc); snapshot em `_with_refresh_token` (`:243-255`) | lacuna confirmada; corrigida no plano (§2.4) — ver SEC-008 |
| Suíte de identidade existente como base de não regressão (AC-P1-006) | `tests/unit/test_identity_router.py` (6 testes), `test_identity_service.py` (5), `test_auth.py`, `tests/integration/test_identity_mongo.py`, `test_oidc_rs256.py` | implementado (baseline) |
| Listagens do backend usam limite/cursor (padrão) | `proposals/router.py:55` (`limit` `le=100`); `audit/service.py:57-92` (cursor) | implementado (baseline); F1 ainda sem limite — SEC-004 |

## 7. Análise dedicada — escalação de privilégio (R-02)

Perguntas do escopo e conclusões com evidência:

1. **ADMIN pode criar ADMIN?** Sim — `CreateUserRequest.roles` aceita qualquer
   `UserRole` (`identity_schemas.py:12`) e `POST /identity/users` é restrito a
   ADMIN. Isso é **by design** na specification aprovada (REQ-P1-002 lista
   `ADMIN` entre os papéis atribuíveis; §12). Não é vulnerabilidade nova;
   registrar como risco aceito de separação de tarefas em escala de piloto
   (um ADMIN comprometido pode criar outros ADMINs). Mitigação: auditoria de
   criação (plano), runbook (menor privilégio operacional).
2. **ADMIN pode alterar o próprio papel / desativar a si mesmo?** Sim, não há
   auto-exclusão no desenho; consequências são de disponibilidade (lockout),
   não de escalação — tratado em SEC-006/R-10 (decisão PO: sem guard de
   código; runbook).
3. **Não-ADMIN pode escalar?** Não foi encontrado caminho: todas as operações
   de F1 exigem `ADMIN` (`admin_dependency`); claims são assinados; papel
   inválido no token → 401; criação/alteração de papéis passa por
   `_validate_workspaces`/tenant-scoping. O único vetor de claims fora do JWT
   é a rotação de credenciais de consumer (ADMIN-only, existente).
4. **Desativar o último ADMIN?** Possível via API; sem guard (R-10) — risco
   operacional documentado (SEC-006).
5. **Propagação:** reconsulta no refresh (SEC-008) faz papel/desativação
   valerem no ciclo de renovação; limite residual de token emitido documentado
   (SEC-001).

## 8. Premissas, exclusões e evidências indisponíveis

- Avaliação de **desenho**: F1/F2 não estão codificados; conclusões sobre o
  código novo são condicionais ao plano aprovado. Os achados SEC-003/004/007/008
  são restrições a incorporar na implementação, não bugs confirmados.
- Nenhum teste dinâmico executado (sem alvo autorizado); nenhum segredo
  descoberto/exposto neste relatório (nenhum material de credencial foi lido
  de configuração real — apenas defaults de código).
- A premissa de piloto com poucos workspaces/equipe reduz a materialidade de
  SEC-004/SEC-005; se o piloto escalar multi-workspace, reavaliar.
- Evidências não verificadas diretamente nesta avaliação: conteúdo futuro do
  runbook (não existe), do script seed (não existe) e dos testes novos
  (planejados); a revisão destes na etapa 7 (code review) deve conferir o
  cumprimento das restrições SEC-003/004/007/008.

## 9. Mitigações priorizadas e testes de validação sugeridos

| Prioridade | Achado | Ação | Onde |
|---|---|---|---|
| 1 (antes do código) | SEC-003 | Senha do seed só via env/prompt; nunca argv; sem log de credencial | `seed_first_admin.py` (passo 9) |
| 2 (durante) | SEC-008 | Reconsulta fail-closed tenant-scoped no refresh + testes | passos 2–3 |
| 2 (durante) | SEC-007 | Eventos de auditoria sem material de credencial; actor = subject | passo 2 |
| 2 (durante) | SEC-004 | Limite/paginação na listagem de membros (ou registro do limite aceito) | passo 2 |
| 2 (durante) | SEC-005 | Teste do caso de sobreposição + documentação da semântica user-global | passo 2 |
| 3 (durante/depois) | SEC-001 | Runbook documenta pior caso 86400 s e `refresh_ttl=0`; decisão de TTL | passo 9 |
| 3 (durante/depois) | SEC-006 | Runbook: ≥1 ADMIN ativo + recuperação de lockout | passo 9 |
| 3 (durante/depois) | SEC-010 | Seção de configuração de chaves/TTL no runbook | passo 9 |
| 4 (depois/registrar) | SEC-002 | Rotação de senha de usuário → futura decisão/PO | pós-piloto |
| 4 (depois/registrar) | SEC-009 | Rate limiting de token → futura decisão/PO | pós-piloto |

Testes de validação já planejados no plano e confirmados como suficientes para
os achados: `test_identity_members.py` (AC-P1-001..005), integração MongoDB
opt-in (refresh reconsultado, desativado bloqueado, tenant), suíte existente de
identidade (AC-P1-006), walkthrough do runbook (AC-P1-007). Sugestão adicional
feita neste relatório: teste do caso de sobreposição de workspace (SEC-005) e
asserção de conteúdo dos eventos de auditoria (SEC-007).

## 10. Status geral e revisão humana

- **Status:** `WARNING` — 10 achados (0 blocking; 2 MEDIUM, 5 LOW, 3 INFO),
  todos com mitigação identificada e momento de tratamento definido.
- **Recomendação de gate (passo 1):** condição atendida — relatório sem achado
  `blocking` não tratado; **APTO** para prosseguir com os passos 2–4 (código de
  F1), desde que as restrições de implementação (§9, prioridades 1–2) sejam
  incorporadas e verificadas na revisão de código (etapa 7).
- **Decisão humana:** a aprovação formal do gate e a aceitação dos riscos
  residuais (SEC-001, SEC-006, SEC-002, SEC-009) são atribuição do PO/
  responsável técnico via `sdd/scripts/control.py` — este relatório não
  registra gate nem transição de run (`sdd/docs/security-process.md` §4).
- Revisão de segurança recomendada novamente na etapa 7 (revisão independente
  da implementação), confirmando o cumprimento das restrições SEC-003/004/007/008
  no código real (`sdd/docs/security-process.md` §2).

---

## Apêndice A — Envelope comum de resultado (resumo)

```json
{
  "agent_id": "sdd-security",
  "agent_name": "Security Assessment",
  "status": "WARNING",
  "summary": "Avaliacao independente do desenho de F1/F2 (run pilar-1-fechar-piloto, passo 1). Nenhum achado blocking. Superficie administrativa restrita a ADMIN com tenant-scoping e extensao aditiva de claims conforme spec aprovada. 10 achados (2 MEDIUM, 5 LOW, 3 INFO) com mitigacoes antes/durante/depois. Veredito: APTO para prosseguir com F1 condicional as restricoes de implementacao.",
  "scope": {
    "target": "F1 (gestao de membros: GET/POST/PATCH /identity/users) e F2 (seed_first_admin.py + runbook) — desenho no implementation-plan aprovado + codigo baseline d81397c",
    "included": [
      "superficie administrativa F1 (escalacao de privilegio, autorizacao, isolamento)",
      "propagacao de papel/desativacao (reconsulta no refresh, limite JWT stateless)",
      "F2 bootstrap (exposicao de credenciais, seed, rotacao)",
      "extensao aditiva do contrato de identidade (REQ-P1-005)",
      "auditoria (NFR-MVP-002), validacao de entrada, paginacao, injection"
    ],
    "excluded": [
      "testes dinamicos (sem alvo em execucao autorizado)",
      "codigo frontend de F1 (nao implementado)",
      "cadeia de suprimentos/dependencias (sdd-vulnerability)",
      "LGPD formal (sdd-lgpd)"
    ],
    "artifacts_reviewed": [
      "docs/domains/product-management/pilar-1-fechar-piloto/specification.md",
      "docs/domains/product-management/pilar-1-fechar-piloto/implementation-plan.md",
      "docs/domains/product-management/pilar-1-fechar-piloto/analysis.md",
      "docs/domains/product-management/pilar-1-fechar-piloto/discovery-brief.md",
      "backend/app/shared/auth/* (identity_router, identity_service, identity_repository, identity_schemas, identity_port, security, authorization, auth_model, oidc)",
      "backend/app/config/settings.py",
      "backend/app/shared/audit/* (service, models, repository via anchors)",
      "backend/tests/unit/test_identity_router.py, test_identity_service.py",
      "sdd/docs/security-process.md, sdd/agents/sdd-security.agent.md"
    ]
  },
  "findings": [
    {"id": "SEC-001", "title": "Janela residual de propagacao ate 24h (86400s), nao 7200s documentado; refresh default 0", "category": "authorization", "severity": "MEDIUM", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-002", "title": "Ausencia de rotacao de senha de usuario na API (lacuna existente)", "category": "authentication", "severity": "MEDIUM", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-003", "title": "Seed: senha via argv/shell history (design do script)", "category": "secrets", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-004", "title": "Listagem de membros sem limite/paginacao", "category": "abuse", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-005", "title": "Papel user-global; regra de sobreposicao permite impacto cross-workspace", "category": "authorization", "severity": "LOW", "confidence": "MEDIUM", "blocking": false},
    {"id": "SEC-006", "title": "Sem guard de codigo para auto-desativacao/ultimo ADMIN (R-10; runbook obrigatorio)", "category": "authorization", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-007", "title": "Auditoria: nao registrar material de credencial; exigir actor/versoes", "category": "logging", "severity": "INFO", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-008", "title": "Restricoes de implementacao da reconsulta no refresh (fail-closed, tenant-scoped)", "category": "authorization", "severity": "INFO", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-009", "title": "Ausencia de rate limiting nas rotas de token (existente)", "category": "abuse", "severity": "LOW", "confidence": "HIGH", "blocking": false},
    {"id": "SEC-010", "title": "Runbook deve incluir pre-requisitos de chaves/TTL/politica de senha", "category": "secrets", "severity": "INFO", "confidence": "HIGH", "blocking": false}
  ],
  "coverage": {
    "areas_assessed": ["autorizacao", "isolamento tenant/workspace", "ciclo de vida de tokens", "gestao de credenciais (design)", "auditoria", "validacao de entrada", "injection", "abuse/DoS (parcial)"],
    "areas_not_assessed": ["DAST/runtime", "frontend (codigo novo)", "dependencias", "criptografia de transporte", "LGPD"],
    "requirements_analyzed": 7,
    "requirements_total": 12
  },
  "limitations": [
    "avaliacao de desenho (pre-implementacao); codigo F1/F2 nao existe",
    "sem testes dinamicos (nenhum alvo autorizado)",
    "runbook, script seed e testes novos ainda nao existem — verificacao pendente nas etapas seguintes"
  ],
  "human_review_required": true
}
```

## Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | Criação da avaliação de segurança independente (passo 1 da ordem de implementação, R-02/R-16) sobre F1/F2; 10 achados, nenhum blocking; veredito APTO condicional; nenhum gate registrado nem run alterado | sdd-security (agente standalone) |