// SDD: REQ-MVP-004
import { apiFetch } from "@/lib/http";

export interface DiscoveryContext {
  affected_audience: string | null;
  observed_problem: string | null;
  occurrence: string | null;
  reported_impact: string | null;
  mentioned_evidence: string | null;
  expected_outcome: string | null;
  measurement: string | null;
  open_questions: string | null;
}

export interface DiscoveryMessage {
  id: string;
  role: "USER" | "ASSISTANT" | "SYSTEM";
  content: string;
  sequence: number;
  created_by: string | null;
  created_at: string;
}

export interface DiscoverySession {
  id: string;
  opportunity_id: string;
  workspace_id: string;
  status: "ACTIVE" | "PAUSED" | "COMPLETED" | "FAILED";
  mode: string;
  context: DiscoveryContext;
  version: number;
  created_by: string;
  created_at: string;
  updated_at: string;
  messages: DiscoveryMessage[];
}

export function listDiscoverySessions(opportunityId: string) {
  return apiFetch<DiscoverySession[]>(`/opportunities/${encodeURIComponent(opportunityId)}/discovery-sessions`);
}
export function getDiscoverySession(sessionId: string) {
  return apiFetch<DiscoverySession>(`/discovery-sessions/${encodeURIComponent(sessionId)}`);
}
export function startDiscoverySession(opportunityId: string) {
  return apiFetch<DiscoverySession>(`/opportunities/${encodeURIComponent(opportunityId)}/discovery-sessions`, { method: "POST" });
}
export function addDiscoveryMessage(sessionId: string, content: string) {
  return apiFetch<DiscoveryMessage>(`/discovery-sessions/${encodeURIComponent(sessionId)}/messages`, {
    method: "POST",
    body: JSON.stringify({ content }),
  });
}
export function updateDiscoveryContext(
  sessionId: string,
  payload: DiscoveryContext & { expected_version: number },
) {
  return apiFetch<DiscoverySession>(`/discovery-sessions/${encodeURIComponent(sessionId)}/context`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
export function completeDiscoverySession(sessionId: string) {
  return apiFetch<DiscoverySession>(`/discovery-sessions/${encodeURIComponent(sessionId)}/complete`, { method: "POST" });
}