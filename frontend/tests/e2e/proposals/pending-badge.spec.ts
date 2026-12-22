// SDD: E2E F3 (REQ-P1-007 / AC-P1-008; implementation-plan.md §1.4/§6) —
// Badge de propostas pendentes no shell (item de nav "05") e contagem no
// cabeçalho da tela de propostas, com gating por papel (RN-001),
// revalidação pós-decisão e isolamento por workspace (NFR-MVP-001).
import { expect, test, type Page } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

const INITIATIVE: Record<string, unknown> = {
  id: "ini-1",
  workspace_id: "ws-fluxium",
  product_id: "prd-1",
  opportunity_id: "opp-1",
  problem_id: null,
  title: "Onboarding guiado em 3 passos",
  objective: "Reduzir o tempo até o primeiro valor percebido.",
  hypothesis_ids: [],
  objective_ids: [],
  evidence_ids: [],
  scope: "Fluxo de onboarding web.",
  out_of_scope: null,
  status: "READY_FOR_PRIORITIZATION",
  readiness_score: 0.72,
  readiness_confidence: 0.64,
  delivery_confidence: null,
  outcome_confidence: null,
  created_by: "tester",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  version: 4,
};

function pendingProposal(id: string, workspaceId = "ws-fluxium") {
  return {
    id,
    // Marcador de workspace usado apenas pelo teste de isolamento: o backend
    // entrega somente propostas de workspaces do principal (`list_filtered`
    // por principal.workspace_ids, NFR-MVP-001 — plano §1.4 "Gating").
    workspace_id: workspaceId,
    initiative_id: "ini-1",
    assessment_id: `asm-${id}`,
    changes: { readiness_score: 0.75, readiness_confidence: 0.6 },
    status: "PENDING",
    created_by: "tester",
    decided_by: null,
    decision_reason: null,
    created_at: "2026-12-20T10:00:00Z",
    decided_at: null,
    expected_initiative_version: 4,
    business_document: {
      title: "Proposta de atualização de prontidão",
      questions: [],
      manual_content: "",
    },
  };
}

const shellBadge = (page: Page) =>
  page.locator('nav a[href="/proposals"] .nav-badge');
const headerCount = (page: Page) =>
  page.locator(".dashboard-intro .pill.pending");

test("F3: badge no shell e contagem na tela de propostas atualizam após aprovar/rejeitar (ADMIN)", async ({ page }) => {
  seedSession(page, { roles: ["ADMIN"] });
  const api = await installMockApi(page, {
    initiatives: [INITIATIVE],
    proposals: [pendingProposal("prp-1"), pendingProposal("prp-2")],
  });

  await page.goto("/proposals");

  // Badge no item "05" do shell E contagem no cabeçalho da tela (AC-P1-008).
  await expect(shellBadge(page)).toHaveText("2");
  await expect(headerCount(page)).toHaveText("2 pendentes");

  // O store consome o endpoint existente com status=PENDING e limit=100
  // (plano §1.4; contagem satura em 100 — R-13, sem endpoint dedicado).
  expect(
    api.urls.some((url) => url.includes("status=PENDING") && url.includes("limit=100")),
  ).toBe(true);

  // Aprovar a primeira proposta → store revalida (refreshPendingCount) → 1.
  await page.getByRole("button", { name: "Aprovar e aplicar" }).first().click();
  await expect(shellBadge(page)).toHaveText("1");
  await expect(headerCount(page)).toHaveText("1 pendentes");

  // Recusar a restante proposta → contagem 0: badge desaparece do shell.
  await page.getByRole("button", { name: "Recusar" }).click();
  await page.locator("#rejection-prp-2").fill("Escopo redundante com a iniciativa pai.");
  await page.getByRole("button", { name: "Confirmar recusa" }).click();
  await expect(shellBadge(page)).toHaveCount(0);
  await expect(headerCount(page)).toHaveText("0 pendentes");
});

test("F3: badge visível para PRODUCT_MANAGER no shell e na tela de propostas", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  await installMockApi(page, {
    initiatives: [INITIATIVE],
    proposals: [pendingProposal("prp-1"), pendingProposal("prp-2")],
  });

  await page.goto("/proposals");
  await expect(shellBadge(page)).toHaveText("2");
  await expect(headerCount(page)).toHaveText("2 pendentes");
});

test("F3: badge ausente para CONTRIBUTOR (papel não decisor — RN-001)", async ({ page }) => {
  seedSession(page, { roles: ["CONTRIBUTOR"] });
  const api = await installMockApi(page, {
    apiRoles: ["CONTRIBUTOR"],
    initiatives: [INITIATIVE],
    proposals: [pendingProposal("prp-1"), pendingProposal("prp-2")],
  });

  await page.goto("/proposals");
  // A tela continua listando propostas (leitura aberta a todos os papéis
  // autenticados), mas sem badge no shell nem contagem no cabeçalho.
  await expect(shellBadge(page)).toHaveCount(0);
  await expect(headerCount(page)).toHaveCount(0);
  // Sem subscritor, o store não faz consulta de pendências (nenhum fetch ocioso).
  expect(api.urls.some((url) => url.includes("status=PENDING"))).toBe(false);
});

test("F3: contagem isolada por workspace — sem vazamento entre workspaces (NFR-MVP-001)", async ({ page }) => {
  seedSession(page, { roles: ["ADMIN"], workspaceIds: ["ws-fluxium"] });
  const api = await installMockApi(page, {
    workspaceId: "ws-fluxium",
    initiatives: [INITIATIVE],
    proposals: [
      pendingProposal("prp-1", "ws-fluxium"),
      pendingProposal("prp-2", "ws-legacy"),
    ],
  });
  // Simula o isolamento do backend (mock com dois workspaces, plano §6
  // AC-P1-008): `GET /proposals` só entrega propostas do workspace do
  // principal; propostas de ws-legacy jamais chegam ao cliente.
  api.route(/^\/api\/v1\/proposals$/, ({ method }) =>
    method === "GET"
      ? {
          body: api.state.proposals.filter(
            (item) => item.status === "PENDING" && item.workspace_id === "ws-fluxium",
          ),
        }
      : { status: 405, body: { detail: "Override do teste: apenas GET suportado." } },
  );

  await page.goto("/proposals");
  // Apenas a proposta do workspace atual é contabilizada (badge "1", não "2").
  await expect(shellBadge(page)).toHaveText("1");
  await expect(headerCount(page)).toHaveText("1 pendentes");
});