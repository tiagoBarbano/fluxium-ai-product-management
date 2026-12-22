// SDD: E2E fluxo 3 (implementation-plan.md §12.3) — Continuar Discovery manualmente sem IA.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

const CONTEXT_SEED = {
  affected_audience: null,
  observed_problem: "Admins não concluem o primeiro projeto.",
  occurrence: null,
  reported_impact: null,
  mentioned_evidence: null,
  expected_outcome: null,
  measurement: null,
  open_questions: null,
};

test("fluxo 3: continua Discovery manualmente sem invocação de IA", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  const api = await installMockApi(page, {
    opportunities: [
      {
        id: "opp-1",
        product_id: "prd-1",
        title: "Onboarding confuso para admins",
        description: "Admins relatam dificuldade.",
        objective_ids: [],
        status: "NEW",
        workspace_id: "ws-fluxium",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        version: 1,
      },
    ],
    discoverySessions: [
      {
        id: "dsc-1",
        opportunity_id: "opp-1",
        workspace_id: "ws-fluxium",
        status: "ACTIVE",
        mode: "MANUAL",
        context: { ...CONTEXT_SEED },
        version: 1,
        created_by: "tester",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        messages: [],
      },
    ],
  });

  await page.goto("/workspace/opportunities/opp-1/discovery");
  await expect(page.getByText("Modo manual", { exact: true })).toBeVisible();
  await expect(page.getByRole("status")).toHaveCount(0);

  // Preenchimento manual do contexto (sem nenhum endpoint de IA/provider).
  await page.getByLabel("Público afetado").fill("Administradores de contas enterprise.");
  await page.getByLabel("Resultado esperado").fill("Primeiro projeto concluído em 10 minutos.");
  await expect(page.getByText("Alterações não salvas")).toBeVisible();
  await page.getByRole("button", { name: "Salvar contexto" }).click();
  await expect(page.getByRole("status")).toContainText("Contexto salvo.");
  await expect.poll(() =>
    (api.state.discoverySessions[0] as { context: Record<string, string | null> }).context
      .affected_audience,
  ).toBe("Administradores de contas enterprise.");
  expect((api.state.discoverySessions[0] as { version: number }).version).toBe(2);

  // Mensagem manual na conversa (modo MANUAL não gera resposta de assistente).
  await page.getByLabel("Mensagem").fill("Registrar relato do cliente sobre o erro de permissão.");
  await page.getByRole("button", { name: "Enviar" }).click();
  await expect(page.getByText("Você")).toBeVisible();
  await expect(page.getByText("Registrar relato do cliente sobre o erro de permissão.")).toBeVisible();
  await expect.poll(() =>
    (api.state.discoverySessions[0] as { messages: unknown[] }).messages.length,
  ).toBe(1);

  // Conclusão da sessão exige confirmação humana.
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Concluir sessão" }).click();
  await expect(page.getByRole("status")).toContainText("Sessão concluída.");
  await expect(page.getByText("COMPLETED")).toBeVisible();
  // Contexto passa a somente leitura: campos preenchidos marcados como confirmados.
  await expect(page.getByText("Confirmação registrada").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Salvar contexto" })).toHaveCount(0);

  // RN-001: nenhuma chamada de IA/provider foi feita durante todo o fluxo.
  expect(
    api.requests.filter((entry) => /provider|gateway|chat|completion|llm|assist/i.test(entry)),
  ).toEqual([]);
  expect((api.state.discoverySessions[0] as { mode: string }).mode).toBe("MANUAL");
});