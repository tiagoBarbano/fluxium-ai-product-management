// SDD: REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004 (F1 — gestão de membros; plano §5.1)
"use client";

import { FormEvent, useEffect, useState } from "react";
import { useI18n } from "@/components/i18n-provider";
import type { Member, MemberRole } from "@/types/api";
import { createMember, listMembers, updateMember } from "../services/member-service";

const MEMBER_ROLES: MemberRole[] = ["ADMIN", "PRODUCT_MANAGER", "CONTRIBUTOR", "VIEWER"];

export function MemberManagement({ workspaceId }: { workspaceId: string }) {
  const { t } = useI18n();
  const [members, setMembers] = useState<Member[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<MemberRole>("CONTRIBUTOR");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    listMembers(workspaceId)
      .then(setMembers)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, [workspaceId]);

  const replaceMember = (updated: Member) =>
    setMembers((current) => current?.map((item) => (item.id === updated.id ? updated : item)) ?? current);

  async function submitCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null); setFeedback(null); setCreating(true);
    try {
      await createMember({ username, password, roles: [role], workspace_ids: [workspaceId] });
      setUsername(""); setPassword(""); setRole("CONTRIBUTOR");
      setFeedback(t("admin.createdFeedback"));
      setMembers(await listMembers(workspaceId));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : t("error.request"));
    } finally {
      setCreating(false);
    }
  }

  async function changeRole(member: Member, nextRole: MemberRole) {
    setError(null); setFeedback(null);
    try {
      replaceMember(await updateMember(member.id, { roles: [nextRole] }));
      setFeedback(t("admin.roleUpdatedFeedback"));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : t("error.request"));
    }
  }

  async function deactivate(member: Member) {
    setError(null); setFeedback(null);
    try {
      replaceMember(await updateMember(member.id, { active: false }));
      setFeedback(t("admin.deactivateFeedback"));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : t("error.request"));
    }
  }

  return <div className="stack-lg"><section className="panel admin-panel"><div className="panel-heading"><div><span className="eyebrow">{t("admin.listEyebrow")}</span><h2>{t("admin.listTitle")}</h2></div><span className="select-label">{members ? t("admin.membersCount", { count: members.length }) : ""}</span></div>{error ? <div className="error-box" role="alert">{error}</div> : null}{feedback ? <div className="notice-box" role="status">{feedback}</div> : null}{loading ? <p className="muted">{t("admin.loading")}</p> : <div className="table-wrap"><table><caption className="sr-only">{t("admin.caption")}</caption><thead><tr><th>{t("admin.username")}</th><th>{t("admin.roles")}</th><th>{t("admin.status")}</th><th>{t("admin.created")}</th><th>{t("admin.actions")}</th></tr></thead><tbody>{members?.length ? members.map((member) => <MemberRow key={member.id} member={member} onChangeRole={changeRole} onDeactivate={deactivate} />) : <tr><td colSpan={5} className="empty-cell">{t("admin.empty")}</td></tr>}</tbody></table></div>}</section><section className="panel"><div className="panel-heading"><div><span className="eyebrow">{t("admin.createEyebrow")}</span><h2>{t("admin.createTitle")}</h2></div></div><form className="creation-form" onSubmit={submitCreate}><label>{t("admin.newUsername")}<input value={username} onChange={(event) => setUsername(event.target.value)} required minLength={3} maxLength={80} autoComplete="off" /></label><label>{t("admin.newPassword")}<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={12} maxLength={256} autoComplete="new-password" /></label><label>{t("admin.newRole")}<select value={role} onChange={(event) => setRole(event.target.value as MemberRole)}>{MEMBER_ROLES.map((option) => <option key={option} value={option}>{t(`role.${option}`)}</option>)}</select></label><button className="primary-button compact" type="submit" disabled={creating}>{creating ? t("admin.creating") : t("admin.create")}<span aria-hidden="true">↗</span></button></form></section></div>;
}

function MemberRow({ member, onChangeRole, onDeactivate }: { member: Member; onChangeRole: (member: Member, role: MemberRole) => void; onDeactivate: (member: Member) => void }) {
  const { t } = useI18n();
  return <tr><td><strong>{member.username}</strong><small>{member.id}</small></td><td>{member.active ? <select aria-label={t("admin.changeRole", { username: member.username })} value={member.roles[0] ?? ""} onChange={(event) => onChangeRole(member, event.target.value as MemberRole)}>{MEMBER_ROLES.map((option) => <option key={option} value={option}>{t(`role.${option}`)}</option>)}</select> : member.roles.map((item) => t(`role.${item}`)).join(", ")}</td><td>{member.active ? t("admin.active") : t("admin.inactive")}</td><td>{new Date(member.created_at).toLocaleString()}</td><td><button className="secondary-button" type="button" disabled={!member.active} onClick={() => onDeactivate(member)}>{t("admin.deactivate")}</button></td></tr>;
}