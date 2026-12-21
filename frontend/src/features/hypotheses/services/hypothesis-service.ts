// SDD: REQ-MVP-005
import { apiFetch } from "@/lib/http";

export interface Hypothesis {
  id: string;
  workspace_id: string;
  opportunity_id: string;
  statement: string;
  expected_behavior: string;
  expected_outcome: string;
  evidence_ids: string[];
  confidence: number;
  status: "OPEN" | "VALIDATED" | "RESOLVED";
  created_by: string;
  created_at: string;
  updated_at: string;
  version: number;
}

export function listHypotheses(opportunityId: string) {
  return apiFetch<Hypothesis[]>(`/opportunities/${encodeURIComponent(opportunityId)}/hypotheses`);
}
export function getHypothesis(hypothesisId: string) {
  return apiFetch<Hypothesis>(`/hypotheses/${encodeURIComponent(hypothesisId)}`);
}
export function createHypothesis(
  opportunityId: string,
  payload: {
    statement: string;
    expected_behavior: string;
    expected_outcome: string;
    evidence_ids?: string[];
    confidence: number;
  },
) {
  return apiFetch<Hypothesis>(`/opportunities/${encodeURIComponent(opportunityId)}/hypotheses`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
export function updateHypothesis(
  hypothesisId: string,
  payload: {
    expected_version: number;
    statement?: string;
    expected_behavior?: string;
    expected_outcome?: string;
    evidence_ids?: string[];
    confidence?: number;
    status?: Hypothesis["status"];
  },
) {
  return apiFetch<Hypothesis>(`/hypotheses/${encodeURIComponent(hypothesisId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}