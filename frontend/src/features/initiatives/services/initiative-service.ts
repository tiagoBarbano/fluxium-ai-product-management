import { apiFetch } from "@/lib/http";
export interface Initiative {
  id: string;
  workspace_id: string;
  product_id: string;
  opportunity_id: string;
  problem_id: string | null;
  title: string;
  objective: string;
  hypothesis_ids: string[];
  objective_ids: string[];
  evidence_ids: string[];
  scope: string;
  out_of_scope: string | null;
  status: string;
  readiness_score: number | null;
  readiness_confidence: number | null;
  delivery_confidence: number | null;
  outcome_confidence: number | null;
  created_by: string;
  created_at: string;
  updated_at: string;
  version: number;
}
export function listInitiatives(productId: string) {
  return apiFetch<Initiative[]>(`/products/${productId}/initiatives`);
}
export function getInitiative(initiativeId: string) {
  return apiFetch<Initiative>(`/initiatives/${initiativeId}`);
}
export function createInitiative(
  opportunityId: string,
  payload: {
    title: string;
    objective: string;
    scope: string;
    product_id?: string;
    problem_id?: string;
    hypothesis_ids?: string[];
    objective_ids?: string[];
    evidence_ids?: string[];
    out_of_scope?: string;
    readiness_score?: number;
    readiness_confidence?: number;
    delivery_confidence?: number;
    outcome_confidence?: number;
  },
) {
  return apiFetch<Initiative>(`/opportunities/${opportunityId}/initiatives`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
export function updateInitiative(
  initiativeId: string,
  payload: {
    expected_version: number;
    title?: string;
    objective?: string;
    scope?: string;
    problem_id?: string;
    hypothesis_ids?: string[];
    objective_ids?: string[];
    evidence_ids?: string[];
    out_of_scope?: string;
    readiness_score?: number;
    readiness_confidence?: number;
    delivery_confidence?: number;
    outcome_confidence?: number;
  },
) {
  return apiFetch<Initiative>(`/initiatives/${initiativeId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
export function transitionInitiativeStatus(initiativeId: string, targetStatus: string, expectedVersion: number) {
  return apiFetch<Initiative>(`/initiatives/${initiativeId}/status-transitions`, {
    method: "POST",
    body: JSON.stringify({ target_status: targetStatus, expected_version: expectedVersion }),
  });
}