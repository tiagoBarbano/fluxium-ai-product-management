// SDD: REQ-MVP-005
import { apiFetch } from "@/lib/http";

export interface BusinessProblem {
  id: string;
  workspace_id: string;
  product_id: string;
  opportunity_id: string;
  description: string;
  audience: string;
  reported_impact: string;
  estimated_impact: string | null;
  status: "DRAFT" | "TESTING" | "VALIDATED" | "INVALIDATED";
  created_by: string;
  created_at: string;
  updated_at: string;
  version: number;
}

export function listBusinessProblems(opportunityId: string) {
  return apiFetch<BusinessProblem[]>(`/opportunities/${encodeURIComponent(opportunityId)}/business-problems`);
}
export function getBusinessProblem(problemId: string) {
  return apiFetch<BusinessProblem>(`/business-problems/${encodeURIComponent(problemId)}`);
}
export function createBusinessProblem(
  opportunityId: string,
  payload: { description: string; audience: string; reported_impact: string; estimated_impact?: string },
) {
  return apiFetch<BusinessProblem>(`/opportunities/${encodeURIComponent(opportunityId)}/business-problems`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
export function updateBusinessProblem(
  problemId: string,
  payload: {
    expected_version: number;
    description?: string;
    audience?: string;
    reported_impact?: string;
    estimated_impact?: string | null;
    status?: BusinessProblem["status"];
  },
) {
  return apiFetch<BusinessProblem>(`/business-problems/${encodeURIComponent(problemId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}