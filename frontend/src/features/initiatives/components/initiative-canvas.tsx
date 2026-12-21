// SDD: REQ-MVP-006, REQ-MVP-011, REQ-MVP-012, RN-007
"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { getSession } from "@/features/auth/services/auth-service";
import { canWrite } from "@/lib/authorization";
import { ApiError } from "@/lib/http";
import { useI18n } from "@/components/i18n-provider";
import { getInitiative, updateInitiative, type Initiative } from "@/features/initiatives/services/initiative-service";
import {
  getBusinessPlan,
  updateBusinessPlan,
  type BusinessPlan,
} from "@/features/business-plans/services/business-plan-service";
import { listObjectives, type Objective } from "@/features/okrs/services/okr-service";

const FIVE_W_FIELDS: Array<{ key: "what" | "why" | "where" | "when" | "who" | "how" | "how_much"; labelKey: string }> = [
  { key: "what", labelKey: "canvas.what" },
  { key: "why", labelKey: "canvas.why" },
  { key: "where", labelKey: "canvas.where" },
  { key: "when", labelKey: "canvas.when" },
  { key: "who", labelKey: "canvas.who" },
  { key: "how", labelKey: "canvas.how" },
  { key: "how_much", labelKey: "canvas.howMuch" },
];

type PlanDraft = {
  rationale: string;
  what: string;
  why: string;
  where: string;
  when: string;
  who: string;
  how: string;
  how_much: string;
  metrics: string[];
  risks: string[];
};

const emptyPlanDraft: PlanDraft = {
  rationale: "",
  what: "",
  why: "",
  where: "",
  when: "",
  who: "",
  how: "",
  how_much: "",
  metrics: [],
  risks: [],
};

function draftFromPlan(plan: BusinessPlan): PlanDraft {
  return {
    rationale: plan.rationale,
    what: plan.what ?? "",
    why: plan.why ?? "",
    where: plan.where ?? "",
    when: plan.when ?? "",
    who: plan.who ?? "",
    how: plan.how ?? "",
    how_much: plan.how_much ?? "",
    metrics: [...plan.metrics],
    risks: [...plan.risks],
  };
}

function planIsDirty(draft: PlanDraft, plan: BusinessPlan | null) {
  if (!plan) return JSON.stringify(draft) !== JSON.stringify(emptyPlanDraft);
  return JSON.stringify(draft) !== JSON.stringify(draftFromPlan(plan));
}

function errorMessage(error: unknown) {
  if (error instanceof ApiError && error.status === 401) return "É necessário entrar para editar o Business Plan.";
  if (error instanceof ApiError && error.status === 403) return "Você não tem permissão para editar o Business Plan.";
  if (error instanceof ApiError && error.status === 409) return "O Business Plan mudou desde a última leitura. Recarregue a página antes de salvar.";
  return error instanceof Error ? error.message : "Não foi possível concluir a solicitação.";
}

export function InitiativeCanvas({ initiativeId }: { initiativeId: string }) {
  const { t } = useI18n();
  const session = getSession();
  const writable = canWrite(session?.roles);
  const [initiative, setInitiative] = useState<Initiative | null>(null);
  const [plan, setPlan] = useState<BusinessPlan | null>(null);
  const [objectives, setObjectives] = useState<Objective[]>([]);
  const [draft, setDraft] = useState<PlanDraft>(emptyPlanDraft);
  const [selectedObjectiveIds, setSelectedObjectiveIds] = useState<string[]>([]);
  const [showFiveW, setShowFiveW] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    return getInitiative(initiativeId).then((nextInitiative) => {
      setInitiative(nextInitiative);
      setSelectedObjectiveIds(nextInitiative.objective_ids ?? []);
      return Promise.all([
        getBusinessPlan(initiativeId).catch((requestError: unknown) => {
          if (requestError instanceof ApiError && requestError.status === 404) return null;
          throw requestError;
        }),
        listObjectives(nextInitiative.workspace_id),
      ]).then(([nextPlan, objectiveResult]) => {
        setPlan(nextPlan);
        if (nextPlan) setDraft(draftFromPlan(nextPlan));
        setObjectives(objectiveResult.filter((objective) => objective.product_id === nextInitiative.product_id));
      });
    });
  }, [initiativeId]);

  useEffect(() => {
    let active = true;
    load()
      .catch((requestError: unknown) => active && setError(errorMessage(requestError)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [load]);

  async function handleSavePlan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!plan && !draft.rationale.trim()) {
      setError(t("canvas.rationaleRequired"));
      return;
    }
    setBusy("plan");
    setError(null);
    setMessage(null);
    try {
      const payload: Parameters<typeof updateBusinessPlan>[1] = {
        expected_version: plan?.version ?? 0,
        metrics: draft.metrics.filter((item) => item.trim()),
        risks: draft.risks.filter((item) => item.trim()),
      };
      for (const field of ["rationale", ...FIVE_W_FIELDS.map(({ key }) => key)] as const) {
        const value = draft[field].trim();
        if (value) payload[field] = value;
      }
      const saved = await updateBusinessPlan(initiativeId, payload);
      setPlan(saved);
      setDraft(draftFromPlan(saved));
      setMessage(t("canvas.planSaved"));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(null);
    }
  }

  async function handleSaveObjectives() {
    if (!initiative) return;
    setBusy("objectives");
    setError(null);
    setMessage(null);
    try {
      const saved = await updateInitiative(initiativeId, {
        expected_version: initiative.version,
        objective_ids: selectedObjectiveIds,
      });
      setInitiative(saved);
      setMessage(t("canvas.objectivesSaved"));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(null);
    }
  }

  function updateListField(field: "metrics" | "risks", index: number, value: string) {
    setDraft((current) => ({
      ...current,
      [field]: current[field].map((item, itemIndex) => (itemIndex === index ? value : item)),
    }));
  }

  function addListField(field: "metrics" | "risks") {
    setDraft((current) => ({ ...current, [field]: [...current[field], ""] }));
  }

  function removeListField(field: "metrics" | "risks", index: number) {
    setDraft((current) => ({ ...current, [field]: current[field].filter((_, itemIndex) => itemIndex !== index) }));
  }

  if (!session)
    return (
      <section className="empty-state">
        <h1>{t("canvas.title")}</h1>
        <p>{t("workspace.signIn")}</p>
        <Link className="primary-button" href="/login">{t("overview.signIn")}</Link>
      </section>
    );
  if (loading)
    return (
      <section className="empty-state">
        <p>{t("canvas.loading")}</p>
      </section>
    );
  if (!initiative)
    return (
      <section className="empty-state">
        <h1>{t("canvas.title")}</h1>
        <p>{error ?? t("initiative.notFound")}</p>
      </section>
    );

  const planDirty = planIsDirty(draft, plan);
  const objectivesDirty =
    JSON.stringify([...selectedObjectiveIds].sort()) !== JSON.stringify([...(initiative.objective_ids ?? [])].sort());
  const selectedObjectives = objectives.filter((objective) => selectedObjectiveIds.includes(objective.id));

  return (
    <div className="stack-lg">
      <section className="dashboard-intro">
        <div>
          <span className="eyebrow">{t("canvas.eyebrow")}</span>
          <h1>{t("canvas.title")}</h1>
          <p>{initiative.title}</p>
        </div>
        <div className="topbar-actions">
          <span className="pill pending">{t("canvas.version")}: {plan ? plan.version : 0}</span>
          <Link className="secondary-button" href={`/initiatives/${initiativeId}`}>{t("canvas.backToDetail")}</Link>
        </div>
      </section>
      {message && <div className="notice-box" role="status">{message}</div>}
      {error && <div className="error-box" role="alert"><span>{error}</span><button type="button" aria-label={t("workspace.closeModal")} onClick={() => setError(null)}>×</button></div>}

      {!writable && <p className="muted">{t("canvas.readOnly")}</p>}

      <form className="panel" onSubmit={handleSavePlan}>
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("canvas.planEyebrow")}</span>
            <h2>{t("canvas.planTitle")}</h2>
          </div>
          {planDirty && <span className="pill pending">{t("canvas.unsavedChanges")}</span>}
        </div>
        <div className="creation-form" style={{ marginTop: 18 }}>
          <label>
            {t("canvas.rationale")}
            <textarea
              required={!plan}
              rows={3}
              maxLength={5000}
              disabled={!writable}
              value={draft.rationale}
              onChange={(event) => setDraft({ ...draft, rationale: event.target.value })}
            />
          </label>
        </div>

        <div style={{ marginTop: 20 }}>
          <button
            className="secondary-button"
            type="button"
            aria-expanded={showFiveW}
            onClick={() => setShowFiveW((current) => !current)}
          >
            {showFiveW ? t("canvas.hideFiveW") : t("canvas.showFiveW")}
          </button>
          {showFiveW && (
            <div className="creation-form" style={{ marginTop: 14 }}>
              <p className="muted">{t("canvas.fiveWHint")}</p>
              {FIVE_W_FIELDS.map(({ key, labelKey }) => (
                <label key={key}>
                  {t(labelKey)}
                  <textarea
                    rows={2}
                    maxLength={5000}
                    disabled={!writable}
                    value={draft[key]}
                    onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
                  />
                </label>
              ))}
            </div>
          )}
        </div>

        <div className="okr-form-section" style={{ marginTop: 20 }}>
          <h3>{t("canvas.metrics")}</h3>
          {draft.metrics.map((item, index) => (
            <label key={`metric-${index}`}>
              {t("canvas.metric")}
              <input disabled={!writable} value={item} onChange={(event) => updateListField("metrics", index, event.target.value)} />
              {writable && draft.metrics.length > 1 && (
                <button className="text-link" type="button" onClick={() => removeListField("metrics", index)}>
                  {t("canvas.removeItem")}
                </button>
              )}
            </label>
          ))}
          {writable && (
            <button className="text-link" type="button" onClick={() => addListField("metrics")}>
              {t("canvas.addItem")}
            </button>
          )}
          <h3>{t("canvas.risks")}</h3>
          {draft.risks.map((item, index) => (
            <label key={`risk-${index}`}>
              {t("canvas.risk")}
              <input disabled={!writable} value={item} onChange={(event) => updateListField("risks", index, event.target.value)} />
              {writable && draft.risks.length > 1 && (
                <button className="text-link" type="button" onClick={() => removeListField("risks", index)}>
                  {t("canvas.removeItem")}
                </button>
              )}
            </label>
          ))}
          {writable && (
            <button className="text-link" type="button" onClick={() => addListField("risks")}>
              {t("canvas.addItem")}
            </button>
          )}
        </div>

        {writable && (
          <button className="primary-button compact" type="submit" disabled={busy !== null || !planDirty} style={{ marginTop: 18 }}>
            {busy === "plan" ? t("workspace.saving") : plan ? t("canvas.savePlan") : t("canvas.createPlan")}
          </button>
        )}
      </form>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{t("canvas.objectivesEyebrow")}</span>
            <h2>{t("canvas.objectivesTitle")}</h2>
          </div>
          {objectivesDirty && <span className="pill pending">{t("canvas.unsavedChanges")}</span>}
        </div>
        <p className="muted" style={{ marginTop: 14 }}>{t("canvas.objectivesHint")}</p>
        {objectives.length ? (
          <div className="creation-form" style={{ marginTop: 14 }}>
            {objectives.map((objective) => (
              <fieldset key={objective.id}>
                <legend>
                  <label>
                    <input
                      type="checkbox"
                      disabled={!writable}
                      checked={selectedObjectiveIds.includes(objective.id)}
                      onChange={(event) => setSelectedObjectiveIds((current) =>
                        event.target.checked
                          ? [...current, objective.id]
                          : current.filter((id) => id !== objective.id),
                      )}
                    />
                    {" "}{objective.title}
                  </label>
                </legend>
                {objective.key_results.length ? (
                  <div className="okr-key-results">
                    {objective.key_results.map((keyResult) => (
                      <div key={keyResult.id}>
                        <span>{keyResult.metric}</span>
                        <strong>{keyResult.target}{keyResult.unit ? ` ${keyResult.unit}` : ""}</strong>
                        <small>{keyResult.due_date}</small>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="muted">{t("canvas.noKeyResults")}</p>
                )}
              </fieldset>
            ))}
          </div>
        ) : (
          <p className="empty-state compact-empty">{t("canvas.noObjectives")}</p>
        )}
        {writable && objectivesDirty && (
          <button className="primary-button compact" type="button" disabled={busy !== null} onClick={handleSaveObjectives} style={{ marginTop: 18 }}>
            {busy === "objectives" ? t("workspace.saving") : t("canvas.saveObjectives")}
          </button>
        )}
        {selectedObjectives.length > 0 && (
          <p className="muted" style={{ marginTop: 14 }}>
            {t("canvas.selectedCount", { count: selectedObjectives.length })}
          </p>
        )}
      </section>
    </div>
  );
}