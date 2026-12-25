# Backlog — Fluxium AI Product Management

> **Status:** rascunho (não é aprovação nem specification aprovada)
> **Data:** 2026-12-23
> **Segmento piloto (decisão da conversa, 2026-12-23):** 1 equipe interna PoC
> **Base de evidência:** somente specs e discovery briefs aprovados — sem evidência
> direta de usuário (o piloto ainda não ocorreu; Pilar 1 brief §8 / spec §2).
> **Horizonte:** fechar o piloto primeiro.

## Regras deste backlog

- Fatos, hipóteses e decisões pendentes são separados. Hipótese não é necessidade
  confirmada de cliente.
- Nenhum item é implementado diretamente a partir deste backlog: decisão humana
  do Product Owner + specification aprovada + run SDD são pré-requisitos
  (lifecycle SDD, `sdd/core/lifecycle.md`).
- A IA não inventa evidências, métricas, requisitos ou decisões, e não altera o
  Product Model sem aprovação humana (`mvp` spec §2).
- Runs já terminais: `mvp` (deployment `not_applicable`), `pilar-1-fechar-piloto`
  (deployment `not_applicable`) e `cadastro-provedores-ia` (deployment `deployed`,
  stack Docker 2026-12-23). Não reabrir runs terminais.

## Critérios de sucesso do piloto (fato confirmado)

- 1 equipe piloto ativa; **≥ 5 oportunidades registradas** e **≥ 3 Discovery
  concluídas** no ciclo do piloto — `mvp` spec §18.1.7 (decisão 2026-12-21).
- NFR-MVP-003: **P95 ≤ 500 ms sem IA**, medido **somente no ambiente produtivo**
  (decisão do PO Q7, Pilar 1); smoke local não é evidência. Execução ainda
  bloqueada (PILOT-02 abaixo).

---

## P0 — Decisões que bloqueiam a validação do piloto

| ID | Item | Fonte | Natureza | Bloqueia |
|----|------|-------|----------|----------|
| PILOT-01 | Definir data de início/fim, equipe e método de medição das metas (≥5 oportunidades, ≥3 Discovery) | Pilar 1 `QO-001` (spec §18; brief Q8) | **Decisão pendente** (PO) | Medição das metas do piloto |
| PILOT-02 | Definir responsável pela medição de NFR-MVP-003 e o ambiente produtivo; executar `measurement-plan-nfr-mvp-003.md` | Pilar 1 `QO-002` (spec §18); traceability L-2 | **Decisão pendente** (PO) | Execução F6 / validação P95 |
| PILOT-03 | Concretizar convites por e-mail e SSO no F1 (SMTP não existe no app — brief E6) + avaliação de segurança | Pilar 1 `QO-003` (spec §18, §3.2) | **Decisão pendente** (PO + segurança) | Manter fora do escopo até decisão |
| AI-01 | Política da tabela de preços por modelo (H7): origem de uso por kind; atualização; modelos sem preço; piloto mede tokens ou tokens + custo estimado | Provedores `QO-001` (spec §18; brief H7, D9) | **Decisão pendente** (PO) | Observabilidade de custo (REQ-AI-010) |
| AI-02 | Confirmar que a aba "Provedores de IA" em `/admin` é tenant-scoped independentemente do workspace selecionado, e explicitar aviso de escopo na UI | Provedores `QO-002` (spec §18) | **Decisão pendente** (PO) | Clareza da UI tenant vs workspace |
| AI-03 | Estratégia de corte da migração total do worker (D10): jobs em andamento, tenants sem provedor configurado (falha tipada, NFR-MVP-004) | Provedores `QO-003` (spec §18) | **Decisão pendente** (PO + plano) | Rollout seguro do cadastro |
| AI-04 | Validar saída HTTPS do Docker local para APIs cloud (Anthropic/OpenAI) antes de comprometer esses adapters ao piloto | Provedores `QO-004` (spec §18; brief §7 risco 5) | **Validação operacional pendente** | Compromisso de Claude/OpenAI ao piloto |
| AI-05 | Nomear o cenário concreto do piloto interno que motiva o cadastro de provedores (H1) — risco de viés de confirmação da alternativa A | Provedores `QO-005` (spec §18; brief §8) | **Hipótese não validada** / decisão (PO) | Validação de H1 |
| AI-06 | Decidir como usar provider local HTTP (Strata em `http://192.168.0.238:8080/v1`): (a) TLS no Strata (reverse proxy + CA confiada pelo backend), (b) decisão de produto para permitir `http` em `openai_compatible` em rede privada (relaxa SEC-002 — exige spec + avaliação de segurança), ou (c) manter Ollama no piloto. Restrição atual: `validation.py:94` exige `https` para kinds de nuvem (api_key viaja em header) | Descoberta na execução do cadastro (2026-12-23); `validation.py`, SEC-002 | **Decidido** (PO 2026-12-24: opção B — permitir `http` para `openai_compatible` em IP literal RFC1918; SDD run `allow-http-private-network-openai-compatible`, spec aprovada, análise em andamento) | Uso de Strata/provider local HTTP no piloto (Ollama não é afetado) |
| DOC-01 | Corrigir a §18 da spec Pilar 1: `QO-004` (OKRs) já foi resolvida — F4 ativado em 2026-12-22 (run `pilar-1-fechar-piloto`, traceability §4) — mas a spec ainda a lista como `aberta` | Run Pilar 1 + traceability vs spec §18 | **Inconsistência documental** — **ajustado em 2026-12-23** (§18 → `resolvida`, histórico da spec) | Clareza do backlog / rastreabilidade |

## P1 — Execução do piloto (após P0 desbloqueante)

| ID | Item | Fonte | Natureza |
|----|------|-------|----------|
| PILOT-04 | Conduzir o ciclo com a equipe interna PoC, registrando oportunidades e Discovery até as metas | `mvp` §18.1.7 | **Fato** (meta) — execução |
| PILOT-05 | Medir linha de base de propostas `PENDING` sem decisão (tempo criação → decisão) e validar hipóteses H2/H3 (notificação in-app) | Pilar 1 brief §5 H2/H3 | **Hipótese** — validar no piloto |
| PILOT-06 | Validar hipóteses H1/H4 do Pilar 1 (necessidade de gestão de membros; OKRs como instrumento) com a experiência do piloto | Pilar 1 brief §5 H1/H4 | **Hipótese** — validar |
| AI-06 | Operar o cadastro tenant-scoped já deployado: provedor default semeado (Ollama, tenant-1), teste de conexão, isolamento entre tenants | `cadastro-provedores-ia` run (deployed) | **Fato** — uso/observação |
| AI-07 | Validar H7 com uso real: tokens por kind e, se decidido em AI-01, custo estimado | Provedores brief H7 | **Hipótese** — validar |

## P2 — Endurecimento e resíduos (sem decisão de produto nova, verificar primeiro)

| ID | Item | Fonte | Natureza |
|----|------|-------|----------|
| SEC-01 | API de rotação de senha de usuário — hoje não existe (runbook-bootstrap §7, SEC-002); decisão de produto antes de qualquer implementação | Runbook Pilar 1 §7 | **Decisão pendente** (PO) |
| AI-08 | Auditar resíduos low/info do code-review de provedores (L-1, L-2, I-1..I-4) — condições H-1/M-1/M-2 já tratadas em `4292377` segundo o run | `cadastro-provedores-ia` code-review §3 + run | **Fato** — verificação |
| DOC-02 | Verificar checklist de traceability do Pilar 1 (L-1/L-7 registrados como pendentes no documento) contra o run aprovado | Pilar 1 traceability §3/§5 | **Verificação documental** |

## P3 — Pós-piloto, somente com evidência (Won't / fora do escopo atual)

Sem evidência do piloto, não priorizar. Reavaliar cada item com dado observado:

- **F7** busca/filtros em listas — evidência de volume (Pilar 1 brief §10, H6).
- **F3-C2** e-mail como canal de notificação — exige SMTP novo (brief E6).
- **F2-B2/B3** first-run/auto-registro — decisão de segurança futura (brief Q4).
- Fallback/retry automático entre provedores e allowlist de modelos — decisões
  Won't D7/D8 dos provedores; KMS/Vault e rotação automática de chaves — evolução
  futura (D12); integração GitHub Copilot — não decidida (D4).
- Escopo fora do MVP (`mvp` spec §3.2): Capabilities/Features completos,
  Product Graph, Roadmap, integrações Jira/GitHub/GitLab/Azure DevOps, Delivery/
  Outcomes, Experiments, Product Analytics.

## Impacto / dependências

- P0 é a prioridade porque, sem PILOT-01/PILOT-02, o piloto não é mensurável
  (Fato: Pilar 1 spec §2, analysis §7).
- AI-04 é operacional: não bloqueia código nem o Ollama default, mas bloqueia
  comprometer adapters cloud (Fato: provedores spec §18 QO-004).
- Nenhum item P3 deve entrar em specification sem evidência do piloto ou nova
  decisão do PO.

## Histórico

| Data | Evento |
|------|--------|
| 2026-12-23 | Rascunho criado a partir de specs/briefs aprovados dos runs `mvp`, `pilar-1-fechar-piloto` e `cadastro-provedores-ia`; segmento e horizonte definidos na conversa (equipe interna PoC, fechar piloto primeiro). Nenhuma aprovação criada. |
