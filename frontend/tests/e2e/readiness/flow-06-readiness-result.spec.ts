// SDD: E2E fluxo 6 (implementation-plan.md §12.3) — Executar Readiness e visualizar score/lacunas.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 6: executa Readiness e visualiza score, confiança e lacunas", async ({ page }) => {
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
        version: 3,
      },
    ],
    assessment: {
      score: 72,
      confidence: 0.64,
      missingInformation: ["Evidências de uso reais", "Impacto financeiro estimado"],
      openQuestions: ["Qual canal de aquisição será priorizado?"],
    },
  });

  await page.goto("/readiness/ini-1");
  await expect(page.getByRole("heading", { name: "Revisão de prontidão" })).toBeVisible();

  // Contexto opcional por dimensão + nota manual.
  await page.getByLabel(/Clareza do problema/).fill("Admins não concluem o primeiro projeto.");
  await page.locator("#manual-content").fill("Relatos de 3 clientes enterprise no último trimestre.");

  await page.getByRole("button", { name: /Executar revisão de prontidão/ }).click();
  await expect(page.getByText("PENDING")).toBeVisible();

  // Polling: job atinge SUCCEEDED e a aba Resultado é selecionada automaticamente.
  await expect(page.getByRole("tab", { name: /Resultado/ })).toHaveAttribute(
    "aria-selected",
    "true",
    { timeout: 15_000 },
  );
  // O painel de status fica na aba "Revisão": o job concluiu com SUCCEEDED.
  await page.getByRole("tab", { name: /Revisão/ }).click();
  await expect(page.getByText("SUCCEEDED", { exact: true })).toBeVisible();
  await expect(page.getByText("A avaliação está pronta para inspeção.")).toBeVisible();
  await page.getByRole("tab", { name: /Resultado/ }).click();

  // Score e confiança distintos (RN: confidence ≠ score).
  await expect(page.locator(".score-lockup strong").first()).toHaveText("72");
  await expect(page.locator(".confidence-value")).toContainText("64");

  // Lacunas e perguntas em aberto sinalizadas para decisão humana.
  await expect(page.getByRole("heading", { name: "Informações ausentes" })).toBeVisible();
  await expect(page.getByText("Evidências de uso reais")).toBeVisible();
  await expect(page.getByText("Impacto financeiro estimado")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Perguntas em aberto" })).toBeVisible();
  await expect(page.getByText("Qual canal de aquisição será priorizado?")).toBeVisible();

  // O job foi criado com idempotência e a assessment foi persistida no mock.
  expect(
    api.calls("POST /api/v1/initiatives/ini-1/readiness-assessment-jobs"),
  ).toHaveLength(1);
  expect(api.state.assessments).toHaveLength(1);
  expect(api.state.assessments[0]).toMatchObject({
    initiative_id: "ini-1",
    score: 72,
    confidence: 0.64,
  });
});