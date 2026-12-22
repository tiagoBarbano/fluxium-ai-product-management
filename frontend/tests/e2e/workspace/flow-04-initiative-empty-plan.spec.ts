// SDD: E2E fluxo 4 (implementation-plan.md §12.3) — Criar Initiative com Business Plan vazio.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 4: cria Initiative com Business Plan vazio", async ({ page }) => {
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
    opportunities: [
      {
        id: "opp-1",
        product_id: "prd-1",
        title: "Reduzir churn no onboarding",
        description: "Clientes desistem antes do primeiro valor.",
        objective_ids: [],
        status: "NEW",
        workspace_id: "ws-fluxium",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        version: 1,
      },
    ],
  });

  await page.goto("/workspace/initiatives");
  await page.getByLabel("Oportunidade selecionada").selectOption({ label: "Reduzir churn no onboarding" });
  await page.getByRole("button", { name: "Cadastrar iniciativa" }).click();

  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Título", { exact: true }).fill("Onboarding guiado em 3 passos");
  await dialog.getByLabel("Objetivo", { exact: true }).fill("Reduzir o tempo até o primeiro valor percebido.");
  await dialog.getByLabel("Escopo", { exact: true }).fill("Fluxo de onboarding web para admins.");
  await dialog.getByRole("button", { name: "Criar iniciativa" }).click();

  await expect(page.getByRole("status")).toContainText(
    "Iniciativa criada. A revisão de prontidão já pode ser executada.",
  );
  await expect.poll(() => api.state.initiatives.length).toBe(1);
  const initiative = api.state.initiatives[0] as Record<string, unknown>;
  expect(initiative).toMatchObject({
    title: "Onboarding guiado em 3 passos",
    status: "DRAFT",
    version: 1,
    opportunity_id: "opp-1",
    product_id: "prd-1",
  });

  // O Business Plan ainda não existe: o canvas trata o 404 como plano vazio.
  await page.goto(`/initiatives/${initiative.id as string}/canvas`);
  await expect(page.getByText("Versão: 0")).toBeVisible();
  await expect(page.getByLabel(/Justificativa/)).toHaveValue("");
  expect(api.state.businessPlans).toHaveLength(0);
  expect(
    api.calls("GET /api/v1/initiatives/").some((entry) => entry.endsWith("/business-plan")),
  ).toBe(true);
});