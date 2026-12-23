// SDD: REQ-AI-001, REQ-AI-002, REQ-AI-004, REQ-AI-005, REQ-AI-009, REQ-AI-014,
// AC-AI-002, AC-AI-010, AC-AI-015, NFR-AI-002 (aba "Provedores de IA" do /admin;
// plano §1.9/§7 passo 9). A listagem nunca renderiza a `api_key` em texto claro —
// apenas o masking `api_key_masked` (REQ-AI-008/NFR-AI-002). A chave digitada no
// formulário de criação vai apenas na requisição e nunca é armazenada/exibida.
"use client";

import { FormEvent, useEffect, useState } from "react";
import { useI18n } from "@/components/i18n-provider";
import type { AIProvider, AIProviderKind } from "@/types/api";
import {
  createAIProvider,
  deactivateAIProvider,
  listAIProviders,
  selectAIProvider,
  testAIProviderConnection,
} from "../services/provider-service";

const PROVIDER_KINDS: AIProviderKind[] = ["ollama", "anthropic", "openai_compatible"];

export function ProviderManagement() {
  const { t } = useI18n();
  const [providers, setProviders] = useState<AIProvider[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<AIProviderKind>("ollama");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    listAIProviders()
      .then(setProviders)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  const replaceProvider = (updated: AIProvider) =>
    setProviders(
      (current) =>
        current?.map((item) => (item.id === updated.id ? updated : item)) ?? current,
    );

  async function submitCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setFeedback(null);
    setCreating(true);
    try {
      // SDD: REQ-AI-002 — api_key obrigatória para todos os kinds (RN-AI-002);
      // a chave viaja apenas nesta requisição e nunca é persistida no cliente.
      await createAIProvider({ name, kind, base_url: baseUrl, model, api_key: apiKey });
      setName("");
      setBaseUrl("");
      setModel("");
      setApiKey("");
      setKind("ollama");
      setFeedback(t("aiProviders.createdFeedback"));
      setProviders(await listAIProviders());
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : t("error.request"));
    } finally {
      setCreating(false);
    }
  }

  async function testConnection(provider: AIProvider) {
    setError(null);
    setFeedback(null);
    setBusyId(provider.id);
    try {
      // SDD: REQ-AI-009/AC-AI-010 — sucesso/falha com motivo, sem credencial.
      const result = await testAIProviderConnection(provider.id);
      if (result.ok) setFeedback(t("aiProviders.testOkFeedback"));
      else if (result.reason === "unavailable") setFeedback(t("aiProviders.testUnavailableFeedback"));
      else if (result.reason === "auth_failed") setFeedback(t("aiProviders.testAuthFailedFeedback"));
      else setFeedback(t("aiProviders.testFailedFeedback"));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : t("error.request"));
    } finally {
      setBusyId(null);
    }
  }

  async function selectProvider(provider: AIProvider) {
    setError(null);
    setFeedback(null);
    setBusyId(provider.id);
    try {
      // SDD: REQ-AI-005/RN-AI-001 — seleção única do provedor em uso do tenant.
      // O backend retorna apenas o selecionado; a listagem é recarregada para
      // atualizar o flag `in_use` dos demais provedores.
      await selectAIProvider(provider.id);
      setProviders(await listAIProviders());
      setFeedback(t("aiProviders.selectedFeedback"));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : t("error.request"));
    } finally {
      setBusyId(null);
    }
  }

  async function deactivate(provider: AIProvider) {
    setError(null);
    setFeedback(null);
    setBusyId(provider.id);
    try {
      // SDD: REQ-AI-004/RN-AI-007 — desativação sem exclusão física.
      replaceProvider(await deactivateAIProvider(provider.id));
      setFeedback(t("aiProviders.deactivatedFeedback"));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : t("error.request"));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="stack-lg">
      {/* SDD: REQ-AI-014, QO-002 — aviso de escopo tenant: a aba exibe os
          provedores do tenant independentemente do workspace selecionado. */}
      <div className="notice-box">{t("aiProviders.scopeNotice")}</div>
      {error ? <div className="error-box" role="alert">{error}</div> : null}
      {feedback ? <div className="notice-box" role="status">{feedback}</div> : null}
      <section className="panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">{t("aiProviders.listEyebrow")}</span>
            <h2>{t("aiProviders.title")}</h2>
          </div>
          <span className="select-label">{providers ? t("aiProviders.providersCount", { count: providers.length }) : ""}</span>
        </div>
        {loading ? <p className="muted">{t("aiProviders.loading")}</p> : (
          <div className="table-wrap">
            <table>
              <caption className="sr-only">{t("aiProviders.caption")}</caption>
              <thead>
                <tr>
                  <th>{t("aiProviders.name")}</th>
                  <th>{t("aiProviders.kind")}</th>
                  <th>{t("aiProviders.model")}</th>
                  <th>{t("aiProviders.baseUrl")}</th>
                  <th>{t("aiProviders.status")}</th>
                  <th>{t("aiProviders.inUse")}</th>
                  <th>{t("aiProviders.apiKeyMasked")}</th>
                  <th>{t("aiProviders.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {providers?.length ? (
                  providers.map((provider) => (
                    <ProviderRow
                      key={provider.id}
                      provider={provider}
                      busy={busyId === provider.id}
                      onTestConnection={testConnection}
                      onSelect={selectProvider}
                      onDeactivate={deactivate}
                    />
                  ))
                ) : (
                  <tr><td colSpan={8} className="empty-cell">{t("aiProviders.empty")}</td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">{t("aiProviders.createEyebrow")}</span>
            <h2>{t("aiProviders.createTitle")}</h2>
          </div>
        </div>
        <form className="creation-form" onSubmit={submitCreate}>
          <label>{t("aiProviders.newName")}
            <input value={name} onChange={(event) => setName(event.target.value)} required minLength={1} maxLength={100} autoComplete="off" />
          </label>
          <label>{t("aiProviders.newKind")}
            <select value={kind} onChange={(event) => setKind(event.target.value as AIProviderKind)}>
              {PROVIDER_KINDS.map((option) => (
                <option key={option} value={option}>{t(`aiProviders.kind.${option}`)}</option>
              ))}
            </select>
          </label>
          <label>{t("aiProviders.newBaseUrl")}
            <input type="url" value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} required placeholder="http://ollama:11434" autoComplete="off" />
          </label>
          <label>{t("aiProviders.newModel")}
            <input value={model} onChange={(event) => setModel(event.target.value)} required minLength={1} maxLength={200} autoComplete="off" />
          </label>
          <div>
            <label>{t("aiProviders.newApiKey")}
              <input type="password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} required maxLength={512} autoComplete="new-password" />
            </label>
            <small className="muted">{t("aiProviders.apiKeyHint")}</small>
          </div>
          <button className="primary-button compact" type="submit" disabled={creating}>
            {creating ? t("aiProviders.creating") : t("aiProviders.create")}<span aria-hidden="true">↗</span>
          </button>
        </form>
      </section>
    </div>
  );
}

function ProviderRow({
  provider,
  busy,
  onTestConnection,
  onSelect,
  onDeactivate,
}: {
  provider: AIProvider;
  busy: boolean;
  onTestConnection: (provider: AIProvider) => void;
  onSelect: (provider: AIProvider) => void;
  onDeactivate: (provider: AIProvider) => void;
}) {
  const { t } = useI18n();
  return (
    <tr>
      <td><strong>{provider.name}</strong><small>{provider.id}</small></td>
      <td>{t(`aiProviders.kind.${provider.kind}`)}</td>
      <td>{provider.model}</td>
      <td><code>{provider.base_url}</code></td>
      <td>{provider.active ? t("aiProviders.active") : t("aiProviders.inactive")}</td>
      <td>{provider.in_use ? <span className="context-chip">{t("aiProviders.inUseBadge")}</span> : "-"}</td>
      {/* SDD: REQ-AI-008/NFR-AI-002 — apenas o valor mascarado; a chave em texto
          claro nunca chega ao frontend nem é renderizada.
          SDD: M-2 — ciphertext corrompido/rotacionado: o backend devolve o
          marcador `unavailable` (AIProviderService.API_KEY_UNAVAILABLE_MARKER)
          em vez de falhar a listagem inteira; a UI exibe mensagem localizadas em
          vez do marcador cru. */}
      <td>
        {provider.api_key_masked === "unavailable" ? (
          <span className="muted">{t("aiProviders.apiKeyUnavailable")}</span>
        ) : (
          <code>{provider.api_key_masked}</code>
        )}
      </td>
      <td>
        <div className="pagination">
          <button className="secondary-button" type="button" disabled={busy || !provider.active} onClick={() => onTestConnection(provider)}>
            {busy ? t("aiProviders.testing") : t("aiProviders.testConnection")}
          </button>
          <button className="secondary-button" type="button" disabled={busy || !provider.active || provider.in_use} onClick={() => onSelect(provider)}>
            {t("aiProviders.select")}
          </button>
          <button className="secondary-button" type="button" disabled={busy || !provider.active} onClick={() => onDeactivate(provider)}>
            {t("aiProviders.deactivate")}
          </button>
        </div>
      </td>
    </tr>
  );
}