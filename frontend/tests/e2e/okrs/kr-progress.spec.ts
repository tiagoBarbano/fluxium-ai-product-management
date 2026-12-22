// SDD: E2E F4 (REQ-P1-012 / AC-P1-013; implementation-plan.md §1.9/§2.5) —
// Barra de progresso current/target por Key Result na tela de OKR, com deriva
// client-side a partir de `target`/`current_value` (QO-004 confirmado pelo PO
// em 2026-12-22). Cobre: progresso correto, `current_value` nulo → 0%,
// `target` zero → "não disponível" sem barra, e limite de 100% na exibição.
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

const TIMESTAMP = "2026-12-22T10:00:00Z";

function keyResult(
  id: string,
  metric: string,
  target: number,
  current_value: number | null,
) {
  return {
    id,
    metric,
    target,
    due_date: "2026-12-31",
    current_value,
    unit: null,
    created_at: TIMESTAMP,
    updated_at: TIMESTAMP,
  };
}

function seededObjective() {
  return {
    id: "obj-1",
    workspace_id: "ws-fluxium",
    title: "Aumentar a ativação da equipe piloto",
    description: "Objetivo qualitativo de ativação.",
    product_id: "prd-1",
    key_results: [
      keyResult("kr-1", "Onboardings concluídos", 10, 4),
      keyResult("kr-2", "Descobertas sem valor atual", 5, null),
      keyResult("kr-3", "Métrica com alvo zero", 0, null),
      keyResult("kr-4", "Iniciativas acima do alvo", 10, 15),
    ],
    created_at: TIMESTAMP,
    updated_at: TIMESTAMP,
  };
}

// Linha do Key Result (div direto dentro de .okr-key-results) pela métrica.
function krRow(page: import("@playwright/test").Page, metric: string) {
  return page
    .locator(".okr-key-results > div")
    .filter({ hasText: metric });
}

test("F4: barra de progresso por KR exibe current/target, nulo → 0%, alvo zero → não disponível e cap em 100% (AC-P1-013)", async ({ page }) => {
  seedSession(page, { roles: ["ADMIN"] });
  await installMockApi(page, { objectives: [seededObjective()] });

  await page.goto("/workspace/okrs");

  // KR com progresso parcial: 4/10 → barra em 40% (aria-valuenow e largura).
  const partial = krRow(page, "Onboardings concluídos");
  await expect(partial.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "40");
  await expect(partial.locator(".kr-progress-fill")).toHaveAttribute("style", /width:\s*40%/);
  await expect(partial.locator(".kr-progress-value")).toHaveText("40%");

  // `current_value` nulo → 0% (barra presente, largura zero).
  const nullCurrent = krRow(page, "Descobertas sem valor atual");
  await expect(nullCurrent.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "0");
  await expect(nullCurrent.locator(".kr-progress-fill")).toHaveAttribute("style", /width:\s*0%/);
  await expect(nullCurrent.locator(".kr-progress-value")).toHaveText("0%");

  // `target` zero → "não disponível" e nenhuma barra.
  const zeroTarget = krRow(page, "Métrica com alvo zero");
  await expect(zeroTarget.locator(".kr-progress-unavailable")).toHaveText("Progresso não disponível");
  await expect(zeroTarget.getByRole("progressbar")).toHaveCount(0);
  await expect(zeroTarget.locator(".kr-progress-fill")).toHaveCount(0);

  // Percentual limitado a 100% na exibição: 15/10 → 100% (não 150%).
  const capped = krRow(page, "Iniciativas acima do alvo");
  await expect(capped.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
  await expect(capped.locator(".kr-progress-fill")).toHaveAttribute("style", /width:\s*100%/);
  await expect(capped.locator(".kr-progress-value")).toHaveText("100%");
});
