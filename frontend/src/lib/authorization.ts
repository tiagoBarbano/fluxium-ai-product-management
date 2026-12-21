// SDD: RN-001, RN-007
export const WRITE_ROLES = ["ADMIN", "PRODUCT_MANAGER", "CONTRIBUTOR"] as const;
export const APPROVE_ROLES = ["ADMIN", "PRODUCT_MANAGER"] as const;

export function hasAnyRole(roles: string[] | undefined, allowed: readonly string[]) {
  return Array.isArray(roles) && roles.some((role) => allowed.includes(role));
}

export function canWrite(roles: string[] | undefined) {
  return hasAnyRole(roles, WRITE_ROLES);
}

export function canApprove(roles: string[] | undefined) {
  return hasAnyRole(roles, APPROVE_ROLES);
}