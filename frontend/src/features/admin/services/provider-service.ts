// SDD: REQ-AI-001, REQ-AI-002, REQ-AI-003, REQ-AI-004, REQ-AI-005, REQ-AI-009,
// NFR-AI-002 (cadastro de provedores de IA por tenant; plano §1.9/§7 passo 9).
// Cliente dos 6 endpoints de /api/v1/ai-providers — tipos alinhados aos schemas
// do backend (backend/app/features/ai_providers/schemas/). Nenhuma resposta
// expõe a `api_key` em texto claro (apenas `api_key_masked`); a chave só entra
// em requisições de criação/alteração e nunca é armazenada/exibida em claro.
import { apiFetch } from "@/lib/http";
import type {
  AIProvider,
  CreateAIProviderRequest,
  TestConnectionResult,
  UpdateAIProviderRequest,
} from "@/types/api";

const LIST_LIMIT = 50;

export function listAIProviders() {
  const params = new URLSearchParams({ limit: String(LIST_LIMIT) });
  return apiFetch<AIProvider[]>(`/ai-providers?${params.toString()}`);
}

export function createAIProvider(request: CreateAIProviderRequest) {
  return apiFetch<AIProvider>("/ai-providers", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export function updateAIProvider(providerId: string, request: UpdateAIProviderRequest) {
  return apiFetch<AIProvider>(`/ai-providers/${providerId}`, {
    method: "PATCH",
    body: JSON.stringify(request),
  });
}

export function selectAIProvider(providerId: string) {
  return apiFetch<AIProvider>(`/ai-providers/${providerId}/select`, {
    method: "POST",
  });
}

export function testAIProviderConnection(providerId: string) {
  return apiFetch<TestConnectionResult>(`/ai-providers/${providerId}/test-connection`, {
    method: "POST",
  });
}

export function deactivateAIProvider(providerId: string) {
  return apiFetch<AIProvider>(`/ai-providers/${providerId}/deactivate`, {
    method: "POST",
  });
}