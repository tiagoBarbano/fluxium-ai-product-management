// SDD: E2E fluxo 2 (implementation-plan.md §12.3) — Criar Opportunity e iniciar Discovery.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 2: cria Opportunity e inicia Discovery", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  const api = await installMockApi(page, {
    products: [
      {
        id: "prd-1",
        workspace_id: "ws-fluxium",
        name: "Platform Core",
        description: "Plataforma central.",
        vision: null,
        status: "ACTIVE",
        created_by: "tester",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        version: 1,
      },
    ],
    objectives: [
      {
        id: "obj-1",
        workspace_id: "ws-fluxium",
        title: "Aumentar ativação",
        description: "Primeiro valor percebido.",
        key_results: [],
        product_id: "prd-1",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ],
  });

  await page.goto("/workspace/opportunities");
  await page.getByRole("button", { name: "Cadastrar oportunidade" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel(/Título/).fill("Onboarding confuso para admins");
  await dialog.getByLabel(/Descrição/).fill("Admins relatam dificuldade para concluir o primeiro projeto.");
  await dialog.getByRole("checkbox", { name: "Aumentar ativação" }).check();
  await dialog.getByRole("button", { name: "Salvar e iniciar Discovery" }).click();

  await expect(page.getByRole("status")).toContainText(
    "Oportunidade salva e Discovery iniciado.",
  );

  await expect.poll(() => api.state.opportunities.length).toBe(1);
  expect(api.state.opportunities[0]).toMatchObject({
    title: "Onboarding confuso para admins",
    product_id: "prd-1",
    objective_ids: ["obj-1"],
    status: "NEW",
  });

  // A sessão de Discovery foi iniciada automaticamente (UX-03).
  await expect.poll(() => api.state.discoverySessions.length).toBe(1);
  expect(api.state.discoverySessions[0]).toMatchObject({
    opportunity_id: (api.state.opportunities[0] as { id: string }).id,
    status: "ACTIVE",
    mode: "MANUAL",
  });
  expect(
    api.requests.some((entry) => entry === "POST /api/v1/opportunities"),
  ).toBe(true);
  expect(
    api.requests.some(
      (entry) => entry.startsWith("POST /api/v1/opportunities/") && entry.endsWith("/discovery-sessions"),
    ),
  ).toBe(true);
});