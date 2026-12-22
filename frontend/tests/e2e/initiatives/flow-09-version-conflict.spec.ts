// SDD: E2E fluxo 9 (implementation-plan.md §12.3) — Detectar conflito de versão.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 9: detecta conflito de versão ao transicionar status", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  const api = await installMockApi(page, {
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
        status: "PRIORITIZED",
        readiness_score: null,
        readiness_confidence: null,
        delivery_confidence: null,
        outcome_confidence: null,
        created_by: "tester",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        version: 3,
      },
    ],
  });

  await page.goto("/initiatives/ini-1");
  await expect(page.getByRole("heading", { name: "Onboarding guiado em 3 passos" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Avançar para CANCELLED" })).toBeVisible();

  // Simula edição concorrente: a iniciativa muda de versão após o carregamento da tela.
  (api.state.initiatives[0] as { version: number }).version = 4;

  await page.getByRole("button", { name: "Avançar para CANCELLED" }).click();
  await expect(page.locator(".error-box")).toContainText(
    "A transição foi recusada: a Readiness exige um score mínimo ou a iniciativa mudou de versão. Atualize e tente novamente.",
  );

  // Versionamento otimista: nenhum estado foi alterado pelo conflito.
  const initiative = api.state.initiatives[0] as Record<string, unknown>;
  expect(initiative.status).toBe("PRIORITIZED");
  expect(initiative.version).toBe(4);
});