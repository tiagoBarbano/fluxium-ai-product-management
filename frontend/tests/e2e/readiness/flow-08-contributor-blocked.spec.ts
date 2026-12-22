// SDD: E2E fluxo 8 (implementation-plan.md §12.3) — Bloquear aplicação de proposta como CONTRIBUTOR.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 8: bloqueia aplicação de proposta como CONTRIBUTOR (RN-001)", async ({ page }) => {
  seedSession(page, { roles: ["CONTRIBUTOR"] });
  const api = await installMockApi(page, {
    jobPollsToFinish: 1,
    apiRoles: ["CONTRIBUTOR"],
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
        version: 3,
      },
    ],
    assessment: { score: 72, confidence: 0.64 },
  });

  await page.goto("/readiness/ini-1");
  await page.getByRole("button", { name: /Executar revisão de prontidão/ }).click();
  await expect(page.getByRole("tab", { name: /Resultado/ })).toHaveAttribute(
    "aria-selected",
    "true",
    { timeout: 15_000 },
  );

  // CONTRIBUTOR possui papel de escrita: pode criar a proposta.
  await page.getByRole("button", { name: "Criar proposta de atualização" }).click();
  await expect.poll(() => api.state.proposals.length).toBe(1);

  // Mas não pode decidir: o backend (mock) responde 403 e nada é aplicado.
  await page.getByRole("button", { name: "Aprovar e aplicar" }).click();
  await expect(page.locator(".error-box")).toContainText(
    "A aprovação exige o papel ADMIN ou PRODUCT_MANAGER.",
  );
  expect((api.state.proposals[0] as { status: string }).status).toBe("PENDING");
  expect((api.state.initiatives[0] as Record<string, unknown>).readiness_score).toBeNull();
  expect((api.state.initiatives[0] as Record<string, unknown>).version).toBe(3);
});