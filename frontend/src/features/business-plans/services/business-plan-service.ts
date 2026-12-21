// SDD: REQ-MVP-012
import { apiFetch } from "@/lib/http";

export interface BusinessPlan {
  id: string;
  initiative_id: string;
  workspace_id: string;
  rationale: string;
  what: string | null;
  why: string | null;
  where: string | null;
  when: string | null;
  who: string | null;
  how: string | null;
  how_much: string | null;
  metrics: string[];
  risks: string[];
  created_at: string;
  updated_at: string;
  version: number;
}

export function getBusinessPlan(initiativeId: string) {
  return apiFetch<BusinessPlan>(`/initiatives/${encodeURIComponent(initiativeId)}/business-plan`);
}
export function updateBusinessPlan(
  initiativeId: string,
  payload: {
    expected_version: number;
    rationale?: string;
    what?: string;
    why?: string;
    where?: string;
    when?: string;
    who?: string;
    how?: string;
    how_much?: string;
    metrics?: string[];
    risks?: string[];
  },
) {
  return apiFetch<BusinessPlan>(`/initiatives/${encodeURIComponent(initiativeId)}/business-plan`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}