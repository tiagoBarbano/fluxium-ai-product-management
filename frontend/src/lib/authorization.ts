// SDD: RN-001, RN-007
export const WRITE_ROLES = ["ADMIN", "PRODUCT_MANAGER", "CONTRIBUTOR"] as const;
export const APPROVE_ROLES = ["ADMIN", "PRODUCT_MANAGER"] as const;
// SDD: REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004 (F1: gestão de membros restrita a ADMIN)
export const MANAGE_ROLES = ["ADMIN"] as const;

export function hasAnyRole(roles: string[] | undefined, allowed: readonly string[]) {
  return Array.isArray(roles) && roles.some((role) => allowed.includes(role));
}

export function canWrite(roles: string[] | undefined) {
  return hasAnyRole(roles, WRITE_ROLES);
}

export function canApprove(roles: string[] | undefined) {
  return hasAnyRole(roles, APPROVE_ROLES);
}

// SDD: REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004 (gate da superfície administrativa; plano §5.2)
export function canManageMembers(roles: string[] | undefined) {
  return hasAnyRole(roles, MANAGE_ROLES);
}

// SDD: REQ-AI-014, AC-AI-002, decisão D5 (gate da aba "Provedores de IA";
// plano §1.9 — gestão de provedores restrita a ADMIN do tenant).
export function canManageAIProviders(roles: string[] | undefined) {
  return hasAnyRole(roles, MANAGE_ROLES);
}