// SDD: E2E fluxo 7 (implementation-plan.md §12.3) — Aplicar proposta como PRODUCT_MANAGER.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 7: cria e aplica proposta de atualização como PRODUCT_MANAGER", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  const api = await installMockApi(page, {
    jobPollsToFinish: 1,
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

  // RN-001: a saída da IA vira proposta; nada é aplicado sem decisão humana.
  await page.getByRole("button", { name: "Criar proposta de atualização" }).click();
  await expect(page.getByText("Aguardando aprovação")).toBeVisible();
  await expect(page.getByText("PENDING")).toBeVisible();
  await expect.poll(() => api.state.proposals.length).toBe(1);
  expect(api.state.proposals[0]).toMatchObject({
    initiative_id: "ini-1",
    status: "PENDING",
    expected_initiative_version: 3,
  });
  expect(api.state.proposals[0]).toMatchObject({
    changes: { readiness_score: 0.72, readiness_confidence: 0.64 },
  });

  // Decisão humana: aprovar e aplicar.
  await page.getByRole("button", { name: "Aprovar e aplicar" }).click();
  await expect(page.getByText("A proposta desta avaliação já foi decidida.")).toBeVisible();
  await expect
    .poll(() => (api.state.proposals[0] as { status: string }).status)
    .toBe("APPROVED");
  expect((api.state.proposals[0] as { decided_by: string | null }).decided_by).toBe("tester");

  // A aplicação incrementa a versão e publica score/confiança na Initiative.
  const initiative = api.state.initiatives[0] as Record<string, unknown>;
  expect(initiative).toMatchObject({
    readiness_score: 0.72,
    readiness_confidence: 0.64,
    version: 4,
  });
});