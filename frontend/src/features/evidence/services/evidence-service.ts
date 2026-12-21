// SDD: REQ-MVP-005
import { apiFetch } from "@/lib/http";

export interface Evidence {
  id: string;
  workspace_id: string;
  opportunity_id: string;
  problem_id: string | null;
  hypothesis_id: string | null;
  type: "INTERVIEW" | "ANALYTICS" | "SUPPORT" | "RESEARCH" | "DOCUMENT" | "EXPERIMENT" | "OPERATIONAL_DATA" | "CUSTOMER_FEEDBACK";
  origin: "MANUAL" | "IMPORTED";
  description: string;
  source: string | null;
  reference: string | null;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export function createEvidence(
  problemId: string,
  payload: {
    type: Evidence["type"];
    origin: Evidence["origin"];
    description: string;
    hypothesis_id?: string;
    source?: string;
    reference?: string;
  },
) {
  return apiFetch<Evidence>(`/business-problems/${encodeURIComponent(problemId)}/evidence`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
export function listEvidence(problemId: string) {
  return apiFetch<Evidence[]>(`/business-problems/${encodeURIComponent(problemId)}/evidence`);
}