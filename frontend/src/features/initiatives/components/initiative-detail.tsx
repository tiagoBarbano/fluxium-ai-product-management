// SDD: REQ-MVP-006, REQ-MVP-007, REQ-MVP-009, REQ-MVP-012, RN-007, RN-001, REQ-P1-008, AC-P1-009
"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { getSession } from "@/features/auth/services/auth-service";
import { canWrite } from "@/lib/authorization";
import { ApiError } from "@/lib/http";
import { useI18n } from "@/components/i18n-provider";
import {
  getInitiative,
  transitionInitiativeStatus,
  type Initiative,
} from "@/features/initiatives/services/initiative-service";
import { getOpportunity, type Opportunity } from "@/features/opportunities/services/opportunity-service";
import { getBusinessPlan, type BusinessPlan } from "@/features/business-plans/services/business-plan-service";
import { getBusinessProblem, type BusinessProblem } from "@/features/business-problems/services/business-problem-service";
import { listEvidence, type Evidence } from "@/features/evidence/services/evidence-service";
import { listHypotheses, type Hypothesis } from "@/features/hypotheses/services/hypothesis-service";
import { listInitiativeAssessments, listInitiativeProposals } from "@/features/readiness/services/readiness-service";
import { listAuditEvents } from "@/features/audit/services/audit-service";
import type { AuditEvent, Proposal, ReadinessAssessment } from "@/types/api";

// Espelho client-side de ALLOWED_TRANSITIONS (backend/app/features/initiatives/domain/entities.py).
const ALLOWED_TRANSITIONS: Record<string, string[]> = {
  DRAFT: ["DISCOVERY"],
  DISCOVERY: ["READY_FOR_PRIORITIZATION"],
  READY_FOR_PRIORITIZATION: ["PRIORITIZED"],
  PRIORITIZED: ["READY_FOR_DELIVERY", "CANCELLED"],
  READY_FOR_DELIVERY: [],
  CANCELLED: [],
};

const FIVE_W_KEYS: Array<{ key: keyof Pick<BusinessPlan, "what" | "why" | "where" | "when" | "who" | "how" | "how_much">; labelKey: string }> = [
  { key: "what", labelKey: "canvas.what" },
  { key: "why", labelKey: "canvas.why" },
  { key: "where", labelKey: "canvas.where" },
  { key: "when", labelKey: "canvas.when" },
  { key: "who", labelKey: "canvas.who" },
  { key: "how", labelKey: "canvas.how" },
  { key: "how_much", labelKey: "canvas.howMuch" },
];

function statusClass(status: string) {
  if (status === "READY_FOR_DELIVERY" || status === "VALIDATED") return "succeeded";
  if (status === "CANCELLED" || status === "INVALIDATED") return "failed";
  if (status === "DRAFT" || status === "OPEN") return "pending";
  return "running";
}

function errorMessage(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return "É necessário entrar para visualizar esta iniciativa.";
  if (error instanceof ApiError && error.status === 403) return "Você não tem permissão para acessar esta iniciativa.";
  if (error instanceof ApiError && error.status === 409) return "A transição foi recusada: a Readiness exige um score mínimo ou a iniciativa mudou de versão. Atualize e tente novamente.";
  return error instanceof Error ? error.message : "Não foi possível concluir a solicitação.";
}

export function InitiativeDetail({ initiativeId }: { initiativeId: string }) {
  const { t } = useI18n();
  const session = getSession();
  const writable = canWrite(session?.roles);
  const [initiative, setInitiative] = useState<Initiative | null>(null);
  const [opportunity, setOpportunity] = useState<Opportunity | null>(null);
  const [plan, setPlan] = useState<BusinessPlan | null>(null);
  const [problem, setProblem] = useState<BusinessProblem | null>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [hypotheses, setHypotheses] = useState<Hypothesis[]>([]);
  const [assessments, setAssessments] = useState<ReadinessAssessment[]>([]);
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    return getInitiative(initiativeId).then((nextInitiative) => {
      setInitiative(nextInitiative);
      return Promise.allSettled([
        getOpportunity(nextInitiative.opportunity_id),
        getBusinessPlan(initiativeId).catch((requestError: unknown) => {
          if (requestError instanceof ApiError && requestError.status === 404) return null;
          throw requestError;
        }),
        nextInitiative.problem_id ? getBusinessProblem(nextInitiative.problem_id) : Promise.resolve(null),
        nextInitiative.problem_id ? listEvidence(nextInitiative.problem_id) : Promise.resolve([]),
        listHypotheses(nextInitiative.opportunity_id),
        listInitiativeAssessments(initiativeId),
        listInitiativeProposals(initiativeId),
        session?.workspaceIds[0]
          ? listAuditEvents({ workspaceId: session.workspaceIds[0], initiativeId })
          : Promise.resolve({ items: [], next_cursor: null }),
      ]).then((results) => {
        const [oppResult, planResult, problemResult, evidenceResult, hypothesesResult, assessmentsResult, proposalsResult, auditResult] = results;
        if (oppResult.status === "fulfilled") setOpportunity(oppResult.value);
        if (planResult.status === "fulfilled") setPlan(planResult.value);
        if (problemResult.status === "fulfilled") setProblem(problemResult.value);
        if (evidenceResult.status === "fulfilled") setEvidence(evidenceResult.value);
        if (hypothesesResult.status === "fulfilled") {
          const linked = nextInitiative.hypothesis_ids ?? [];
          setHypotheses(linked.length ? hypothesesResult.value.filter((item) => linked.includes(item.id)) : hypothesesResult.value);
        }
        if (assessmentsResult.status === "fulfilled") setAssessments(assessmentsResult.value);
        if (proposalsResult.status === "fulfilled") setProposals(proposalsResult.value);
        if (auditResult.status === "fulfilled") setAuditEvents(auditResult.value.items);
      });
    });
  }, [initiativeId, session]);

  useEffect(() => {
    let active = true;
    load()
      .catch((requestError: unknown) => active && setError(errorMessage(requestError)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [load]);

  async function handleTransition(targetStatus: string) {
    if (!initiative) return;
    setBusy(targetStatus);
    setError(null);
    setMessage(null);
    try {
      const saved = await transitionInitiativeStatus(initiativeId, targetStatus, initiative.version);
      setInitiative(saved);
      setMessage(t("initiative.statusChanged", { status: targetStatus }));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(null);
    }
  }

  if (!session)
    return (
      <section className="empty-state">
        <h1>{t("initiative.detail.title")}</h1>
        <p>{t("workspace.signIn")}</p>
        <Link className="primary-button" href="/login">{t("overview.signIn")}</Link>
      </section>
    );
  if (loading)
    return (
      <section className="empty-state">
        <p>{t("initiative.loading")}</p>
      </section>
    );
  if (!initiative)
    return (
      <section className="empty-state">
        <h1>{t("initiative.detail.title")}</h1>
        <p>{error ?? t("initiative.notFound")}</p>
      </section>
    );

  const latestAssessment = assessments[0] ?? null;
  const availableTransitions = ALLOWED_TRANSITIONS[initiative.status] ?? [];
  const filledFiveW = plan ? FIVE_W_KEYS.filter(({ key }) => Boolean(plan[key])).length : 0;

  return (
    <div className="stack-lg">
      <section className="dashboard-intro">
        <div>
          <span className="eyebrow">{t("initiative.detail.eyebrow")}</span>
          <h1>{initiative.title}</h1>
          <p>{initiative.objective}</p>
        </div>
        <div className="topbar-actions">
          <span className={`pill ${statusClass(initiative.status)}`}>{initiative.status}</span>
          <span className="pill pending">{t("initiative.version")}: {initiative.version}</span>
        </div>
      </section>
      <nav className="breadcrumb">
        <Link href={`/workspace/opportunities/${initiative.opportunity_id}`}>{t("initiative.backToOpportunity")}</Link>
      </nav>
      {message && <div className="notice-box" role="status">{message}</div>}
      {error && <div className="error-box" role="alert"><span>{error}</span><button type="button" aria-label={t("workspace.closeModal")} onClick={() => setError(null)}>×</button></div>}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("initiative.actionsEyebrow")}</span>
            <h2>{t("initiative.actionsTitle")}</h2>
          </div>
        </div>
        <div className="topbar-actions" style={{ marginTop: 16, flexWrap: "wrap" }}>
          <Link className="secondary-button" href={`/initiatives/${initiativeId}/canvas`}>{t("initiative.openCanvas")}</Link>
          <Link className="secondary-button" href={`/readiness/${initiativeId}`}>{t("initiative.openReadiness")}</Link>
          <Link className="secondary-button" href={`/initiatives/${initiativeId}/proposals`}>{t("initiative.openProposals")}</Link>
          <Link className="secondary-button" href="/audit">{t("initiative.openAudit")}</Link>
        </div>
        {writable && availableTransitions.length > 0 && (
          <div className="topbar-actions" style={{ marginTop: 14, flexWrap: "wrap" }}>
            {availableTransitions.map((target) => (
              <button
                key={target}
                className="primary-button compact"
                type="button"
                disabled={busy !== null}
                onClick={() => handleTransition(target)}
              >
                {busy === target ? t("workspace.saving") : t("initiative.transitionTo", { status: target })}
              </button>
            ))}
            {availableTransitions.includes("READY_FOR_DELIVERY") && (
              <span className="muted">{t("initiative.readinessGateNote")}</span>
            )}
          </div>
        )}
        {availableTransitions.length === 0 && (
          <p className="muted" style={{ marginTop: 14 }}>{t("initiative.terminalState")}</p>
        )}
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("initiative.scopeEyebrow")}</span>
            <h2>{t("initiative.scopeTitle")}</h2>
          </div>
        </div>
        <dl className="job-meta" style={{ marginTop: 16 }}>
          <div>
            <dt>{t("initiative.objective")}</dt>
            <dd>{initiative.objective}</dd>
          </div>
          <div>
            <dt>{t("initiative.scope")}</dt>
            <dd>{initiative.scope}</dd>
          </div>
          <div>
            <dt>{t("initiative.outOfScope")}</dt>
            <dd>{initiative.out_of_scope ?? t("overview.noBusinessAnswer")}</dd>
          </div>
          <div>
            <dt>{t("initiative.confidence")}</dt>
            <dd>
              {t("initiative.deliveryConfidence")}: {initiative.delivery_confidence ?? "—"} ·{" "}
              {t("initiative.outcomeConfidence")}: {initiative.outcome_confidence ?? "—"}
            </dd>
          </div>
        </dl>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("opportunity.problems.eyebrow")}</span>
            <h2>{t("initiative.problemTitle")}</h2>
          </div>
          {opportunity && (
            <Link className="text-link" href={`/workspace/opportunities/${opportunity.id}`}>{t("initiative.openOpportunity")}</Link>
          )}
        </div>
        {problem ? (
          <div className="context-record-list">
            <div className="context-record">
              <strong>{problem.description}</strong>
              <span>{t("opportunity.problems.audience")}: {problem.audience}</span>
              <span>{t("opportunity.problems.impact")}: {problem.reported_impact}</span>
              <small>{problem.status}</small>
            </div>
            {evidence.length ? evidence
              .filter((item) => (initiative.evidence_ids ?? []).length === 0 || (initiative.evidence_ids ?? []).includes(item.id))
              .map((item) => (
                <div className="context-record" key={item.id}>
                  <strong>{item.type}</strong>
                  <span>{item.description}</span>
                  <small>{item.source ?? item.origin}</small>
                </div>
              )) : (
              <p className="muted">{t("initiative.noEvidence")}</p>
            )}
          </div>
        ) : (
          <p className="empty-state compact-empty">{t("initiative.noProblem")}</p>
        )}
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("opportunity.hypotheses.eyebrow")}</span>
            <h2>{t("initiative.hypothesesTitle")}</h2>
          </div>
        </div>
        {hypotheses.length ? (
          <div className="context-record-list">
            {hypotheses.map((hypothesis) => (
              <div className="context-record" key={hypothesis.id}>
                <strong>{hypothesis.statement}</strong>
                <span>{t("opportunity.hypotheses.expectedOutcome")}: {hypothesis.expected_outcome}</span>
                <small>{hypothesis.status} · {Math.round(hypothesis.confidence * 100)}%</small>
              </div>
            ))}
          </div>
        ) : (
          <p className="empty-state compact-empty">{t("initiative.noHypotheses")}</p>
        )}
      </section>

      {/* SDD: REQ-P1-008, AC-P1-009 (F5 — visão expandida do Business Plan na
          Detail; plano §1.5): conteúdo integral (rationale + cada campo 5W2H
          com seu texto, incluindo recursos e valores do how_much); versão,
          link e fluxo de edição no Canvas permanecem inalterados. */}
      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("canvas.planEyebrow")}</span>
            <h2>{t("initiative.planExpandedTitle")}</h2>
          </div>
          <Link className="text-link" href={`/initiatives/${initiativeId}/canvas`}>{t("initiative.openCanvas")}</Link>
        </div>
        {plan ? (
          <>
            <p style={{ marginTop: 14 }}>{plan.rationale}</p>
            <p className="muted">
              {t("initiative.fiveWFilled", { filled: filledFiveW, total: FIVE_W_KEYS.length })} · {t("canvas.version")}: {plan.version}
            </p>
            <div className="context-record-list">
              {FIVE_W_KEYS.map(({ key, labelKey }) => (
                <div className="context-record" key={key}>
                  <strong>{t(labelKey)}</strong>
                  <span>{plan[key] ?? t("discovery.noValue")}</span>
                </div>
              ))}
            </div>
          </>
        ) : (
          <p className="empty-state compact-empty">{t("initiative.noPlan")}</p>
        )}
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("initiative.readinessEyebrow")}</span>
            <h2>{t("initiative.readinessTitle")}</h2>
          </div>
          <Link className="text-link" href={`/readiness/${initiativeId}`}>{t("initiative.openReadiness")}</Link>
        </div>
        {latestAssessment ? (
          <>
            <div className="result-header" style={{ marginTop: 16 }}>
              <div className="score-lockup">
                <strong>{latestAssessment.score}</strong>
                <span>/ 100</span>
              </div>
              <span className="model-tag">{latestAssessment.provider} · {latestAssessment.model}</span>
            </div>
            <p className="muted" style={{ marginTop: 10 }}>
              {t("initiative.assessmentsCount", { count: assessments.length })} ·{" "}
              {t("initiative.readinessScore")}: {initiative.readiness_score ?? "—"}
            </p>
            <div className="dimension-list" style={{ marginTop: 16 }}>
              {latestAssessment.dimensions.map((dimension) => (
                <div className="dimension-row" key={dimension.name}>
                  <div className="dimension-name">
                    <span>{dimension.name}</span>
                    <strong>{dimension.score}</strong>
                  </div>
                  <p>{dimension.justification}</p>
                </div>
              ))}
            </div>
          </>
        ) : (
          <p className="empty-state compact-empty">{t("initiative.noAssessment")}</p>
        )}
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("initiative.historyEyebrow")}</span>
            <h2>{t("initiative.historyTitle")}</h2>
          </div>
        </div>
        {proposals.length ? (
          <div className="context-record-list">
            {proposals.map((proposal) => (
              <div className="context-record" key={proposal.id}>
                <strong>{proposal.status}</strong>
                <span>{proposal.business_document.title}</span>
                <small>
                  {proposal.decided_by ? t("initiative.decidedBy", { actor: proposal.decided_by }) : t("initiative.pendingDecision")}
                </small>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted">{t("initiative.noProposals")}</p>
        )}
        {auditEvents.length ? (
          <div className="table-wrap" style={{ marginTop: 18 }}>
            <table>
              <thead>
                <tr>
                  <th>{t("audit.action")}</th>
                  <th>{t("audit.actor")}</th>
                  <th>{t("audit.when")}</th>
                </tr>
              </thead>
              <tbody>
                {auditEvents.map((event) => (
                  <tr key={event.event_id}>
                    <td><strong>{event.action}</strong><small>{event.resource}</small></td>
                    <td>{event.actor}</td>
                    <td>{new Date(event.created_at).toLocaleString("pt-BR")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">{t("initiative.noAuditEvents")}</p>
        )}
      </section>
    </div>
  );
}