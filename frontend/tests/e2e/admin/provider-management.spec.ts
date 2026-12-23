// SDD: REQ-AI-014, AC-AI-002, AC-AI-010, AC-AI-015, NFR-AI-002
// (E2E — aba "Provedores de IA" do /admin; implementation-plan.md §7 passo 9,
// padrão frontend/tests/e2e/admin/member-management.spec.ts: mock de rede).
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

// Chave usada apenas como input do formulário de criação. Nenhuma resposta
// mockada nem renderização da UI pode conter este valor (REQ-AI-008/NFR-AI-002).
const SECRET_KEY = "sk-e2e-secret-key-never-returned";

interface MockProvider {
  id: string;
  name: string;
  kind: string;
  base_url: string;
  model: string;
  active: boolean;
  in_use: boolean;
  api_key_masked: string;
  created_at: string;
  updated_at: string;
  created_by: string;
  updated_by: string;
}

const now = () => new Date().toISOString();

/**
 * Respostas no shape de AIProviderResponse do backend
 * (backend/app/features/ai_providers/schemas/responses.py): SEMPRE com
 * `api_key_masked` e JAMAIS com `api_key`.
 */
function providerResponseBody(provider: MockProvider): Record<string, unknown> {
  const body: Record<string, unknown> = {
    id: provider.id,
    name: provider.name,
    kind: provider.kind,
    base_url: provider.base_url,
    model: provider.model,
    active: provider.active,
    in_use: provider.in_use,
    api_key_masked: provider.api_key_masked,
    created_at: provider.created_at,
    updated_at: provider.updated_at,
    created_by: provider.created_by,
    updated_by: provider.updated_by,
  };
  // AC-AI-009/AC-AI-015: verificação explícita de que nenhuma resposta contém
  // campo de chave (em claro ou criptografada).
  expect(Object.keys(body)).not.toContain("api_key");
  expect(JSON.stringify(body)).not.toContain(SECRET_KEY);
  return body;
}

function installProvidersMock(
  api: Awaited<ReturnType<typeof installMockApi>>,
  providers: MockProvider[],
) {
  const capturedBodies: unknown[] = [];
  let counter = 0;
  let testConnectionOutcome: { ok: boolean; reason: string } = { ok: true, reason: "ok" };

  const record = (body: unknown) => {
    capturedBodies.push(body);
    return body;
  };

  api.route(/^\/api\/v1\/ai-providers$/, ({ method, body }) => {
    if (method === "GET") return { body: record(providers.map((item) => ({ ...item }))) };
    if (method === "POST") {
      const payload = body as { name: string; kind: string; base_url: string; model: string; api_key: string };
      const provider: MockProvider = {
        id: `prv-mock-${++counter}`,
        name: payload.name,
        kind: payload.kind,
        base_url: payload.base_url,
        model: payload.model,
        active: true,
        in_use: false,
        // O backend mascara a chave (crypto.mask_api_key: prefixo até o primeiro
        // `-` + `***`, máx. 8 chars) — o mock reproduz esse contrato; a chave em
        // claro nunca sai do cliente.
        api_key_masked: `${payload.api_key.slice(0, Math.min(payload.api_key.indexOf("-") + 1 || 8, 8))}***`,
        created_at: now(),
        updated_at: now(),
        created_by: "tester",
        updated_by: "tester",
      };
      providers.push(provider);
      return { status: 201, body: record(providerResponseBody(provider)) };
    }
    return { status: 405, body: { detail: "method not allowed" } };
  });

  api.route(/^\/api\/v1\/ai-providers\/([^/]+)\/(select|deactivate|test-connection)$/, ({ method, pathname }) => {
    const providerId = pathname.split("/").slice(-2, -1)[0];
    const action = pathname.split("/").pop();
    const provider = providers.find((item) => item.id === providerId);
    if (!provider) return { status: 404, body: { detail: "Provedor não encontrado." } };
    if (action === "select") {
      if (!provider.active) return { status: 409, body: { detail: "Provedor inativo não pode ser selecionado." } };
      for (const item of providers) item.in_use = item.id === providerId;
      return { body: record(providerResponseBody(provider)) };
    }
    if (action === "deactivate") {
      provider.active = false;
      provider.updated_at = now();
      return { body: record(providerResponseBody(provider)) };
    }
    // test-connection (REQ-AI-009): o desfecho é configurável por teste; o
    // backend não retorna credencial em nenhum caso (AC-AI-010).
    if (method !== "POST") return { status: 405, body: { detail: "method not allowed" } };
    return { body: record({ ...testConnectionOutcome }) };
  });

  return {
    capturedBodies,
    setTestConnectionOutcome: (outcome: { ok: boolean; reason: string }) => {
      testConnectionOutcome = outcome;
    },
  };
}

function seedProvider(overrides: Partial<MockProvider> = {}): MockProvider {
  return {
    id: "prv-seed-1",
    name: "Ollama local",
    kind: "ollama",
    base_url: "http://ollama:11434",
    model: "llama3.1",
    active: true,
    in_use: true,
    api_key_masked: "loc***",
    created_at: "2026-12-20T10:00:00Z",
    updated_at: "2026-12-20T10:00:00Z",
    created_by: "admin",
    updated_by: "admin",
    ...overrides,
  };
}

test("ADMIN gerencia provedores de IA: listar, criar, testar, escolher e desativar (REQ-AI-014, AC-AI-015)", async ({ page }) => {
  seedSession(page, { username: "admin", roles: ["ADMIN"] });
  const providers: MockProvider[] = [seedProvider()];
  const api = await installMockApi(page);
  const mock = installProvidersMock(api, providers);

  await page.goto("/admin");

  // Aba "Provedores de IA" visível apenas para ADMIN (gating ADMIN; AC-AI-002).
  await expect(page.getByRole("tab", { name: /Provedores de IA/ })).toBeVisible();
  await page.getByRole("tab", { name: /Provedores de IA/ }).click();

  // Aviso de escopo tenant (QO-002 resolvida pelo PO em 2026-12-23): a aba exibe
  // os provedores do tenant independentemente do workspace selecionado.
  await expect(page.getByText(/pertencem a todo o tenant/i)).toBeVisible();

  // Listagem tenant-scoped com masking (REQ-AI-001/REQ-AI-008): chave nunca em
  // claro — apenas o valor mascarado.
  const seedRow = page.locator("tr").filter({ hasText: "Ollama local" });
  await expect(seedRow).toBeVisible();
  await expect(seedRow).toContainText("loc***");
  await expect(seedRow).toContainText("Em uso");

  // Criação de provedor (REQ-AI-002): formulário com kind/base_url/model/api_key.
  await page.getByLabel("Nome", { exact: true }).fill("Claude piloto");
  await page.locator(".creation-form select").selectOption("openai_compatible");
  await page.getByLabel("URL base", { exact: true }).fill("https://api.example.com");
  await page.getByLabel("Modelo", { exact: true }).fill("claude-sonnet-4-5");
  await page.getByLabel("Chave de API", { exact: true }).fill(SECRET_KEY);
  await page.getByRole("button", { name: "Criar provedor" }).click();
  await expect(page.getByRole("status")).toContainText("Provedor criado.");

  const newRow = page.locator("tr").filter({ hasText: "Claude piloto" });
  await expect(newRow).toBeVisible();
  await expect(newRow).toContainText("OpenAI-compatible");
  // A chave criada aparece APENAS mascarada (sk-***), nunca em texto claro.
  await expect(newRow).toContainText("sk-***");
  await expect(page.getByText(SECRET_KEY)).toHaveCount(0);

  // Teste de conexão com sucesso (AC-AI-010/REQ-AI-009).
  mock.setTestConnectionOutcome({ ok: true, reason: "ok" });
  await newRow.getByRole("button", { name: "Testar conexão" }).click();
  await expect(page.getByRole("status")).toContainText("Conexão testada com sucesso.");

  // Teste de conexão com indisponibilidade (AC-AI-010): motivo sem credencial.
  mock.setTestConnectionOutcome({ ok: false, reason: "unavailable" });
  await seedRow.getByRole("button", { name: "Testar conexão" }).click();
  await expect(page.getByRole("status")).toContainText("Provedor indisponível");

  // Seleção do provedor em uso (REQ-AI-005/RN-AI-001): seleção única por tenant.
  await newRow.getByRole("button", { name: "Escolher em uso" }).click();
  await expect(page.getByRole("status")).toContainText("Provedor selecionado como em uso.");
  await expect(newRow).toContainText("Em uso");
  await expect(seedRow).not.toContainText("Em uso");

  // Desativação (REQ-AI-004/RN-AI-007): sem exclusão física; ação fica bloqueada.
  await seedRow.getByRole("button", { name: "Desativar" }).click();
  await expect(page.getByRole("status")).toContainText("Provedor desativado.");
  await expect(seedRow).toContainText("Desativado");
  await expect(seedRow.getByRole("button", { name: "Desativar" })).toBeDisabled();

  // Evidência de que nenhuma resposta mockada contém campo de chave ou a chave
  // em texto claro (REQ-AI-008/AC-AI-009/AC-AI-015).
  expect(mock.capturedBodies.length).toBeGreaterThan(0);
  for (const body of mock.capturedBodies) {
    const serialized = JSON.stringify(body);
    expect(serialized).not.toContain(SECRET_KEY);
    if (body && typeof body === "object" && !Array.isArray(body)) {
      expect(Object.keys(body)).not.toContain("api_key");
    }
  }
});

test("papel não ADMIN não acessa a aba de provedores de IA (AC-AI-002)", async ({ page }) => {
  seedSession(page, { username: "contrib", roles: ["CONTRIBUTOR"] });
  const api = await installMockApi(page);
  installProvidersMock(api, []);

  await page.goto("/admin");

  await expect(page.locator(".error-box")).toContainText("A gestão de membros exige o papel ADMIN.");
  await expect(page.getByRole("tab", { name: /Provedores de IA/ })).toHaveCount(0);
  expect(api.calls("GET /api/v1/ai-providers")).toHaveLength(0);
});