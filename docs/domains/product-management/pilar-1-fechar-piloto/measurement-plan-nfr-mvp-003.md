# Plano de medição — NFR-MVP-003 (F6)

> **Domínio:** `product-management` • **Feature:** `pilar-1-fechar-piloto`
>
> **Requisitos:** REQ-P1-009 (medição da NFR-MVP-003) • AC-P1-010 (plano +
> relatório de medição)
>
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json` (este documento
> não registra gate nem altera o run)
>
> **Artefatos relacionados:**
>
> - `docs/domains/product-management/pilar-1-fechar-piloto/specification.md`
>   (aprovada; REQ-P1-009, §9.6, decisão PO Q7, QO-002);
> - `docs/domains/product-management/pilar-1-fechar-piloto/implementation-plan.md`
>   (aprovado; §1.6, §2.6, risco R-05);
> - `backend/load/k6/nfr-mvp-003.js` + `backend/load/k6/README.md` (cenários
>   k6 versionados);
> - `docs/domains/product-management/pilar-1-fechar-piloto/runbook-bootstrap.md`
>   (bootstrap do ADMIN de medição);
> - `docs/domains/product-management/mvp/reviews/mvp-independent-review.md`
>   (achado #5 — índices de banco).

---

## 1. Objetivo

Medir a latência **P95 ≤ 500 ms em operações sem IA** (NFR-MVP-003, alvo
sujeito a validação — specification §8) por meio de cenários k6
versionados, produzindo evidência mensurável para a avaliação do ciclo do
piloto (specification §2, contexto F6). O plano cobre: pré-requisitos,
cenários, carga, critério de aceitação, execução e relatório (REQ-P1-009
(a)–(f)).

**Status da execução:** o plano está elaborado e os scripts validados (smoke
local — seção 7), mas a **execução da medição está bloqueada por QO-002**
(responsável pela medição e definição do ambiente produtivo a definir pelo
Product Owner `tiagoBarbano`). Nenhuma data, responsável ou resultado de
medição produtiva é presumido neste documento.

## 2. Pré-requisitos

### 2.1 Índices de banco (achado #5 da revisão independente `mvp`) — REQ-P1-009(a)

Criar os índices **antes da medição** (modelo "scripts no deploy", plano
§2.6; `backend/app/main.py` continua sem hook de lifespan — risco aceito da
revisão):

```bash
# a partir do diretório backend/
PYTHONPATH=. uv run python scripts/create_feature_indexes.py
PYTHONPATH=. uv run python scripts/create_identity_indexes.py
```

Inclui o índice de listagem de membros `(tenant_id, workspace_ids)`
(plano §1.16). Sem os índices, as consultas tenant/workspace degradam para
collection scan — a medição mediria o problema, não a capacidade.

### 2.2 Ambiente — SEMPRE produtivo (decisão PO Q7) — REQ-P1-009(c)

A medição é executada **somente no ambiente produtivo** do piloto
(specification §9.6 e §9.7; decisão do PO Q7 — não Docker local). Medição
fora do ambiente produtivo **não é aceita como evidência** para a validação
da NFR-MVP-003; o relatório deve documentar o ambiente (seção 6).

- **QO-002 (bloqueio de execução):** responsável pela medição e definição
  concreta do ambiente produtivo (host, janela, acesso) — aberta; a
  elaboração do plano não foi bloqueada, a execução sim.
- O ambiente produtivo deve ter os índices da seção 2.1 e o workspace
  dedicado da seção 3.3.

### 2.3 Identidades

1. **ADMIN de bootstrap** com acesso ao workspace de medição — seedado
   conforme `runbook-bootstrap.md` (SEC-003: senha apenas via
   `FLUXIUM_SEED_ADMIN_PASSWORD` ou prompt, nunca em argv).
2. **Usuário dedicado de medição** (`k6-measurement`, papel `CONTRIBUTOR` —
   leitura em todos os cenários + escrita no cenário de oportunidade) —
   criado/reutilizado pelo setup do script via `POST /api/v1/identity/users`
   (mesmo endpoint da UI Admin — F1; plano §1.6) e autenticado via
   `POST /api/v1/identity/users/token`. Credenciais apenas por variáveis de
   ambiente (nunca hardcoded, nunca em argv).

### 2.4 Ferramenta

[k6](https://k6.io) instalado no host de execução (decisão 2.6: cenários
versionados, P95 por cenário direto na saída, zero alteração de backend —
risco R-05). Versão usada na validação: **k6 v0.54.0**. O repositório não
versiona o binário.

## 3. Cenários (REQ-P1-009(b) — 5 cenários representativos, plano §1.6)

Todos sobre endpoints existentes; autenticação com o usuário dedicado de
medição (seção 2.3):

| # | Cenário | Endpoint(s) | Observações |
|---|---------|-------------|-------------|
| 1 | `products_list` | `GET /api/v1/products?workspace_id=...` | listagem (brief F-1) |
| 2 | `product_initiatives` | `GET /api/v1/products/{product_id}/initiatives` | leitura do overview; `product_id` criado no setup |
| 3 | `opportunity_crud` | `POST /api/v1/opportunities` + `PATCH /api/v1/opportunities/{id}` | CRUD de oportunidade; o PATCH altera apenas o título com `expected_version=1` (não transiciona estado — evita a máquina de estados RN-P1-001/RN-005 durante a medição) |
| 4 | `proposals_pending` | `GET /api/v1/proposals?status=PENDING` | listagem de pendências |
| 5 | `audit_events` | `GET /api/v1/audit-events?workspace_id=...&limit=20` | trilha de auditoria |

O setup do script também cria **1 produto de medição**
(`POST /api/v1/products`) para os cenários 2 e 3.

### 3.1 Critério de aceitação — REQ-P1-009(e)

**P95 ≤ 500 ms por cenário** (NFR-MVP-003), sobre `http_req_duration`
agregado do cenário (no cenário 3, POST+PATCH somados). Thresholds
implementados em `backend/load/k6/nfr-mvp-003.js`
(`http_req_duration{scenario:<nome>}: p(95)<500`) + `http_req_failed < 1%`.
O k6 encerra com exit code ≠ 0 quando a meta não é atingida — o resultado
desfavorável é reportado, não suprimido (seção 6).

### 3.2 Carga controlada (specification §9.6, passo 3)

- Executor `constant-vus` por cenário; **VUs por cenário** e **duração**
  parametrizáveis (`FLUXIUM_K6_VUS` padrão 10; `FLUXIUM_K6_DURATION` padrão
  `60s`; 5 cenários iniciam juntos → `5 × FLUXIUM_K6_VUS` VUs totais).
- Os valores padrão são ponto de partida; o responsável pela medição (QO-002)
  pode ajustá-los ao ambiente produtivo (ex.: reduzir VUs em janela de
  produção sensível). A definição final de carga é registrada no relatório.
- **Armadilha documentada:** não usar variáveis `K6_*` (ambiente ou `--env`)
  para parâmetros de carga — o k6 v0.54.0 interpreta `K6_<opção>` como
  override das próprias options e, com `options.scenarios`, a execução quebra
  (`executor default: function 'default' not found in exports`); os
  parâmetros usam o prefixo `FLUXIUM_K6_*` (verificado no smoke — seção 7).

### 3.3 Workspace dedicado de medição e dados residuais

Não há endpoint de exclusão para produto, oportunidade ou usuário de medição
no MVP. A execução cria, no workspace de medição:

- 1 produto por execução (`k6-measurement-product-<timestamp>`);
- oportunidades do cenário 3 (prefixo `k6-measurement-op-<vu>-<iter>-<timestamp>`),
  uma por iteração;
- o usuário `k6-measurement` (reaproveitado entre execuções).

Portanto:

1. usar **workspace dedicado** (`FLUXIUM_WORKSPACE_ID`), nunca misturar com
   dados do piloto;
2. os identificadores dos recursos criados são impressos pelo script
   (`[setup]`/`[teardown]`) para rastreabilidade;
3. a **limpeza** dos dados residuais (ex.: intervenção no banco por operador)
   é decisão operacional do responsável pela medição (QO-002), registrada no
   relatório — não há remoção automática.

## 4. Procedimento de execução (specification §9.6)

1. Criar/validar os índices (seção 2.1).
2. Confirmar ambiente produtivo e responsável (QO-002 respondido); documentar
   ambiente (host, janela, versão do backend, configuração de TTL de token).
3. Preparar identidades (seção 2.3): ADMIN de bootstrap via runbook; o
   usuário de medição é criado pelo próprio setup do script.
4. Executar com carga controlada e coletar P95 por cenário:

   ```bash
   # a partir da raiz do repositório
   FLUXIUM_BASE_URL='https://<api-producao>/api/v1' \
   FLUXIUM_TENANT_ID='<tenant-do-piloto>' \
   FLUXIUM_WORKSPACE_ID='<workspace-de-medicao>' \
   FLUXIUM_ADMIN_USERNAME='<admin-bootstrap>' \
   FLUXIUM_ADMIN_PASSWORD='<senha>' \
   FLUXIUM_MEASUREMENT_USERNAME='k6-measurement' \
   FLUXIUM_MEASUREMENT_PASSWORD='<senha>' \
   FLUXIUM_K6_VUS=10 FLUXIUM_K6_DURATION=60s \
   k6 run backend/load/k6/nfr-mvp-003.js
   ```

5. Emitir o relatório (seção 5) e entregá-lo ao PO.
6. Se a meta não for atingida: comunicar sem suavização (seção 6).

## 5. Relatório (REQ-P1-009(d))

Artefato: `measurement-report-nfr-mvp-003.md` (mesmo diretório desta
feature) — **a ser produzido após a execução produtiva** (bloqueada por
QO-002). Deve documentar:

- **ambiente** (produtivo — Q7; host/janela, versão do backend, índices
  aplicados, carga: VUs/duração por cenário);
- **cenários** executados (tabela da seção 3) e parâmetros;
- **resultados P95 por cenário** (saída do k6, seção
  `http_req_duration{scenario:...}`), taxa de falha e checks;
- comparação com a meta P95 ≤ 500 ms por cenário;
- dados residuais criados e decisão de limpeza;
- entrega ao Product Owner.

## 6. Comunicação de resultados desfavoráveis — REQ-P1-009(f)

Resultados desfavoráveis à meta **são comunicados ao PO sem suavização**
(ressalva do Reviewer, brief §8), podendo indicar **"NFR não atingível no
ambiente atual"** em vez de propor nova feature. Qualquer proposta de
mitigação (ex.: ajuste de infraestrutura, revisão do alvo) é decisão do PO e
exige registro próprio (novo requisito/run) — não é presumida neste plano.

## 7. Smoke local do script (validação — NÃO é evidência de NFR-MVP-003)

Validação de que os scripts **executam** (setup cria usuário/produto, 5
cenários executam, thresholds avaliados, P95 por cenário reportado). Pela
decisão Q7, os números do smoke **não validam a NFR-MVP-003** — a medição de
evidência é somente a produtiva.

> Smoke executado em 2026-12-22 com **k6 v0.54.0** contra instância local do
> backend (porta 8002) apontando para database dedicado de smoke
> (`fluxium_k6_smoke`, Mongo local rs0), ADMIN de bootstrap seedado via
> `runbook-bootstrap.md` e workspace `ws-k6-smoke`; carga de validação
> (`FLUXIUM_K6_VUS=2`, `FLUXIUM_K6_DURATION=10s`); dados de smoke removidos
> após a execução (database dropado; nenhum dado remanescente).

| Verificação | Resultado |
|-------------|-----------|
| Setup: login ADMIN de bootstrap | OK — HTTP 200 |
| Setup: criação do usuário de medição (`POST /identity/users`) | OK — HTTP 201 (reexecução com 409 reaproveita o usuário) |
| Setup: criação do produto de medição (`POST /products`) | OK — HTTP 201 |
| Cenários 1–5 executados (2 VUs/cenário, 10s) | OK — 6244 iterações completas, 0 interrompidas |
| Checks (status esperados por cenário) | OK — 100% (6690/6690); `http_req_failed` 0,00% (0/6690) |
| P95 por cenário vs. threshold `p(95)<500` | OK — todos os 5 cenários abaixo da meta (valores do smoke: `products_list` 16,37 ms; `product_initiatives` 22,25 ms; `opportunity_crud` 27,24 ms; `proposals_pending` 16,32 ms; `audit_events` 16,42 ms — **apenas validação de execução**, não evidência de NFR-MVP-003) |
| Exit code | 0 (thresholds atingidos) |
| Teardown | OK — identificadores dos dados residuais impressos |
| Limpeza do ambiente de smoke | OK — uvicorn parado; database `fluxium_k6_smoke` removido |

Observação de validação: durante o smoke foi identificada e documentada a
armadilha `K6_*` (seção 3.2) — parâmetros de carga movidos para
`FLUXIUM_K6_VUS`/`FLUXIUM_K6_DURATION`; script e README corrigidos e
revalidados.

## 8. Rastreabilidade

| Item | Onde |
|------|------|
| REQ-P1-009(a) — índices como pré-requisito | seção 2.1 (achado #5; scripts existentes + índice §1.16 do plano) |
| REQ-P1-009(b) — 3–5 cenários representativos | seção 3 (5 cenários; listagens, CRUD de oportunidade, overview — brief F-1) |
| REQ-P1-009(c) — execução sempre produtiva | seções 2.2, 5 (Q7; specification §9.6/§9.7) |
| REQ-P1-009(d) — relatório com ambiente/cenários/P95 | seção 5 (relatório pós-execução) |
| REQ-P1-009(e) — meta P95 ≤ 500 ms | seção 3.1 (thresholds no script) |
| REQ-P1-009(f) — resultados sem suavização | seção 6 |
| AC-P1-010 — plano + relatório; smoke local não substitui medição | este plano + `backend/load/k6/` + smoke seção 7 (Q7) |
| QO-002 — responsável/ambiente produtivo | bloqueia execução (seções 1, 2.2); plano elaborado sem bloqueio |

## 9. Histórico

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-22 | Criação do plano de medição (passo 10 da ordem de implementação, REQ-P1-009/AC-P1-010): pré-requisitos (índices — achado #5; ambiente produtivo — Q7; QO-002), 5 cenários k6, critério P95 ≤ 500 ms por cenário, política de comunicação sem suavização, dados residuais/limpeza; smoke local validado com k6 v0.54.0 (armadilha `K6_*` identificada e corrigida); execução bloqueada por QO-002 | sdd-implementation (agente) via sessão orquestradora |