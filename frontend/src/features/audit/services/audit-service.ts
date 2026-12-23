import { apiFetch } from "@/lib/http";
import type { AuditEventPage } from "@/types/api";

// SDD: AC-AI-014 (correção M-1) — `workspaceId` opcional: quando ausente, a
// consulta é tenant-scoped (o backend retorna os eventos do tenant dos claims,
// incluindo `workspace_id=""`, como os de `ai_provider`).
export interface AuditFilters { workspaceId?: string; initiativeId?: string; resource?: string; resourceId?: string; cursor?: string; }
export function listAuditEvents(filters: AuditFilters) {
  const params = new URLSearchParams({ limit: "20" });
  if (filters.workspaceId) params.set("workspace_id", filters.workspaceId);
  if (filters.initiativeId) params.set("initiative_id", filters.initiativeId);
  if (filters.resource) params.set("resource", filters.resource);
  if (filters.resourceId) params.set("resource_id", filters.resourceId);
  if (filters.cursor) params.set("cursor", filters.cursor);
  return apiFetch<AuditEventPage>(`/audit-events?${params.toString()}`);
}