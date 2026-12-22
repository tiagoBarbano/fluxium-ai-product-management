// SDD: E2E F5 (REQ-P1-008 / AC-P1-009; implementation-plan.md §1.5/§6) —
// Visão expandida do Business Plan na Initiative Detail: rationale integral +
// todos os campos 5W2H (incluindo recursos e valores do how_much), versão e
// link; o fluxo de edição no Canvas permanece inalterado e o conteúdo da
// Detail é consistente com `GET /business-plan` (mock).
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

const RATIONALE =
  "Reduzir o churn do onboarding encurtando o caminho até o primeiro valor: clientes que concluem o wizard em 3 passos ativam 2x mais recursos no primeiro mês.";
const WHAT = "Wizard de onboarding guiado em 3 passos com templates prontos.";
const WHY = "70% dos novos admins abandonam antes de criar o primeiro projeto.";
const WHERE = "Fluxo de onboarding web (portal Fluxium), desktop e tablet.";
const WHEN = "Iteração 1 do piloto: 4 semanas a partir de janeiro de 2027.";
const WHO = "Squad de produto (2 devs, 1 designer) com apoio do Product Manager.";
const HOW = "Reutilizar o design system existente e instrumentar funil de ativação.";
const HOW_MUCH = "R$ 50.000 e duas semanas de dedicação da equipe de design.";

const OPPORTUNITY: Record<string, unknown> = {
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
};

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

const BUSINESS_PLAN: Record<string, unknown> = {
  id: "bp-1",
  initiative_id: "ini-1",
  workspace_id: "ws-fluxium",
  rationale: RATIONALE,
  what: WHAT,
  why: WHY,
  where: WHERE,
  when: WHEN,
  who: WHO,
  how: HOW,
  how_much: HOW_MUCH,
  metrics: ["Tempo médio até o primeiro projeto criado"],
  risks: ["Adoção baixa se o wizard não for opcional"],
  created_at: "2026-01-05T00:00:00Z",
  updated_at: "2026-01-10T00:00:00Z",
  version: 3,
};

test("F5: Detail exibe Business Plan expandido (rationale + 5W2H + versão) e Canvas permanece editável", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  const api = await installMockApi(page, {
    opportunities: [OPPORTUNITY],
    initiatives: [INITIATIVE],
    businessPlans: [BUSINESS_PLAN],
  });

  await page.goto("/initiatives/ini-1");
  await expect(page.getByRole("heading", { name: "Onboarding guiado em 3 passos" })).toBeVisible();

  // Painel do Business Plan em visão expandida (F5 — plano §1.5).
  const bpPanel = page
    .locator("section.panel")
    .filter({ has: page.getByRole("heading", { name: "Business Plan — visão expandida" }) });
  await expect(bpPanel).toBeVisible();

  // Conteúdo consistente com o `GET /business-plan` mockado.
  expect(
    api.calls("GET /api/v1/initiatives/ini-1/business-plan").length,
  ).toBeGreaterThanOrEqual(1);

  // Rationale integral + os 7 campos 5W2H com seus textos (incluindo
  // recursos e valores do how_much).
  await expect(bpPanel.getByText(RATIONALE)).toBeVisible();
  const fields: Array<[string, string]> = [
    ["O quê", WHAT],
    ["Por quê", WHY],
    ["Onde", WHERE],
    ["Quando", WHEN],
    ["Quem", WHO],
    ["Como", HOW],
    ["Quanto", HOW_MUCH],
  ];
  for (const [label, value] of fields) {
    await expect(bpPanel.getByText(label, { exact: true })).toBeVisible();
    await expect(bpPanel.getByText(value)).toBeVisible();
  }

  // Metadados mantidos: itens preenchidos e versão do plano.
  await expect(bpPanel.getByText("7 de 7 itens 5W2H preenchidos")).toBeVisible();
  await expect(bpPanel.getByText("Versão: 3")).toBeVisible();

  // Link para o Canvas inalterado.
  const canvasLink = bpPanel.getByRole("link", { name: "Abrir canvas" });
  await expect(canvasLink).toHaveAttribute("href", "/initiatives/ini-1/canvas");

  // Canvas permanece editável: abre com o rascunho pré-preenchido a partir
  // do mesmo plano e salva uma alteração (fluxo de edição inalterado).
  await canvasLink.click();
  await expect(page.getByRole("heading", { name: "Business Plan Canvas" })).toBeVisible();
  await expect(page.getByText("Versão: 3")).toBeVisible();
  await expect(page.getByLabel(/Justificativa/)).toHaveValue(RATIONALE);

  const updatedRationale = `${RATIONALE} Ajuste pós-piloto.`;
  await page.getByLabel(/Justificativa/).fill(updatedRationale);
  await page.getByRole("button", { name: "Salvar plano" }).click();
  await expect(page.getByRole("status")).toContainText("Business Plan salvo.");
  await expect(page.getByText("Versão: 4")).toBeVisible();

  expect(api.state.businessPlans[0]).toMatchObject({
    initiative_id: "ini-1",
    rationale: updatedRationale,
    version: 4,
  });
});