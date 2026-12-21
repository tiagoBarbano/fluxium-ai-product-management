// SDD: REQ-MVP-004, REQ-MVP-010, RN-001
"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { getSession } from "@/features/auth/services/auth-service";
import { canWrite } from "@/lib/authorization";
import { ApiError } from "@/lib/http";
import { useI18n } from "@/components/i18n-provider";
import { getOpportunity, type Opportunity } from "@/features/opportunities/services/opportunity-service";
import {
  addDiscoveryMessage,
  completeDiscoverySession,
  getDiscoverySession,
  listDiscoverySessions,
  startDiscoverySession,
  updateDiscoveryContext,
  type DiscoveryContext,
  type DiscoverySession,
} from "@/features/discovery/services/discovery-service";

const CONTEXT_FIELDS: Array<{ key: keyof DiscoveryContext; labelKey: string }> = [
  { key: "affected_audience", labelKey: "discovery.context.affectedAudience" },
  { key: "observed_problem", labelKey: "discovery.context.observedProblem" },
  { key: "occurrence", labelKey: "discovery.context.occurrence" },
  { key: "reported_impact", labelKey: "discovery.context.reportedImpact" },
  { key: "mentioned_evidence", labelKey: "discovery.context.mentionedEvidence" },
  { key: "expected_outcome", labelKey: "discovery.context.expectedOutcome" },
  { key: "measurement", labelKey: "discovery.context.measurement" },
  { key: "open_questions", labelKey: "discovery.context.openQuestions" },
];

function roleLabel(role: string, t: (key: string) => string) {
  if (role === "USER") return t("discovery.role.user");
  if (role === "ASSISTANT") return t("discovery.role.assistant");
  if (role === "SYSTEM") return t("discovery.role.system");
  return role;
}

function statusClass(status: string) {
  if (status === "ACTIVE") return "running";
  if (status === "COMPLETED") return "succeeded";
  if (status === "FAILED") return "failed";
  return "pending";
}

function errorMessage(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return "É necessário entrar para usar a Discovery.";
  if (error instanceof ApiError && error.status === 403) return "Você não tem permissão para operar esta Discovery.";
  return error instanceof Error ? error.message : "Não foi possível concluir a solicitação.";
}

export function DiscoverySessionPanel({ opportunityId }: { opportunityId: string }) {
  const { t } = useI18n();
  const session = getSession();
  const writable = canWrite(session?.roles);
  const [opportunity, setOpportunity] = useState<Opportunity | null>(null);
  const [discovery, setDiscovery] = useState<DiscoverySession | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [draft, setDraft] = useState<DiscoveryContext | null>(null);
  const [messageDraft, setMessageDraft] = useState("");

  const load = useCallback(() => {
    return Promise.all([
      getOpportunity(opportunityId),
      listDiscoverySessions(opportunityId),
    ]).then(([nextOpportunity, sessions]) => {
      setOpportunity(nextOpportunity);
      const activeSession = sessions.find((item) => item.status === "ACTIVE") ?? null;
      const target = activeSession ?? sessions[0] ?? null;
      if (target) {
        return getDiscoverySession(target.id).then((full) => {
          setDiscovery(full);
          setDraft(full.context);
        });
      }
      setDiscovery(null);
      setDraft(null);
      return undefined;
    });
  }, [opportunityId]);

  useEffect(() => {
    let active = true;
    load()
      .catch((requestError: unknown) => active && setError(errorMessage(requestError)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [load]);

  async function runAction(key: string, action: () => Promise<unknown>, successMessage?: string) {
    setBusy(key);
    setError(null);
    setMessage(null);
    try {
      await action();
      await load();
      if (successMessage) setMessage(successMessage);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(null);
    }
  }

  async function handleStart() {
    await runAction("start", () => startDiscoverySession(opportunityId), t("discovery.started"));
  }

  async function handleSendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!discovery || !messageDraft.trim()) return;
    const content = messageDraft;
    await runAction("message", async () => {
      await addDiscoveryMessage(discovery.id, content);
    });
    if (!error) setMessageDraft("");
  }

  async function handleSaveContext(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!discovery || !draft) return;
    await runAction("context", () => updateDiscoveryContext(discovery.id, { ...draft, expected_version: discovery.version }), t("discovery.contextSaved"));
  }

  async function handleComplete() {
    if (!discovery) return;
    if (!window.confirm(t("discovery.completeConfirm"))) return;
    await runAction("complete", () => completeDiscoverySession(discovery.id), t("discovery.completed"));
  }

  if (!session)
    return (
      <section className="empty-state">
        <h1>{t("discovery.title")}</h1>
        <p>{t("workspace.signIn")}</p>
        <Link className="primary-button" href="/login">{t("overview.signIn")}</Link>
      </section>
    );
  if (loading)
    return <section className="empty-state"><p>{t("discovery.loading")}</p></section>;

  const isActive = discovery?.status === "ACTIVE";
  const canStart = writable && opportunity?.status === "NEW" && !discovery;
  const contextDirty = draft !== null && discovery !== null && CONTEXT_FIELDS.some(({ key }) => (draft[key] ?? "") !== (discovery.context[key] ?? ""));

  return (
    <div className="stack-lg">
      <section className="dashboard-intro">
        <div>
          <span className="eyebrow">{t("discovery.eyebrow")}</span>
          <h1>{opportunity?.title ?? t("discovery.title")}</h1>
          <p>{t("discovery.description")}</p>
        </div>
        {discovery && (
          <div className="topbar-actions">
            <span className={`pill ${statusClass(discovery.status)}`}>{discovery.status}</span>
            {discovery.mode === "MANUAL" && <span className="pill pending">{t("discovery.manualMode")}</span>}
          </div>
        )}
      </section>
      <nav className="breadcrumb">
        <Link href={`/workspace/opportunities/${opportunityId}`}>{t("discovery.backToOpportunity")}</Link>
      </nav>
      {message && <div className="notice-box" role="status">{message}</div>}
      {error && <div className="error-box" role="alert"><span>{error}</span><button type="button" aria-label={t("workspace.closeModal")} onClick={() => setError(null)}>×</button></div>}

      {!discovery ? (
        <section className="panel">
          <div className="section-heading">
            <div>
              <span className="eyebrow">{t("discovery.eyebrow")}</span>
              <h2>{t("discovery.emptyTitle")}</h2>
            </div>
          </div>
          <p className="muted">{t("discovery.empty")}</p>
          {canStart && (
            <button className="primary-button compact" type="button" disabled={busy !== null} onClick={handleStart}>
              {busy === "start" ? t("workspace.saving") : t("discovery.start")}
            </button>
          )}
        </section>
      ) : (
        <div className="review-grid">
          <section className="panel request-panel">
            <div className="section-heading">
              <div>
                <span className="eyebrow">{t("discovery.conversationEyebrow")}</span>
                <h2>{t("discovery.conversationTitle")}</h2>
              </div>
            </div>
            <div className="context-record-list">
              {discovery.messages.length ? discovery.messages.map((item) => (
                <div className="context-record" key={item.id}>
                  <strong>{roleLabel(item.role, t)}</strong>
                  <span>{item.content}</span>
                  <small>{new Date(item.created_at).toLocaleString("pt-BR")}</small>
                </div>
              )) : (
                <p className="empty-state compact-empty">{t("discovery.noMessages")}</p>
              )}
            </div>
            {isActive && writable && (
              <form onSubmit={handleSendMessage}>
                <label>
                  {t("discovery.messageLabel")}
                  <textarea required rows={3} maxLength={4000} value={messageDraft} onChange={(event) => setMessageDraft(event.target.value)} />
                </label>
                <button className="primary-button compact" type="submit" disabled={busy !== null}>
                  {busy === "message" ? t("workspace.saving") : t("discovery.send")}
                </button>
              </form>
            )}
          </section>

          <section className="panel">
            <div className="section-heading">
              <div>
                <span className="eyebrow">{t("discovery.contextEyebrow")}</span>
                <h2>{t("discovery.contextTitle")}</h2>
              </div>
              {contextDirty && <span className="pill pending">{t("discovery.unsavedChanges")}</span>}
            </div>
            {draft && isActive && writable ? (
              <form className="creation-form" onSubmit={handleSaveContext}>
                {CONTEXT_FIELDS.map(({ key, labelKey }) => (
                  <label key={key}>
                    {t(labelKey)}
                    <textarea rows={2} maxLength={2000} value={draft[key] ?? ""} onChange={(event) => setDraft({ ...draft, [key]: event.target.value || null })} />
                  </label>
                ))}
                <button className="primary-button compact" type="submit" disabled={busy !== null || !contextDirty}>
                  {busy === "context" ? t("workspace.saving") : t("discovery.saveContext")}
                </button>
              </form>
            ) : (
              <div className="dimension-list">
                {CONTEXT_FIELDS.map(({ key, labelKey }) => {
                  const value = discovery.context[key];
                  return (
                    <div className="dimension-row" key={key}>
                      <div className="dimension-name">
                        <span>{t(labelKey)}</span>
                        <span className={`pill ${value ? "succeeded" : "pending"}`}>{value ? t("discovery.confirmed") : t("discovery.gap")}</span>
                      </div>
                      <p>{value ?? t("discovery.noValue")}</p>
                    </div>
                  );
                })}
              </div>
            )}
            {isActive && writable && (
              <button className="secondary-button" type="button" disabled={busy !== null} onClick={handleComplete} style={{ marginTop: 18 }}>
                {busy === "complete" ? t("workspace.saving") : t("discovery.complete")}
              </button>
            )}
          </section>
        </div>
      )}
    </div>
  );
}