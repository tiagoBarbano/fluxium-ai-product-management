// SDD: REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004, AC-P1-002 (F1 — rota /admin; plano §5.1)
"use client";

import { useSyncExternalStore } from "react";
import { useI18n } from "@/components/i18n-provider";
import { MemberManagement } from "@/features/admin/components/member-management";
import { getSession } from "@/features/auth/services/auth-service";
import { canManageMembers } from "@/lib/authorization";

const subscribeSession = () => () => undefined;

export default function AdminPage() {
  const { t } = useI18n();
  const session = useSyncExternalStore(subscribeSession, getSession, () => null);
  const intro = <section className="page-intro"><div><span className="eyebrow">{t("admin.eyebrow")}</span><h1>{t("admin.title")}</h1><p>{t("admin.description")}</p></div></section>;
  if (!session) return <div className="stack-lg">{intro}<div className="error-box" role="alert">{t("admin.signInRequired")}</div></div>;
  if (!canManageMembers(session.roles)) return <div className="stack-lg">{intro}<div className="error-box" role="alert">{t("admin.permissionDenied")}</div></div>;
  const workspaceId = session.workspaceIds[0];
  if (!workspaceId) return <div className="stack-lg">{intro}<div className="error-box" role="alert">{t("shell.noWorkspace")}</div></div>;
  return <div className="stack-lg">{intro}<MemberManagement workspaceId={workspaceId} /></div>;
}