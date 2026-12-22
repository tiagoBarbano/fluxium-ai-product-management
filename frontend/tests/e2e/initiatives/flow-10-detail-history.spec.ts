// SDD: E2E fluxo 10 (implementation-plan.md §12.3) — Consultar histórico na Initiative Detail.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 10: consulta histórico de propostas e auditoria na Initiative Detail", async ({ page }) => {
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
        status: "READY_FOR_PRIORITIZATION",
        readiness_score: 0.72,
        readiness_confidence: 0.64,
        delivery_confidence: null,
        outcome_confidence: null,
        created_by: "tester",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        version: 4,
      },
    ],
    proposals: [
      {
        id: "prp-1",
        initiative_id: "ini-1",
        assessment_id: "asm-1",
        changes: { readiness_score: 0.72, readiness_confidence: 0.64 },
        status: "APPROVED",
        created_by: "tester",
        decided_by: "tiago",
        decision_reason: null,
        created_at: "2026-12-19T10:00:00Z",
        decided_at: "2026-12-19T12:00:00Z",
        expected_initiative_version: 3,
        business_document: {
          title: "Proposta de atualização de prontidão",
          questions: [],
          manual_content: "",
        },
      },
      {
        id: "prp-2",
        initiative_id: "ini-1",
        assessment_id: "asm-2",
        changes: { readiness_score: 0.8 },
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
      },
    ],
    auditEvents: [
      {
        event_id: "evt-1",
        tenant_id: "tenant-fluxium",
        workspace_id: "ws-fluxium",
        actor: "tiago",
        action: "proposal.approved",
        resource: "proposal",
        resource_id: "prp-1",
        before_version: 3,
        after_version: 4,
        assessment: "asm-1",
        provider: null,
        model: null,
        prompt: null,
        correlation_id: "corr-1",
        trace_id: null,
        metadata: { initiative_id: "ini-1" },
        created_at: "2026-12-19T12:00:00Z",
      },
      {
        event_id: "evt-2",
        tenant_id: "tenant-fluxium",
        workspace_id: "ws-fluxium",
        actor: "tester",
        action: "initiative.created",
        resource: "initiative",
        resource_id: "ini-1",
        before_version: null,
        after_version: 1,
        assessment: null,
        provider: null,
        model: null,
        prompt: null,
        correlation_id: "corr-2",
        trace_id: null,
        metadata: {},
        created_at: "2026-12-18T09:00:00Z",
      },
    ],
  });

  await page.goto("/initiatives/ini-1");
  await expect(page.getByRole("heading", { name: "Onboarding guiado em 3 passos" })).toBeVisible();

  // Seção de histórico: propostas e decisões.
  await expect(page.getByRole("heading", { name: "Propostas e decisões" })).toBeVisible();
  await expect(page.getByText("Proposta de atualização de prontidão")).toHaveCount(2);
  await expect(page.getByText("Decidida por tiago")).toBeVisible();
  await expect(page.getByText("Aguardando decisão")).toBeVisible();

  // Tabela de auditoria com ação, responsável e quando.
  await expect(page.getByRole("columnheader", { name: "Ação" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Responsável" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Quando" })).toBeVisible();
  await expect(page.getByText("proposal.approved")).toBeVisible();
  await expect(page.getByText("initiative.created")).toBeVisible();
  await expect(page.getByRole("cell", { name: "tiago", exact: true })).toBeVisible();

  // RN-007: assessments imutáveis permanecem consultáveis.
  // (A chamada pode ocorrer mais de uma vez em Strict Mode; basta ter ocorrido.)
  expect(
    api.calls("GET /api/v1/initiatives/ini-1/readiness-assessments").length,
  ).toBeGreaterThanOrEqual(1);
  expect(api.calls("GET /api/v1/initiatives/ini-1/proposals").length).toBeGreaterThanOrEqual(1);
  expect(
    api.urls.some((entry) => entry.includes("initiative_id=ini-1")),
  ).toBe(true);
});