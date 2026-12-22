// SDD: REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004 (F1 — chamadas de identidade; plano §5.1)
import { apiFetch } from "@/lib/http";
import type { CreateMemberRequest, CreatedMember, Member, UpdateMemberRequest } from "@/types/api";

export function listMembers(workspaceId: string) {
  const params = new URLSearchParams({ workspace_id: workspaceId, limit: "50" });
  return apiFetch<Member[]>(`/identity/users?${params.toString()}`);
}

export function createMember(request: CreateMemberRequest) {
  return apiFetch<CreatedMember>("/identity/users", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export function updateMember(userId: string, request: UpdateMemberRequest) {
  return apiFetch<Member>(`/identity/users/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(request),
  });
}