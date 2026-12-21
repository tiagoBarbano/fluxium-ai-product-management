// SDD: REQ-MVP-003, REQ-MVP-004, REQ-MVP-005, RN-007
"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { getSession } from "@/features/auth/services/auth-service";
import { canWrite } from "@/lib/authorization";
import { ApiError } from "@/lib/http";
import { useI18n } from "@/components/i18n-provider";
import {
  getOpportunity,
  type Opportunity,
} from "@/features/opportunities/services/opportunity-service";
import {
  listDiscoverySessions,
  startDiscoverySession,
  type DiscoverySession,
} from "@/features/discovery/services/discovery-service";
import {
  createBusinessProblem,
  listBusinessProblems,
  type BusinessProblem,
} from "@/features/business-problems/services/business-problem-service";
import {
  createEvidence,
  listEvidence,
  type Evidence,
} from "@/features/evidence/services/evidence-service";
import {
  createHypothesis,
  listHypotheses,
  type Hypothesis,
} from "@/features/hypotheses/services/hypothesis-service";

const EVIDENCE_TYPE_LABELS: Record<Evidence["type"], string> = {
  INTERVIEW: "Entrevista",
  ANALYTICS: "Analytics",
  SUPPORT: "Suporte",
  RESEARCH: "Pesquisa",
  DOCUMENT: "Documento",
  EXPERIMENT: "Experimento",
  OPERATIONAL_DATA: "Dados operacionais",
  CUSTOMER_FEEDBACK: "Feedback de cliente",
};
const CONTEXT_FIELD_KEYS = [
  "affected_audience",
  "observed_problem",
  "occurrence",
  "reported_impact",
  "mentioned_evidence",
  "expected_outcome",
  "measurement",
  "open_questions",
] as const;

type ProblemForm = { description: string; audience: string; reported_impact: string; estimated_impact: string };
type EvidenceForm = { type: Evidence["type"]; description: string; source: string; reference: string };
type HypothesisForm = { statement: string; expected_behavior: string; expected_outcome: string; confidence: string };

const emptyProblem: ProblemForm = { description: "", audience: "", reported_impact: "", estimated_impact: "" };
const emptyEvidence: EvidenceForm = { type: "INTERVIEW", description: "", source: "", reference: "" };
const emptyHypothesis: HypothesisForm = { statement: "", expected_behavior: "", expected_outcome: "", confidence: "0.5" };

function errorMessage(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return "É necessário entrar para visualizar esta oportunidade.";
  if (error instanceof ApiError && error.status === 403) return "Você não tem permissão para acessar esta oportunidade.";
  return error instanceof Error ? error.message : "Não foi possível concluir a solicitação.";
}

export function OpportunityDetail({ opportunityId }: { opportunityId: string }) {
  const { t } = useI18n();
  const session = getSession();
  const writable = canWrite(session?.roles);
  const [opportunity, setOpportunity] = useState<Opportunity | null>(null);
  const [sessions, setSessions] = useState<DiscoverySession[]>([]);
  const [problems, setProblems] = useState<BusinessProblem[]>([]);
  const [hypotheses, setHypotheses] = useState<Hypothesis[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [problemForm, setProblemForm] = useState(emptyProblem);
  const [expandedProblemId, setExpandedProblemId] = useState<string | null>(null);
  const [evidenceByProblem, setEvidenceByProblem] = useState<Record<string, Evidence[]>>({});
  const [evidenceForm, setEvidenceForm] = useState(emptyEvidence);
  const [hypothesisForm, setHypothesisForm] = useState(emptyHypothesis);

  const loadAll = useCallback(() => {
    return Promise.all([
      getOpportunity(opportunityId),
      listDiscoverySessions(opportunityId),
      listBusinessProblems(opportunityId),
      listHypotheses(opportunityId),
    ]).then(([nextOpportunity, nextSessions, nextProblems, nextHypotheses]) => {
      setOpportunity(nextOpportunity);
      setSessions(nextSessions);
      setProblems(nextProblems);
      setHypotheses(nextHypotheses);
    });
  }, [opportunityId]);

  useEffect(() => {
    let active = true;
    loadAll()
      .catch((requestError: unknown) => active && setError(errorMessage(requestError)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [loadAll]);

  async function runAction(key: string, action: () => Promise<unknown>, successMessage: string) {
    setBusy(key);
    setError(null);
    setMessage(null);
    try {
      await action();
      await loadAll();
      setMessage(successMessage);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(null);
    }
  }

  async function handleStartDiscovery() {
    if (!opportunity) return;
    await runAction(
      "discovery",
      () => startDiscoverySession(opportunity.id),
      t("opportunity.discoveryStarted"),
    );
  }

  async function handleCreateProblem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!opportunity) return;
    await runAction(
      "problem",
      () => createBusinessProblem(opportunity.id, {
        description: problemForm.description,
        audience: problemForm.audience,
        reported_impact: problemForm.reported_impact,
        estimated_impact: problemForm.estimated_impact || undefined,
      }),
      t("opportunity.problemCreated"),
    );
    if (!error) setProblemForm(emptyProblem);
  }

  async function toggleProblem(problemId: string) {
    if (expandedProblemId === problemId) {
      setExpandedProblemId(null);
      return;
    }
    setExpandedProblemId(problemId);
    setEvidenceForm(emptyEvidence);
    if (!evidenceByProblem[problemId]) {
      try {
        const items = await listEvidence(problemId);
        setEvidenceByProblem((current) => ({ ...current, [problemId]: items }));
      } catch (requestError) {
        setError(errorMessage(requestError));
      }
    }
  }

  async function handleCreateEvidence(event: FormEvent<HTMLFormElement>, problemId: string) {
    event.preventDefault();
    await runAction(
      `evidence-${problemId}`,
      () => createEvidence(problemId, {
        type: evidenceForm.type,
        origin: "MANUAL",
        description: evidenceForm.description,
        source: evidenceForm.source || undefined,
        reference: evidenceForm.reference || undefined,
      }),
      t("opportunity.evidenceCreated"),
    );
    if (!error) {
      setEvidenceForm(emptyEvidence);
      const items = await listEvidence(problemId).catch(() => null);
      if (items) setEvidenceByProblem((current) => ({ ...current, [problemId]: items }));
    }
  }

  async function handleCreateHypothesis(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!opportunity) return;
    const confidence = Number(hypothesisForm.confidence);
    await runAction(
      "hypothesis",
      () => createHypothesis(opportunity.id, {
        statement: hypothesisForm.statement,
        expected_behavior: hypothesisForm.expected_behavior,
        expected_outcome: hypothesisForm.expected_outcome,
        confidence: Number.isFinite(confidence) ? Math.min(1, Math.max(0, confidence)) : 0.5,
      }),
      t("opportunity.hypothesisCreated"),
    );
    if (!error) setHypothesisForm(emptyHypothesis);
  }

  if (!session)
    return (
      <section className="empty-state">
        <h1>{t("opportunity.detail.title")}</h1>
        <p>{t("workspace.signIn")}</p>
        <Link className="primary-button" href="/login">{t("overview.signIn")}</Link>
      </section>
    );
  if (loading)
    return (
      <section className="empty-state">
        <p>{t("opportunity.loading")}</p>
      </section>
    );
  if (!opportunity)
    return (
      <section className="empty-state">
        <h1>{t("opportunity.detail.title")}</h1>
        <p>{error ?? t("opportunity.notFound")}</p>
      </section>
    );

  const activeSession = sessions.find((item) => item.status === "ACTIVE") ?? null;
  const latestSession = activeSession ?? sessions[0] ?? null;
  const filledContextFields = latestSession
    ? CONTEXT_FIELD_KEYS.filter((key) => Boolean(latestSession.context[key])).length
    : 0;
  const canStartDiscovery = writable && opportunity.status === "NEW" && !activeSession;

  return (
    <div className="stack-lg">
      <section className="dashboard-intro">
        <div>
          <span className="eyebrow">{t("opportunity.detail.eyebrow")}</span>
          <h1>{opportunity.title}</h1>
          <p>{opportunity.description}</p>
        </div>
        <span className={`pill ${opportunity.status === "NEW" ? "pending" : opportunity.status === "DISCOVERY" ? "running" : "succeeded"}`}>
          {opportunity.status}
        </span>
      </section>
      {message && <div className="notice-box" role="status">{message}</div>}
      {error && <div className="error-box" role="alert"><span>{error}</span><button type="button" aria-label={t("workspace.closeModal")} onClick={() => setError(null)}>×</button></div>}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("opportunity.discovery.eyebrow")}</span>
            <h2>{t("opportunity.discovery.title")}</h2>
          </div>
          {latestSession && (
            <Link className="primary-button compact" href={`/workspace/opportunities/${opportunity.id}/discovery`}>
              {t("opportunity.openDiscovery")}
            </Link>
          )}
        </div>
        {sessions.length === 0 ? (
          <div className="empty-state compact-empty">
            <p>{t("opportunity.discovery.empty")}</p>
            {canStartDiscovery && (
              <button className="primary-button compact" type="button" disabled={busy !== null} onClick={handleStartDiscovery}>
                {busy === "discovery" ? t("workspace.saving") : t("opportunity.startDiscovery")}
              </button>
            )}
          </div>
        ) : (
          <>
            <div className="context-record-list">
              {sessions.map((item) => (
                <div className="context-record" key={item.id}>
                  <strong>{item.status}</strong>
                  <span>{item.mode === "MANUAL" ? t("discovery.manualMode") : item.mode}</span>
                  <small>{new Date(item.created_at).toLocaleString("pt-BR")}</small>
                </div>
              ))}
            </div>
            {latestSession && (
              <div className="progress-panel panel">
                <div className="dimension-name">
                  <span>{t("opportunity.discovery.progress")}</span>
                  <strong>{filledContextFields}/{CONTEXT_FIELD_KEYS.length}</strong>
                </div>
                <div className="progress-track"><span className="progress-fill" style={{ width: `${(filledContextFields / CONTEXT_FIELD_KEYS.length) * 100}%` }} /></div>
                {latestSession.context.open_questions && (
                  <p className="muted">{t("opportunity.discovery.openQuestions")}: {latestSession.context.open_questions}</p>
                )}
              </div>
            )}
          </>
        )}
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("opportunity.problems.eyebrow")}</span>
            <h2>{t("opportunity.problems.title")}</h2>
          </div>
        </div>
        {writable && (
          <form className="creation-form" onSubmit={handleCreateProblem}>
            <label>
              {t("opportunity.problems.description")}
              <textarea required rows={2} maxLength={5000} value={problemForm.description} onChange={(event) => setProblemForm({ ...problemForm, description: event.target.value })} />
            </label>
            <label>
              {t("opportunity.problems.audience")}
              <textarea required rows={2} maxLength={2000} value={problemForm.audience} onChange={(event) => setProblemForm({ ...problemForm, audience: event.target.value })} />
            </label>
            <label>
              {t("opportunity.problems.impact")}
              <textarea required rows={2} maxLength={2000} value={problemForm.reported_impact} onChange={(event) => setProblemForm({ ...problemForm, reported_impact: event.target.value })} />
            </label>
            <label>
              {t("opportunity.problems.estimatedImpact")}
              <input maxLength={2000} value={problemForm.estimated_impact} onChange={(event) => setProblemForm({ ...problemForm, estimated_impact: event.target.value })} />
            </label>
            <button className="primary-button compact" type="submit" disabled={busy !== null}>
              {busy === "problem" ? t("workspace.saving") : t("opportunity.problems.create")}
            </button>
          </form>
        )}
        <div className="context-record-list">
          {problems.length ? problems.map((problem) => (
            <div className="context-record" key={problem.id}>
              <strong>{problem.description}</strong>
              <span>{t("opportunity.problems.audience")}: {problem.audience}</span>
              <span>{t("opportunity.problems.impact")}: {problem.reported_impact}</span>
              <small>{problem.status}</small>
              {writable && (
                <button className="text-link" type="button" onClick={() => toggleProblem(problem.id)}>
                  {expandedProblemId === problem.id ? t("opportunity.problems.hideEvidence") : t("opportunity.problems.showEvidence")}
                </button>
              )}
              {expandedProblemId === problem.id && (
                <div className="okr-form-section">
                  <h3>{t("opportunity.evidence.title")}</h3>
                  {(evidenceByProblem[problem.id] ?? []).length ? (
                    <div className="context-record-list">
                      {(evidenceByProblem[problem.id] ?? []).map((item) => (
                        <div className="context-record" key={item.id}>
                          <strong>{EVIDENCE_TYPE_LABELS[item.type]}</strong>
                          <span>{item.description}</span>
                          <small>{item.source ?? item.origin}</small>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="muted">{t("opportunity.evidence.empty")}</p>
                  )}
                  {writable && (
                    <form className="creation-form" onSubmit={(event) => handleCreateEvidence(event, problem.id)}>
                      <label>
                        {t("opportunity.evidence.type")}
                        <select value={evidenceForm.type} onChange={(event) => setEvidenceForm({ ...evidenceForm, type: event.target.value as Evidence["type"] })}>
                          {Object.entries(EVIDENCE_TYPE_LABELS).map(([value, label]) => (
                            <option key={value} value={value}>{label}</option>
                          ))}
                        </select>
                      </label>
                      <label>
                        {t("opportunity.evidence.description")}
                        <textarea required rows={2} value={evidenceForm.description} onChange={(event) => setEvidenceForm({ ...evidenceForm, description: event.target.value })} />
                      </label>
                      <label>
                        {t("opportunity.evidence.source")}
                        <input value={evidenceForm.source} onChange={(event) => setEvidenceForm({ ...evidenceForm, source: event.target.value })} />
                      </label>
                      <label>
                        {t("opportunity.evidence.reference")}
                        <input value={evidenceForm.reference} onChange={(event) => setEvidenceForm({ ...evidenceForm, reference: event.target.value })} />
                      </label>
                      <button className="primary-button compact" type="submit" disabled={busy !== null}>
                        {busy === `evidence-${problem.id}` ? t("workspace.saving") : t("opportunity.evidence.create")}
                      </button>
                    </form>
                  )}
                </div>
              )}
            </div>
          )) : (
            <p className="empty-state compact-empty">{t("opportunity.problems.empty")}</p>
          )}
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("opportunity.hypotheses.eyebrow")}</span>
            <h2>{t("opportunity.hypotheses.title")}</h2>
          </div>
        </div>
        {writable && (
          <form className="creation-form" onSubmit={handleCreateHypothesis}>
            <label>
              {t("opportunity.hypotheses.statement")}
              <textarea required rows={2} value={hypothesisForm.statement} onChange={(event) => setHypothesisForm({ ...hypothesisForm, statement: event.target.value })} />
            </label>
            <label>
              {t("opportunity.hypotheses.expectedBehavior")}
              <textarea required rows={2} value={hypothesisForm.expected_behavior} onChange={(event) => setHypothesisForm({ ...hypothesisForm, expected_behavior: event.target.value })} />
            </label>
            <label>
              {t("opportunity.hypotheses.expectedOutcome")}
              <textarea required rows={2} value={hypothesisForm.expected_outcome} onChange={(event) => setHypothesisForm({ ...hypothesisForm, expected_outcome: event.target.value })} />
            </label>
            <label>
              {t("opportunity.hypotheses.confidence")}
              <input type="number" min={0} max={1} step={0.1} required value={hypothesisForm.confidence} onChange={(event) => setHypothesisForm({ ...hypothesisForm, confidence: event.target.value })} />
            </label>
            <button className="primary-button compact" type="submit" disabled={busy !== null}>
              {busy === "hypothesis" ? t("workspace.saving") : t("opportunity.hypotheses.create")}
            </button>
          </form>
        )}
        <div className="context-record-list">
          {hypotheses.length ? hypotheses.map((hypothesis) => (
            <div className="context-record" key={hypothesis.id}>
              <strong>{hypothesis.statement}</strong>
              <span>{t("opportunity.hypotheses.expectedOutcome")}: {hypothesis.expected_outcome}</span>
              <small>{hypothesis.status} · {t("opportunity.hypotheses.confidence")} {Math.round(hypothesis.confidence * 100)}%</small>
            </div>
          )) : (
            <p className="empty-state compact-empty">{t("opportunity.hypotheses.empty")}</p>
          )}
        </div>
      </section>
    </div>
  );
}