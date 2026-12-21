# Workspace Context

> Contexto geral do workspace utilizado pelos agentes de IA.

---

## 1. Workspace

**Nome:**
`fluxium-ai-product-management`

**Descrição:**
Workspace do Fluxium AI Product Management, plataforma que ajuda equipes a
transformar oportunidades pouco estruturadas em problemas, evidências,
hipóteses e iniciativas avaliáveis, com apoio de IA explicável e aprovação
humana.

**Objetivo:**
Desenvolver o MVP/PoC do produto seguindo o processo SDD definido em
`AGENTS.md` e no kit canônico em `sdd/`.

**Domínio:**
Product Management / engenharia de software.

---

## 2.1 Fluxium Backend

**Diretório:**
`backend/`

**Tipo:**
backend (API)

**Descrição:**
API FastAPI em Python com features de Product Management (workspaces,
products, opportunities, discovery, okrs, initiatives, business plans,
readiness, proposals, ai_gateway), autenticação via plataforma de identidade,
auditoria, jobs assíncronos e worker Redis.

**Responsabilidade:**
Regras de domínio, persistência MongoDB, integrações de IA e APIs do produto.

**Objetivo:**
Expor o modelo de produto e os fluxos de Discovery/Readiness com isolamento
por workspace e operação auditável.

**Tecnologia:**
Python 3.13+, FastAPI, MongoDB (AsyncIO/PyMongo), Redis, uv, pytest.

### Jira

**Projeto/Key:**
Não configurado neste workspace.

### Confluence

**Espaço:**
Não configurado neste workspace.

### Relacionamentos

* `frontend/` — consome a API do backend via `NEXT_PUBLIC_API_BASE_URL`.

---

## 2.2 Fluxium Frontend

**Diretório:**
`frontend/`

**Tipo:**
frontend (aplicação web)

**Descrição:**
Aplicação Next.js em TypeScript com rotas por área do produto (workspace,
readiness, okrs), serviços por feature, autenticação e testes E2E Playwright.

**Responsabilidade:**
Interface do usuário da jornada de Product Management.

**Objetivo:**
Oferecer a console do produto para registrar oportunidades, conduzir
Discovery, revisar Readiness e aprovar propostas da IA.

**Tecnologia:**
Next.js, TypeScript, Playwright.

### Jira

**Projeto/Key:**
Não configurado neste workspace.

### Confluence

**Espaço:**
Não configurado neste workspace.

### Relacionamentos

* `backend/` — consome a API FastAPI do backend.

---

## 3. Artefatos SDD do workspace

* Funcionalidades e artefatos por domínio: `docs/domains/`.
* Registros de execução: `docs/plan/sdd-runs/`.
* Fontes de entrada brutas: `docs/input/`.