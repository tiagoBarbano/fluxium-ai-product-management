// SDD: REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004, AC-P1-002 (F1 — rota /admin; plano §5.1)
// SDD: REQ-AI-014, AC-AI-002, AC-AI-015 (aba "Provedores de IA" com gating ADMIN; plano §1.9/§7 passo 9)
"use client";

import { useState, useSyncExternalStore } from "react";
import { useI18n } from "@/components/i18n-provider";
import { MemberManagement } from "@/features/admin/components/member-management";
import { ProviderManagement } from "@/features/admin/components/provider-management";
import { getSession } from "@/features/auth/services/auth-service";
import { canManageAIProviders, canManageMembers } from "@/lib/authorization";

const subscribeSession = () => () => undefined;

type AdminTab = "members" | "providers";

export default function AdminPage() {
  const { t } = useI18n();
  const session = useSyncExternalStore(subscribeSession, getSession, () => null);
  const [activeTab, setActiveTab] = useState<AdminTab>("members");
  const intro = <section className="page-intro"><div><span className="eyebrow">{t("admin.eyebrow")}</span><h1>{t("admin.title")}</h1><p>{t("admin.description")}</p></div></section>;
  if (!session) return <div className="stack-lg">{intro}<div className="error-box" role="alert">{t("admin.signInRequired")}</div></div>;
  // SDD: AC-P1-002/AC-AI-002 — a superfície administrativa exige papel ADMIN;
  // a aba de provedores usa o gate próprio canManageAIProviders (mesmo padrão).
  if (!canManageMembers(session.roles) || !canManageAIProviders(session.roles)) return <div className="stack-lg">{intro}<div className="error-box" role="alert">{t("admin.permissionDenied")}</div></div>;
  const workspaceId = session.workspaceIds[0];
  return (
    <div className="stack-lg">
      {intro}
      <div className="readiness-tabs" role="tablist" aria-label={t("admin.tabs")}>
        <AdminTabButton active={activeTab === "members"} label={t("admin.tabMembers")} number="01" onClick={() => setActiveTab("members")} />
        <AdminTabButton active={activeTab === "providers"} label={t("aiProviders.tab")} number="02" onClick={() => setActiveTab("providers")} />
      </div>
      {activeTab === "members" ? (
        workspaceId ? (
          <MemberManagement workspaceId={workspaceId} />
        ) : (
          <div className="error-box" role="alert">{t("shell.noWorkspace")}</div>
        )
      ) : (
        // SDD: REQ-AI-014/QO-002 — escopo tenant: a aba não depende do workspace
        // selecionado e exibe aviso de escopo tenant na interface.
        <ProviderManagement />
      )}
    </div>
  );
}

function AdminTabButton({ active, label, number, onClick }: { active: boolean; label: string; number: string; onClick: () => void }) {
  return <button className={`readiness-tab${active ? " is-active" : ""}`} role="tab" aria-selected={active} type="button" onClick={onClick}><span>{number}</span>{label}{active && <i aria-hidden="true" />}</button>;
}