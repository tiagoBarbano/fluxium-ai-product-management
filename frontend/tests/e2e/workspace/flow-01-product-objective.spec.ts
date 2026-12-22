// SDD: E2E fluxo 1 (implementation-plan.md §12.3) — Criar Product e Objective com dois KRs.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

test("fluxo 1: cria Product e Objective com dois Key Results", async ({ page }) => {
  seedSession(page, { roles: ["PRODUCT_MANAGER"] });
  const api = await installMockApi(page);

  // Product pelo workspace.
  await page.goto("/workspace");
  await page.getByRole("button", { name: "Cadastrar produto" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel(/Nome/).fill("Platform Core");
  await dialog.getByLabel(/Descrição/).fill("Plataforma central de gestão de produto.");
  await dialog.getByLabel(/Visão/).fill("Ser a base única de contexto do time de produto.");
  await dialog.getByRole("button", { name: "Criar produto" }).click();
  await expect(page.getByRole("status")).toContainText(
    "Produto criado. Agora registre uma oportunidade.",
  );
  await expect.poll(() => api.state.products.length).toBe(1);
  expect(api.state.products[0]).toMatchObject({
    name: "Platform Core",
    status: "ACTIVE",
    version: 1,
    created_by: "tester",
  });

  // Objective com dois Key Results na gestão de OKRs.
  await page.goto("/workspace/okrs");
  await page.getByRole("button", { name: "Novo Objective" }).click();
  const okrDialog = page.getByRole("dialog");
  await okrDialog.getByLabel(/Objective qualitativo/).fill("Aumentar a ativação de novos clientes");
  await okrDialog.getByLabel(/Descrição do objetivo/).fill("Melhorar o primeiro valor percebido no onboarding.");
  await okrDialog.getByLabel(/Product/).selectOption({ label: "Platform Core" });
  await okrDialog.getByLabel(/Métrica específica/).fill("Ativação semanal");
  await okrDialog.getByLabel(/Alvo/).fill("75");
  await okrDialog.getByLabel(/Prazo/).fill("2026-12-31");
  await okrDialog.getByLabel(/Unidade/).fill("%");
  await okrDialog.getByRole("button", { name: "Adicionar KR" }).click();
  await okrDialog.getByLabel(/Métrica específica/).nth(1).fill("Retenção mensal");
  await okrDialog.getByLabel(/Alvo/).nth(1).fill("90");
  await okrDialog.getByLabel(/Prazo/).nth(1).fill("2026-12-31");
  await okrDialog.getByLabel(/Unidade/).nth(1).fill("%");
  await okrDialog.getByRole("button", { name: "Salvar Objective" }).click();
  await expect(page.getByRole("status")).toContainText("Objective criado.");

  await expect.poll(() => api.state.objectives.length).toBe(1);
  const objective = api.state.objectives[0];
  expect(objective).toMatchObject({
    title: "Aumentar a ativação de novos clientes",
    product_id: (api.state.products[0] as { id: string }).id,
  });
  const keyResults = objective.key_results as Array<Record<string, unknown>>;
  expect(keyResults).toHaveLength(2);
  expect(keyResults[0]).toMatchObject({
    metric: "Ativação semanal",
    target: 75,
    due_date: "2026-12-31",
    unit: "%",
  });
  expect(keyResults[1]).toMatchObject({
    metric: "Retenção mensal",
    target: 90,
    due_date: "2026-12-31",
    unit: "%",
  });
});