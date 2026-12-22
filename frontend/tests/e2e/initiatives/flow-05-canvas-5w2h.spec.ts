// SDD: E2E fluxo 5 (implementation-plan.md §12.3) — Preencher parcialmente 5W2H e salvar.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 5: preenche parcialmente 5W2H e salva o Business Plan", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  const api = await installMockApi(page, {
    initiatives: [
      {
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
        status: "DRAFT",
        readiness_score: null,
        readiness_confidence: null,
        delivery_confidence: null,
        outcome_confidence: null,
        created_by: "tester",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        version: 1,
      },
    ],
  });

  await page.goto("/initiatives/ini-1/canvas");
  await expect(page.getByText("Versão: 0")).toBeVisible();

  // Caso negativo (§12.4): justificativa apenas com espaços não satisfaz o requisito.
  await page.getByLabel(/Justificativa/).fill("   ");
  await page.getByRole("button", { name: "Criar plano" }).click();
  await expect(page.locator(".error-box")).toContainText(
    "Informe a justificativa para salvar o plano.",
  );

  // Preenchimento parcial: justificativa + O quê + Por quê + uma métrica.
  await page.getByLabel(/Justificativa/).fill("Reduzir o tempo até o primeiro valor percebido.");
  await page.getByRole("button", { name: "Exibir 5W2H" }).click();
  await page.getByLabel("O quê", { exact: true }).fill("Wizard de onboarding em 3 passos.");
  await page.getByLabel("Por quê", { exact: true }).fill("70% dos admins abandonam antes do primeiro projeto.");
  await page.getByRole("button", { name: "Adicionar item" }).first().click();
  await page.getByLabel("Métrica", { exact: true }).fill("Tempo médio até o primeiro projeto");

  await page.getByRole("button", { name: "Criar plano" }).click();
  await expect(page.getByRole("status")).toContainText("Business Plan salvo.");
  await expect(page.locator(".error-box")).toHaveCount(0);
  await expect(page.getByText("Versão: 1")).toBeVisible();

  await expect.poll(() => api.state.businessPlans.length).toBe(1);
  const plan = api.state.businessPlans[0] as Record<string, unknown>;
  expect(plan).toMatchObject({
    initiative_id: "ini-1",
    rationale: "Reduzir o tempo até o primeiro valor percebido.",
    what: "Wizard de onboarding em 3 passos.",
    why: "70% dos admins abandonam antes do primeiro projeto.",
    version: 1,
  });
  // Preenchimento parcial: os demais campos 5W2H permanecem vazios.
  expect(plan.where).toBeNull();
  expect(plan.when).toBeNull();
  expect(plan.who).toBeNull();
  expect(plan.how).toBeNull();
  expect(plan.how_much).toBeNull();
  expect(plan.metrics).toEqual(["Tempo médio até o primeiro projeto"]);
});