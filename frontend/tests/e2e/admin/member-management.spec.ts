// SDD: REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004, AC-P1-001, AC-P1-002
// (E2E F1 — plano §5.1: frontend/tests/e2e/admin/member-management.spec.ts).
import { expect, test } from "@playwright/test";
import { installMockApi, seedSession } from "../helpers/mock-api";

interface MockMember {
  id: string;
  username: string;
  roles: string[];
  workspace_ids: string[];
  active: boolean;
  created_at: string;
  updated_at: string | null;
}

const now = () => new Date().toISOString();

function installMembersMock(api: Awaited<ReturnType<typeof installMockApi>>, members: MockMember[]) {
  let counter = 0;
  api.route(/^\/api\/v1\/identity\/users$/, ({ method, body }) => {
    if (method === "GET") return { body: members };
    if (method === "POST") {
      const payload = body as { username: string; roles: string[] };
      const member: MockMember = {
        id: `usr-${++counter}`,
        username: payload.username,
        roles: payload.roles,
        workspace_ids: ["ws-fluxium"],
        active: true,
        created_at: now(),
        updated_at: null,
      };
      members.push(member);
      return {
        status: 201,
        body: {
          id: member.id,
          username: member.username,
          tenant_id: "tenant-fluxium",
          roles: member.roles,
          workspace_ids: member.workspace_ids,
          created_at: member.created_at,
        },
      };
    }
    return { status: 405, body: { detail: "method not allowed" } };
  });
  api.route(/^\/api\/v1\/identity\/users\/([^/]+)$/, ({ method, pathname, body }) => {
    if (method !== "PATCH") return { status: 405, body: { detail: "method not allowed" } };
    const userId = pathname.split("/").pop();
    const member = members.find((item) => item.id === userId);
    if (!member) return { status: 404, body: { detail: "Member not found" } };
    const payload = (body ?? {}) as { roles?: string[]; active?: boolean };
    if (payload.roles) member.roles = payload.roles;
    if (payload.active === false) member.active = false;
    member.updated_at = now();
    return { body: member };
  });
}

test("admin lista, cria, altera papel e desativa membros (REQ-P1-001..004)", async ({ page }) => {
  seedSession(page, { username: "admin", roles: ["ADMIN"] });
  const members: MockMember[] = [
    {
      id: "usr-alice",
      username: "alice",
      roles: ["CONTRIBUTOR"],
      workspace_ids: ["ws-fluxium"],
      active: true,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: null,
    },
  ];
  const api = await installMockApi(page);
  installMembersMock(api, members);

  await page.goto("/admin");

  // Item de nav visível apenas para ADMIN (gating canManageMembers).
  await expect(page.getByRole("link", { name: "Administração" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Gestão de membros" })).toBeVisible();

  // Listagem de membros do workspace (REQ-P1-001).
  const aliceRow = page.locator("tr").filter({ hasText: "alice" });
  await expect(aliceRow).toBeVisible();
  await expect(aliceRow).toContainText("Contribuidor");
  await expect(aliceRow).toContainText("Ativo");

  // Alteração de papel (REQ-P1-003).
  await aliceRow.locator("select").selectOption("ADMIN");
  await expect(page.getByRole("status")).toContainText("Papel atualizado.");
  await expect(aliceRow.locator("select")).toHaveValue("ADMIN");

  // Criação de usuário com papel (REQ-P1-002).
  await page.getByLabel("Nome de usuário", { exact: true }).fill("bob");
  await page.getByLabel("Senha", { exact: true }).fill("a-strong-password-123");
  await page.locator(".creation-form select").selectOption("Gerente de produto");
  await page.getByRole("button", { name: "Criar membro" }).click();
  await expect(page.getByRole("status")).toContainText("Membro criado.");
  const bobRow = page.locator("tr").filter({ hasText: "bob" });
  await expect(bobRow).toBeVisible();
  await expect(bobRow).toContainText("Gerente de produto");

  // Desativação de membro (REQ-P1-004): situação muda, ação fica bloqueada.
  await bobRow.getByRole("button", { name: "Desativar" }).click();
  await expect(page.getByRole("status")).toContainText("Membro desativado.");
  await expect(bobRow).toContainText("Desativado");
  await expect(bobRow.getByRole("button", { name: "Desativar" })).toBeDisabled();

  expect(members.find((member) => member.id === "usr-1")?.roles).toEqual(["PRODUCT_MANAGER"]);
});

test("papel não ADMIN não acessa a gestão de membros (AC-P1-002)", async ({ page }) => {
  seedSession(page, { username: "contrib", roles: ["CONTRIBUTOR"] });
  const api = await installMockApi(page);
  installMembersMock(api, []);

  await page.goto("/admin");

  await expect(page.locator(".error-box")).toContainText("A gestão de membros exige o papel ADMIN.");
  await expect(page.getByRole("link", { name: "Administração" })).toHaveCount(0);
  expect(api.calls("GET /api/v1/identity/users")).toHaveLength(0);
});