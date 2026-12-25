// Captura de telas para o manual do usuário (docs/plan/manual-do-usuario.md).
// Uso: node scripts/capture-manual.mjs  (frontend rodando em http://localhost:3000)
// Requer: credenciais de ADMIN em FLUXIUM_MANUAL_USERNAME / FLUXIUM_MANUAL_PASSWORD
//         (ou prompt); tenant em FLUXIUM_MANUAL_TENANT (padrão tenant-1).
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";

const BASE = process.env.FLUXIUM_MANUAL_BASE_URL ?? "http://localhost:3000";
const TENANT = process.env.FLUXIUM_MANUAL_TENANT ?? "tenant-1";
const OUT = resolve(process.argv[2] ?? "../docs/plan/manual-assets");

const OPPORTUNITY_ID = process.env.FLUXIUM_MANUAL_OPPORTUNITY_ID ?? "";
const INITIATIVE_ID = process.env.FLUXIUM_MANUAL_INITIATIVE_ID ?? "";

mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 2,
});
const page = await context.newPage();

async function shot(name, path, waitMs = 1200) {
  await page.goto(`${BASE}${path}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(waitMs);
  await page.screenshot({ path: resolve(OUT, `${name}.png`), fullPage: true });
  console.log(`ok: ${name}.png <- ${path}`);
}

// 1. Login (sem sessão)
await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
await page.screenshot({ path: resolve(OUT, "01-login.png"), fullPage: true });
console.log("ok: 01-login.png");

// 2. Login real (formulário) para obter sessão
const username = process.env.FLUXIUM_MANUAL_USERNAME;
const password = process.env.FLUXIUM_MANUAL_PASSWORD;
if (!username || !password) {
  console.error("Defina FLUXIUM_MANUAL_USERNAME e FLUXIUM_MANUAL_PASSWORD.");
  await browser.close();
  process.exit(1);
}
await page.fill("#tenant", TENANT);
await page.fill("#username", username);
await page.fill("#password", password);
await page.click("button.primary-button");
await page.waitForURL(`${BASE}/`, { timeout: 15000 });
await page.waitForTimeout(1500);

// 3. Telas principais
await shot("02-visao-geral", "/", 2000);
await shot("03-workspace-produto", "/workspace/products");
await shot("04-workspace-okrs", "/workspace/okrs");
await shot("05-workspace-oportunidades", "/workspace/opportunities");
if (OPPORTUNITY_ID) {
  await shot("06-oportunidade-detalhe", `/workspace/opportunities/${OPPORTUNITY_ID}`, 2000);
}
await shot("07-workspace-iniciativas", "/workspace/initiatives");
if (INITIATIVE_ID) {
  await shot("08-iniciativa-detalhe", `/initiatives/${INITIATIVE_ID}`, 2000);
  await shot("09-readiness", `/readiness/${INITIATIVE_ID}`, 2000);
}
await shot("10-propostas", "/proposals");
await shot("11-admin-membros", "/admin", 1500);

// 12. Admin — aba Provedores de IA
await page.goto(`${BASE}/admin`, { waitUntil: "networkidle" });
await page.waitForTimeout(800);
const providersTab = page.getByRole("tab", { name: /Provedores de IA/i });
if (await providersTab.count()) {
  await providersTab.first().click();
  await page.waitForTimeout(1200);
  await page.screenshot({ path: resolve(OUT, "12-admin-provedores-ia.png"), fullPage: true });
  console.log("ok: 12-admin-provedores-ia.png");
} else {
  console.log("aviso: aba Provedores de IA não encontrada");
}

// 13. Trilha de auditoria
await shot("13-auditoria", "/audit", 1500);

await browser.close();
console.log(`captura concluída em ${OUT}`);