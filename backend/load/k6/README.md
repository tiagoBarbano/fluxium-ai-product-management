# Medição de carga — NFR-MVP-003 (F6)

> **SDD:** REQ-P1-009, AC-P1-010 (feature `pilar-1-fechar-piloto`)
> **Plano de medição:** `docs/domains/product-management/pilar-1-fechar-piloto/measurement-plan-nfr-mvp-003.md`
> **Run SDD:** `docs/plan/sdd-runs/pilar-1-fechar-piloto.json` (este documento não registra gate nem altera o run)

Cenários [k6](https://k6.io) para a medição da latência **P95 ≤ 500 ms em
operações sem IA** (NFR-MVP-003), sobre os 5 endpoints representativos
definidos no plano de implementação §1.6.

## ⚠️ Regras de execução (obrigatórias)

1. **Sempre no ambiente produtivo** (decisão do PO **Q7**; specification
   §9.6). Medição em Docker local/ambiente de desenvolvimento **não é aceita
   como evidência** para a validação de NFR-MVP-003 — uso local é apenas
   *smoke* de validação do script (seção "Smoke local").
2. **Execução bloqueada por QO-002** (responsável pela medição e definição do
   ambiente produtivo a definir pelo Product Owner). Este repositório entrega
   o plano + scripts; a execução produtiva só ocorre após QO-002.
3. **Resultados desfavoráveis à meta são comunicados ao PO sem suavização**
   (REQ-P1-009(f)), podendo indicar "NFR não atingível no ambiente atual" em
   vez de nova feature. O k6 encerra com código de saída ≠ 0 quando algum
   threshold P95 falha — isso é o resultado, não um defeito do script.

## Pré-requisitos

1. **Índices de banco criados** (pré-requisito, achado #5 da revisão
   independente `mvp`) — antes da medição:

   ```bash
   # a partir do diretório backend/
   PYTHONPATH=. uv run python scripts/create_feature_indexes.py
   PYTHONPATH=. uv run python scripts/create_identity_indexes.py
   ```

2. **Workspace dedicado de medição** no ambiente produtivo
   (`FLUXIUM_WORKSPACE_ID`) — isola os dados criados pelos cenários dos dados
   do piloto (seção "Dados residuais").
3. **ADMIN de bootstrap** com acesso ao workspace de medição (seedado conforme
   `runbook-bootstrap.md` do piloto). As credenciais são usadas **somente no
   setup** do script para criar/reutilizar o usuário de medição.
4. **k6** instalado no host de execução (o repositório não versiona o
   binário). Versão usada na validação do script: k6 v0.54.0.
5. QO-002 respondido (responsável + ambiente produtivo definidos).

## Autenticação (plano §1.6)

O script usa um **usuário dedicado de medição** (`k6-measurement`, papel
`CONTRIBUTOR` — suficiente para leitura em todos os cenários e escrita no
cenário de oportunidade), criado via `POST /api/v1/identity/users` (mesmo
endpoint da UI Admin — F1) e autenticado via `POST
/api/v1/identity/users/token`. As credenciais do ADMIN de bootstrap e do
usuário de medição são fornecidas **exclusivamente por variáveis de
ambiente** (nunca por argumento de linha de comando nem hardcoded no script).
O setup é reexecutável: usuário já existente (409) é reaproveitado.

## Como executar

```bash
# a partir da raiz do repositório (k6 precisa estar no PATH)
FLUXIUM_BASE_URL='https://<api-producao>/api/v1' \
FLUXIUM_TENANT_ID='<tenant-do-piloto>' \
FLUXIUM_WORKSPACE_ID='<workspace-de-medicao>' \
FLUXIUM_ADMIN_USERNAME='<admin-bootstrap>' \
FLUXIUM_ADMIN_PASSWORD='<senha-do-admin>' \
FLUXIUM_MEASUREMENT_USERNAME='k6-measurement' \
FLUXIUM_MEASUREMENT_PASSWORD='<senha-do-usuario-de-medicao>' \
FLUXIUM_K6_VUS=10 FLUXIUM_K6_DURATION=60s \
k6 run backend/load/k6/nfr-mvp-003.js
```

Parâmetros de carga (ajustáveis pelo responsável pela medição — QO-002):

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `FLUXIUM_K6_VUS` | `10` | VUs **por cenário** (5 cenários → `5 × FLUXIUM_K6_VUS` VUs totais concurrentes) |
| `FLUXIUM_K6_DURATION` | `60s` | duração de cada cenário (todos iniciam juntos em `startTime=0s`) |

> **Armadilha conhecida (k6 v0.54.0):** variáveis `K6_<opção>` — ex.:
> `K6_VUS`, `K6_DURATION`, via ambiente do shell **ou** `--env` — são
> interpretadas pelo k6 como *override* das próprias `options` e, combinadas
> com `options.scenarios`, quebram a execução com
> `executor default: function 'default' not found in exports`. Por isso os
> parâmetros de carga deste script usam o prefixo `FLUXIUM_K6_*` (lido pelo
> script via `__ENV`), e **não** se deve passar `K6_*` ao k6.

## Cenários e critério

| # | Cenário (`options.scenarios`) | Endpoint(s) | Critério |
|---|-------------------------------|-------------|----------|
| 1 | `products_list` | `GET /api/v1/products?workspace_id=...` | P95 ≤ 500 ms |
| 2 | `product_initiatives` | `GET /api/v1/products/{product_id}/initiatives` | P95 ≤ 500 ms |
| 3 | `opportunity_crud` | `POST /api/v1/opportunities` + `PATCH /api/v1/opportunities/{id}` | P95 ≤ 500 ms (POST+PATCH no mesmo cenário) |
| 4 | `proposals_pending` | `GET /api/v1/proposals?status=PENDING` | P95 ≤ 500 ms |
| 5 | `audit_events` | `GET /api/v1/audit-events?workspace_id=...&limit=20` | P95 ≤ 500 ms |

O P95 de cada cenário aparece na seção `http_req_duration{scenario:<nome>}`
da saída do k6 e também em `checks` (taxa de respostas 2xx esperadas). O
threshold global `http_req_failed: rate<0.01` captura falhas de requisição.

**Interpretação do exit code:** `0` = todos os thresholds atingidos;
`99` = ao menos um threshold P95 falhou (meta não atingida — comunicar sem
suavização); `2` = erro de execução/setup (ex.: credenciais inválidas,
workspace não configurado).

## Dados residuais (importante)

Não há endpoint de exclusão para produto, oportunidade ou usuário de medição
no MVP. A execução cria, no workspace de medição:

- 1 produto por execução (`k6-measurement-product-<timestamp>`);
- oportunidades criadas pelo cenário 3 (título com prefixo
  `k6-measurement-op-<vu>-<iter>-<timestamp>`) — uma por iteração do cenário;
- o usuário `k6-measurement` (reaproveitado entre execuções).

Por isso o workspace de medição **deve ser dedicado** (não misturar com dados
do piloto). A limpeza dos dados residuais (ex.: intervenção no banco por
operador) é decisão operacional registrada no plano de medição; os identificadores
são impressos pelo script (`[setup]`/`[teardown]`) para rastreabilidade.

## Smoke local (validação do script — NÃO é evidência de NFR-MVP-003)

```bash
# 1. database dedicado de smoke (ex.: fluxium_k6_smoke no Mongo local rs0)
# 2. índices:
cd backend
FLUXIUM_MONGO_DATABASE=fluxium_k6_smoke PYTHONPATH=. uv run python scripts/create_feature_indexes.py
FLUXIUM_MONGO_DATABASE=fluxium_k6_smoke PYTHONPATH=. uv run python scripts/create_identity_indexes.py
# 3. ADMIN de bootstrap (runbook-bootstrap.md):
FLUXIUM_MONGO_DATABASE=fluxium_k6_smoke FLUXIUM_SEED_ADMIN_PASSWORD='<senha>' \
  PYTHONPATH=. uv run python scripts/seed_first_admin.py \
  --username admin.k6.smoke --workspace-id ws-k6-smoke --tenant-id tenant-k6-smoke
# 4. backend apontando para o database de smoke (porta 8002, segredo JWT de teste):
FLUXIUM_MONGO_DATABASE=fluxium_k6_smoke FLUXIUM_IDENTITY_JWT_SECRET='<segredo-de-teste>' \
  PYTHONPATH=. uv run python -m uvicorn app.main:app --port 8002 &
# 5. execução smoke (carga baixa):
FLUXIUM_BASE_URL='http://localhost:8002/api/v1' FLUXIUM_TENANT_ID='tenant-k6-smoke' \
FLUXIUM_WORKSPACE_ID='ws-k6-smoke' FLUXIUM_ADMIN_USERNAME='admin.k6.smoke' \
FLUXIUM_ADMIN_PASSWORD='<senha>' FLUXIUM_MEASUREMENT_USERNAME='k6-measurement' \
FLUXIUM_MEASUREMENT_PASSWORD='<senha-de-medicao>' FLUXIUM_K6_VUS=2 FLUXIUM_K6_DURATION=10s \
k6 run nfr-mvp-003.js
# 6. limpeza: parar o uvicorn e remover o database fluxium_k6_smoke
```

O smoke verifica apenas que o script **executa** (setup cria usuário/produto,
5 cenários executam, thresholds avaliados). Os números de latência do smoke
**não** validam a NFR-MVP-003 (decisão Q7 — medição sempre produtiva).