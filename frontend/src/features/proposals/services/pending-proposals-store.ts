// SDD: REQ-P1-007, AC-P1-008 (F3 — notificação in-app de decisões pendentes; plano §1.4/§2.2)
import { listPendingProposals } from "@/features/readiness/services/readiness-service";

/**
 * Store cliente da contagem de propostas `PENDING` (REQ-P1-007).
 *
 * Segue o padrão `useSyncExternalStore` já usado no shell para a sidebar
 * (`app-shell.tsx`): fetch no mount, polling de 60 s, revalidação em
 * `window focus` e refresh imediato após decisão (plano §1.4). Um único
 * fetch por sessão é compartilhado entre o badge do shell e a contagem da
 * tela de propostas (plano §2.2).
 *
 * Limite documentado (R-13, plano §1.4): o endpoint existente satura em
 * `limit=100`; com mais de 100 propostas `PENDING` a contagem satura em 100.
 * O isolamento entre workspaces é garantido no backend (`list_filtered` por
 * `principal.workspace_ids`, NFR-MVP-001) — nenhum vazamento é tratado aqui.
 */

/** Intervalo de polling definido no plano §1.4 (60 s). */
const POLL_INTERVAL_MS = 60_000;
/** Limite máximo do endpoint existente (`proposals/router.py`); contagem satura em 100 (R-13). */
const PENDING_LIMIT = 100;

type Listener = () => void;

let snapshot: number | null = null;
const listeners = new Set<Listener>();
let pollTimer: ReturnType<typeof setInterval> | null = null;
let focusListenerActive = false;
let fetchInFlight = false;
let refreshRequested = false;

function emit() {
  for (const listener of listeners) listener();
}

async function fetchPendingCount() {
  // Chamadas sobrepostas (polling + focus + pós-decisão) são enfileiradas
  // para que a revalidação após decisão sempre produza um fetch novo.
  if (fetchInFlight) {
    refreshRequested = true;
    return;
  }
  fetchInFlight = true;
  try {
    const items = await listPendingProposals(PENDING_LIMIT);
    snapshot = items.length;
  } catch {
    // Falha transitória: mantém a última contagem conhecida (sem badge/erro).
  } finally {
    fetchInFlight = false;
    emit();
    if (refreshRequested) {
      refreshRequested = false;
      void fetchPendingCount();
    }
  }
}

function handleWindowFocus() {
  void fetchPendingCount();
}

function start() {
  // Reinicia a contagem a cada início: evita exibir contagem defasada de
  // uma sessão/usuário anterior (ex.: logout → login como outro papel).
  snapshot = null;
  void fetchPendingCount();
  pollTimer = setInterval(fetchPendingCount, POLL_INTERVAL_MS);
  window.addEventListener("focus", handleWindowFocus);
  focusListenerActive = true;
}

function stop() {
  if (pollTimer !== null) clearInterval(pollTimer);
  pollTimer = null;
  if (focusListenerActive) {
    window.removeEventListener("focus", handleWindowFocus);
    focusListenerActive = false;
  }
}

/**
 * Subscreve alterações da contagem; inicia fetch/polling no primeiro
 * subscritor e libera os recursos no último (nenhum fetch ocioso).
 */
export function subscribePendingProposals(listener: Listener): () => void {
  listeners.add(listener);
  if (listeners.size === 1) start();
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) stop();
  };
}

/** Subscribe estático sem efeito (consumidores inativos/gated por papel). */
export const emptyPendingSubscribe = (): (() => void) => () => undefined;

export function getPendingProposalsCount(): number | null {
  return snapshot;
}

/** Snapshot de servidor: sem fetch em SSR/prerender (retorna `null`). */
export function getPendingProposalsServerSnapshot(): number | null {
  return null;
}

/** Re-fetch imediato após aprovar/rejeitar — ponto de decisão (plano §1.4). */
export function refreshPendingCount(): void {
  void fetchPendingCount();
}