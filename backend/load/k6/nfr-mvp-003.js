// SDD: REQ-P1-009, AC-P1-010 (F6 — medição de NFR-MVP-003; plano §1.6)
//
// Cenários k6 de medição de latência (P95 ≤ 500 ms por cenário — NFR-MVP-003)
// sobre os 5 endpoints representativos definidos no plano §1.6:
//
//   1. products_list        — GET  /api/v1/products
//   2. product_initiatives  — GET  /api/v1/products/{product_id}/initiatives
//   3. opportunity_crud     — POST /api/v1/opportunities + PATCH /api/v1/opportunities/{id}
//   4. proposals_pending    — GET  /api/v1/proposals?status=PENDING
//   5. audit_events         — GET  /api/v1/audit-events
//
// EXECUÇÃO SEMPRE NO AMBIENTE PRODUTIVO (decisão do PO Q7; specification §9.6).
// A execução local é apenas smoke de validação do script e NÃO substitui a
// medição produtiva. Execução bloqueada por QO-002 (responsável a definir).
//
// Autenticação (plano §1.6): o setup cria/reutiliza um usuário dedicado de
// medição via POST /identity/users (mesmo endpoint da UI Admin — F1) com o
// papel CONTRIBUTOR (suficiente para leitura em todos os cenários e escrita no
// cenário de oportunidade) e obtém o token via POST /identity/users/token. As
// credenciais do ADMIN de bootstrap (seedado via runbook-bootstrap.md) vêm de
// variáveis de ambiente e são usadas SOMENTE no setup.
//
// Pré-requisitos (ver README.md e measurement-plan-nfr-mvp-003.md):
//   - índices de banco criados (create_feature_indexes.py + create_identity_indexes.py);
//   - workspace dedicado de medição (FLUXIUM_WORKSPACE_ID) — isola os dados
//     residuais criados pelos cenários (não há endpoint de exclusão de
//     oportunidade/produto; ver README.md, seção "Dados residuais").
//
// Variáveis de ambiente:
//   FLUXIUM_BASE_URL               raiz da API com prefixo (padrão: http://localhost:8000/api/v1)
//   FLUXIUM_TENANT_ID              tenant do piloto (padrão: tenant-1)
//   FLUXIUM_WORKSPACE_ID           workspace de medição (obrigatório)
//   FLUXIUM_ADMIN_USERNAME         username do ADMIN de bootstrap (setup)
//   FLUXIUM_ADMIN_PASSWORD         senha do ADMIN de bootstrap (setup; nunca em argv)
//   FLUXIUM_MEASUREMENT_USERNAME   username do usuário dedicado de medição (padrão: k6-measurement)
//   FLUXIUM_MEASUREMENT_PASSWORD   senha do usuário de medição (≥ 12 caracteres)
//   FLUXIUM_K6_VUS                 VUs por cenário (padrão: 10)
//   FLUXIUM_K6_DURATION            duração por cenário (padrão: 60s)
//
// ATENÇÃO: os parâmetros de carga usam o prefixo FLUXIUM_K6_* de propósito.
// Variáveis `K6_<opção>` (ex.: K6_VUS, K6_DURATION — via ambiente ou --env)
// são interpretadas pelo k6 como override das próprias options e, combinadas
// com options.scenarios, quebram a execução ("executor default: function
// 'default' not found in exports"). Não usar K6_* para parâmetros de carga.
//
// Exemplo (produção — valores definidos pelo responsável pela medição, QO-002):
//   FLUXIUM_BASE_URL=https://<api>/api/v1 FLUXIUM_TENANT_ID=<tenant> \
//   FLUXIUM_WORKSPACE_ID=<workspace> FLUXIUM_ADMIN_USERNAME=<admin> \
//   FLUXIUM_ADMIN_PASSWORD='<senha>' FLUXIUM_MEASUREMENT_USERNAME=k6-measurement \
//   FLUXIUM_MEASUREMENT_PASSWORD='<senha>' k6 run backend/load/k6/nfr-mvp-003.js
import http from 'k6/http';
import { check } from 'k6';

const BASE_URL = __ENV.FLUXIUM_BASE_URL || 'http://localhost:8000/api/v1';
const TENANT_ID = __ENV.FLUXIUM_TENANT_ID || 'tenant-1';
const WORKSPACE_ID = __ENV.FLUXIUM_WORKSPACE_ID || '';
const ADMIN_USERNAME = __ENV.FLUXIUM_ADMIN_USERNAME || '';
const ADMIN_PASSWORD = __ENV.FLUXIUM_ADMIN_PASSWORD || '';
const MEASUREMENT_USERNAME = __ENV.FLUXIUM_MEASUREMENT_USERNAME || 'k6-measurement';
const MEASUREMENT_PASSWORD = __ENV.FLUXIUM_MEASUREMENT_PASSWORD || '';
const VUS = Number(__ENV.FLUXIUM_K6_VUS || '10');
const DURATION = __ENV.FLUXIUM_K6_DURATION || '60s';

// Prefixo único dos recursos criados pelos cenários — rastreabilidade e
// orientação de limpeza (não há endpoint de exclusão; ver README.md).
const MEASUREMENT_PREFIX = 'k6-measurement-';

// SDD: REQ-P1-009(e) — meta P95 ≤ 500 ms por cenário (NFR-MVP-003).
// Thresholds por cenário: a saída do k6 reporta o P95 de cada um e o processo
// encerra com código != 0 quando a meta não é atingida (resultado desfavorável
// NÃO é suavizado — REQ-P1-009(f)).
const P95_MS = 500;

const JSON_HEADERS = { 'Content-Type': 'application/json' };

function login(username, password) {
  const response = http.post(
    `${BASE_URL}/identity/users/token`,
    JSON.stringify({ username, password, tenant_id: TENANT_ID, expires_in_seconds: 3600 }),
    { headers: JSON_HEADERS, tags: { op: 'login' } },
  );
  check(response, { 'login: 200': (r) => r.status === 200 });
  if (response.status !== 200) {
    throw new Error(
      `Falha no login de '${username}' (HTTP ${response.status}). ` +
        'Verifique credenciais, tenant e configuração do ambiente.',
    );
  }
  return response.json('access_token');
}

export function setup() {
  if (!WORKSPACE_ID) {
    throw new Error('FLUXIUM_WORKSPACE_ID é obrigatório (workspace dedicado de medição).');
  }
  if (!ADMIN_USERNAME || !ADMIN_PASSWORD) {
    throw new Error(
      'FLUXIUM_ADMIN_USERNAME e FLUXIUM_ADMIN_PASSWORD são obrigatórios (ADMIN de bootstrap com acesso ao workspace de medição).',
    );
  }
  if (!MEASUREMENT_PASSWORD || MEASUREMENT_PASSWORD.length < 12) {
    throw new Error('FLUXIUM_MEASUREMENT_PASSWORD é obrigatório (mínimo 12 caracteres).');
  }

  // 1) Token do ADMIN de bootstrap (somente setup — criação do usuário de medição).
  const adminToken = login(ADMIN_USERNAME, ADMIN_PASSWORD);

  // 2) Usuário dedicado de medição (POST /identity/users — mesmo endpoint da UI Admin/F1).
  //    409 (já existe) é tratado: cenários reexecutáveis sobre o mesmo usuário.
  const createUserResponse = http.post(
    `${BASE_URL}/identity/users`,
    JSON.stringify({
      username: MEASUREMENT_USERNAME,
      password: MEASUREMENT_PASSWORD,
      roles: ['CONTRIBUTOR'],
      workspace_ids: [WORKSPACE_ID],
    }),
    {
      headers: { ...JSON_HEADERS, Authorization: `Bearer ${adminToken}` },
      tags: { op: 'create_measurement_user' },
    },
  );
  check(createUserResponse, {
    'create measurement user: 201 ou 409 (reuso)': (r) => r.status === 201 || r.status === 409,
  });
  if (createUserResponse.status !== 201 && createUserResponse.status !== 409) {
    throw new Error(
      `Falha ao criar o usuário de medição '${MEASUREMENT_USERNAME}' (HTTP ${createUserResponse.status}: ${createUserResponse.body}). ` +
        'O ADMIN de bootstrap precisa ter acesso ao workspace de medição.',
    );
  }

  // 3) Token do usuário dedicado de medição (usado por todos os cenários).
  const measurementToken = login(MEASUREMENT_USERNAME, MEASUREMENT_PASSWORD);

  // 4) Produto de medição para os cenários 2 e 3 (POST /products).
  const productResponse = http.post(
    `${BASE_URL}/products`,
    JSON.stringify({
      workspace_id: WORKSPACE_ID,
      name: `${MEASUREMENT_PREFIX}product-${Date.now()}`,
      description: 'Produto criado pelo cenário de medição NFR-MVP-003 (k6).',
      created_by: `user:${createUserResponse.status === 201 ? createUserResponse.json('id') : MEASUREMENT_USERNAME}`,
    }),
    {
      headers: { ...JSON_HEADERS, Authorization: `Bearer ${measurementToken}` },
      tags: { op: 'create_measurement_product' },
    },
  );
  check(productResponse, { 'create measurement product: 201': (r) => r.status === 201 });
  if (productResponse.status !== 201) {
    throw new Error(`Falha ao criar o produto de medição (HTTP ${productResponse.status}: ${productResponse.body}).`);
  }
  const productId = productResponse.json('id');
  console.log(`[setup] produto de medição criado: id=${productId}`);

  return { measurementToken, productId };
}

function authedGet(url, data, op) {
  return http.get(url, {
    headers: { Authorization: `Bearer ${data.measurementToken}` },
    tags: { op },
  });
}

// Cenário 1 — listagem de produtos (GET /products?workspace_id=...).
export function productsList(data) {
  const response = authedGet(`${BASE_URL}/products?workspace_id=${WORKSPACE_ID}`, data, 'products_list');
  check(response, { 'products list: 200': (r) => r.status === 200 });
}

// Cenário 2 — leitura do overview de iniciativas (GET /products/{id}/initiatives).
export function productInitiatives(data) {
  const response = authedGet(
    `${BASE_URL}/products/${data.productId}/initiatives`,
    data,
    'product_initiatives',
  );
  check(response, { 'product initiatives: 200': (r) => r.status === 200 });
}

// Cenário 3 — CRUD de oportunidade: POST + PATCH da oportunidade criada.
// O PATCH usa apenas título (sem mudança de estado — evita transições da
// máquina de estados RN-P1-001/RN-005) e expected_version=1 (versão inicial).
export function opportunityCrud(data) {
  const title = `${MEASUREMENT_PREFIX}op-${__VU}-${__ITER}-${Date.now()}`;
  const createResponse = http.post(
    `${BASE_URL}/opportunities`,
    JSON.stringify({
      product_id: data.productId,
      title,
      description: 'Oportunidade criada pelo cenário de medição NFR-MVP-003 (k6).',
      objective_ids: [],
    }),
    {
      headers: { ...JSON_HEADERS, Authorization: `Bearer ${data.measurementToken}` },
      tags: { op: 'opportunity_create' },
    },
  );
  check(createResponse, { 'opportunity create: 201': (r) => r.status === 201 });
  if (createResponse.status !== 201) {
    return;
  }
  const opportunityId = createResponse.json('id');
  const updateResponse = http.patch(
    `${BASE_URL}/opportunities/${opportunityId}`,
    JSON.stringify({ title: `${title}-updated`, expected_version: 1 }),
    {
      headers: { ...JSON_HEADERS, Authorization: `Bearer ${data.measurementToken}` },
      tags: { op: 'opportunity_update' },
    },
  );
  check(updateResponse, { 'opportunity update: 200': (r) => r.status === 200 });
}

// Cenário 4 — listagem de propostas pendentes (GET /proposals?status=PENDING).
export function proposalsPending(data) {
  const response = authedGet(`${BASE_URL}/proposals?status=PENDING`, data, 'proposals_pending');
  check(response, { 'proposals pending: 200': (r) => r.status === 200 });
}

// Cenário 5 — trilha de auditoria (GET /audit-events?workspace_id=...).
export function auditEvents(data) {
  const response = authedGet(`${BASE_URL}/audit-events?workspace_id=${WORKSPACE_ID}&limit=20`, data, 'audit_events');
  check(response, { 'audit events: 200': (r) => r.status === 200 });
}

export function teardown(data) {
  // Não há endpoint de exclusão para produto/oportunidade/usuário de medição:
  // os dados residuais permanecem no workspace de medição (ver README.md,
  // "Dados residuais" — limpeza é decisão operacional registrada no plano).
  console.log(
    '[teardown] dados residuais de medição permanecem no workspace ' +
      `"${WORKSPACE_ID}": produto ${data.productId}, oportunidades com prefixo "${MEASUREMENT_PREFIX}", ` +
      `usuário "${MEASUREMENT_USERNAME}". Limpeza conforme measurement-plan-nfr-mvp-003.md.`,
  );
}

export const options = {
  scenarios: {
    products_list: {
      executor: 'constant-vus',
      vus: VUS,
      duration: DURATION,
      exec: 'productsList',
    },
    product_initiatives: {
      executor: 'constant-vus',
      vus: VUS,
      duration: DURATION,
      exec: 'productInitiatives',
    },
    opportunity_crud: {
      executor: 'constant-vus',
      vus: VUS,
      duration: DURATION,
      exec: 'opportunityCrud',
    },
    proposals_pending: {
      executor: 'constant-vus',
      vus: VUS,
      duration: DURATION,
      exec: 'proposalsPending',
    },
    audit_events: {
      executor: 'constant-vus',
      vus: VUS,
      duration: DURATION,
      exec: 'auditEvents',
    },
  },
  thresholds: {
    // SDD: REQ-P1-009(e), AC-P1-010 — P95 ≤ 500 ms por cenário (NFR-MVP-003).
    'http_req_duration{scenario:products_list}': [`p(95)<${P95_MS}`],
    'http_req_duration{scenario:product_initiatives}': [`p(95)<${P95_MS}`],
    'http_req_duration{scenario:opportunity_crud}': [`p(95)<${P95_MS}`],
    'http_req_duration{scenario:proposals_pending}': [`p(95)<${P95_MS}`],
    'http_req_duration{scenario:audit_events}': [`p(95)<${P95_MS}`],
    http_req_failed: ['rate<0.01'],
  },
};