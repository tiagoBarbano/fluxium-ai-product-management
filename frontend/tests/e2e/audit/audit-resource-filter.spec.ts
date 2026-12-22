// SDD: REQ-P1-011, AC-P1-012 — filtro `proposal` na tela de auditoria
// (implementation-plan.md §1.8: sem setup de teste de componente no projeto,
// cobertura via E2E Playwright com mock de API, padrão frontend/tests/e2e/).
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

function auditEvent(overrides: Record<string, unknown>) {
  return {
    event_id: "evt-1",
    tenant_id: "tenant-fluxium",
    workspace_id: "ws-fluxium",
    actor: "tester",
    action: "proposal.approved",
    resource: "proposal",
    resource_id: "prp-1",
    before_version: 3,
    after_version: 4,
    assessment: null,
    provider: null,
    model: null,
    prompt: null,
    correlation_id: null,
    trace_id: null,
    metadata: {},
    created_at: "2026-12-22T12:00:00Z",
    ...overrides,
  };
}

test("filtro de recursos da auditoria inclui proposal e exibe apenas eventos de propostas", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  const api = await installMockApi(page, {
    auditEvents: [
      auditEvent({ event_id: "evt-1", action: "proposal.approved", resource: "proposal", resource_id: "prp-1" }),
      auditEvent({ event_id: "evt-2", action: "proposal.rejected", resource: "proposal", resource_id: "prp-2" }),
      auditEvent({ event_id: "evt-3", action: "initiative.created", resource: "initiative", resource_id: "ini-1" }),
      auditEvent({ event_id: "evt-4", action: "readiness.assessed", resource: "readiness_assessment", resource_id: "asm-1" }),
    ],
  });

  await page.goto("/audit");

  // Carregamento inicial: todos os recursos visíveis.
  await expect(page.getByText("proposal.approved")).toBeVisible();
  await expect(page.getByText("initiative.created")).toBeVisible();

  // O select de recursos oferece a opção `proposal` (REQ-P1-011).
  const resourceFilter = page.getByLabel("Recurso");
  await expect(resourceFilter).toBeVisible();
  await expect(resourceFilter.getByRole("option", { name: "Proposta" })).toBeAttached();

  // Filtragem envia resource=proposal ao backend (AC-P1-012).
  await resourceFilter.selectOption("proposal");
  await expect
    .poll(() => api.urls.some((url) => url.startsWith("GET /api/v1/audit-events") && url.includes("resource=proposal")))
    .toBe(true);

  // Eventos de aprovação/rejeição de propostas exibidos; demais recursos filtrados.
  await expect(page.getByText("proposal.approved")).toBeVisible();
  await expect(page.getByText("proposal.rejected")).toBeVisible();
  await expect(page.getByText("initiative.created")).toHaveCount(0);
  await expect(page.getByText("readiness.assessed")).toHaveCount(0);
});