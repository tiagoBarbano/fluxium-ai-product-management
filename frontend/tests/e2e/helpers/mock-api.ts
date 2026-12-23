import type { Page } from "@playwright/test";

/**
 * SDD: E2E flows 1-10 (implementation-plan.md §12.3).
 *
 * Instala um mock em memória da API Fluxium para a página. O estado vive no
 * closure de `installMockApi` e também é exposto em `state`, permitindo asserts
 * sobre chamadas e mutações (ex.: proposta aplicada, conflito de versão, job de
 * readiness concluído).
 *
 * Os shapes das respostas seguem `frontend/src/types/api.ts` e os services de
 * cada feature (todos sob `/api/v1`). Endpoints não cobertos retornam 404 com
 * `detail`, como o backend FastAPI.
 */

export interface MockRouteContext {
  method: string;
  pathname: string;
  body: unknown;
}

export interface MockRouteResponse {
  status?: number;
  body: unknown;
}

export interface MockAssessmentSeed {
  score?: number;
  confidence?: number;
  dimensions?: Array<{ name: string; score: number; justification: string }>;
  missingInformation?: string[];
  openQuestions?: string[];
}

export interface MockApiOptions {
  workspaceId?: string;
  products?: Array<Record<string, unknown>>;
  objectives?: Array<Record<string, unknown>>;
  opportunities?: Array<Record<string, unknown>>;
  initiatives?: Array<Record<string, unknown>>;
  businessPlans?: Array<Record<string, unknown>>;
  discoverySessions?: Array<Record<string, unknown>>;
  assessments?: Array<Record<string, unknown>>;
  proposals?: Array<Record<string, unknown>>;
  auditEvents?: Array<Record<string, unknown>>;
  /** Desfecho dos jobs de readiness criados no teste (default "succeed"). */
  jobOutcome?: "succeed" | "fail";
  /** Número de polls até o job atingir estado final (default 2; use 1 para concluir no primeiro poll). */
  jobPollsToFinish?: number;
  /** Papéis atribuídos à sessão para enforcement do mock (default roles de aprovação). */
  apiRoles?: string[];
  /** Semente da assessment gerada quando o job tem sucesso. */
  assessment?: MockAssessmentSeed;
}

export interface MockApi {
  workspaceId: string;
  /** Estado atual por coleção (referências diretas: mutáveis nos testes). */
  state: {
    products: Array<Record<string, unknown>>;
    objectives: Array<Record<string, unknown>>;
    opportunities: Array<Record<string, unknown>>;
    initiatives: Array<Record<string, unknown>>;
    businessPlans: Array<Record<string, unknown>>;
    discoverySessions: Array<Record<string, unknown>>;
    assessments: Array<Record<string, unknown>>;
    proposals: Array<Record<string, unknown>>;
    auditEvents: Array<Record<string, unknown>>;
  };
  /** Requisições capturadas no formato "METHOD /pathname". */
  requests: string[];
  /** Requisições capturadas com query string, no formato "METHOD /pathname?query". */
  urls: string[];
  /** Retorna as requisições capturadas que casam com o prefixo dado. */
  calls(prefix: string): string[];
  /**
   * Define uma resposta (estática ou dinâmica) para um padrão de pathname.
   * Tem precedência sobre os handlers internos do mock.
   */
  route(pattern: RegExp, handler: (context: MockRouteContext) => MockRouteResponse): void;
}

const SESSION_KEY = "fluxium_session";

/** Espelha ALLOWED_TRANSITIONS do backend (initiatives/domain/entities.py). */
const ALLOWED_TRANSITIONS: Record<string, string[]> = {
  DRAFT: ["DISCOVERY"],
  DISCOVERY: ["READY_FOR_PRIORITIZATION"],
  READY_FOR_PRIORITIZATION: ["PRIORITIZED"],
  PRIORITIZED: ["READY_FOR_DELIVERY", "CANCELLED"],
  READY_FOR_DELIVERY: [],
  CANCELLED: [],
};

/** Score mínimo de prontidão para READY_FOR_DELIVERY (spec §18.1, configurável). */
const READINESS_MIN_SCORE = 0.7;

const DISCOVERY_CONTEXT_KEYS = [
  "affected_audience",
  "observed_problem",
  "occurrence",
  "reported_impact",
  "mentioned_evidence",
  "expected_outcome",
  "measurement",
  "open_questions",
] as const;

const DEFAULT_DIMENSIONS = [
  { name: "problem", score: 78, justification: "Problema descrito com clareza suficiente." },
  { name: "audience", score: 70, justification: "Público afetado identificado." },
  { name: "value", score: 66, justification: "Proposta de valor parcialmente descrita." },
  { name: "evidence", score: 52, justification: "Evidências limitadas até o momento." },
  { name: "solution", score: 60, justification: "Direção da solução em definição." },
  { name: "feasibility", score: 74, justification: "Viabilidade técnica confirmada." },
  { name: "alignment", score: 82, justification: "Alinhamento estratégico direto." },
  { name: "measurement", score: 58, justification: "Medição parcial do resultado." },
];

const now = () => new Date().toISOString();

export function seedSession(
  page: Page,
  overrides: Partial<{
    username: string;
    roles: string[];
    workspaceIds: string[];
    accessToken: string;
  }> = {},
): void {
  const workspaceIds = overrides.workspaceIds ?? ["ws-fluxium"];
  const session = {
    accessToken: overrides.accessToken ?? "e2e-access-token",
    refreshToken: "e2e-refresh-token",
    expiresAt: Date.now() + 60 * 60 * 1000,
    username: overrides.username ?? "tester",
    subject: overrides.username ?? "tester",
    tenantId: "tenant-fluxium",
    workspaceIds,
    roles: overrides.roles ?? [],
  };
  void page.addInitScript(
    ([key, value]) => {
      window.sessionStorage.setItem(key as string, value as string);
    },
    [SESSION_KEY, JSON.stringify(session)] as const,
  );
}

export async function installMockApi(
  page: Page,
  options: MockApiOptions = {},
): Promise<MockApi> {
  const workspaceId = options.workspaceId ?? "ws-fluxium";
  const jobOutcome = options.jobOutcome ?? "succeed";
  const jobPollsToFinish = options.jobPollsToFinish ?? 2;
  const apiRoles = options.apiRoles ?? ["ADMIN", "PRODUCT_MANAGER"];
  const state = {
    products: options.products ?? [],
    objectives: options.objectives ?? [],
    opportunities: options.opportunities ?? [],
    initiatives: options.initiatives ?? [],
    businessPlans: options.businessPlans ?? [],
    discoverySessions: options.discoverySessions ?? [],
    assessments: options.assessments ?? [],
    proposals: options.proposals ?? [],
    auditEvents: options.auditEvents ?? [],
  };
  const jobs: Array<Record<string, unknown>> = [];
  const jobPolls = new Map<string, number>();
  const requests: string[] = [];
  const fullUrls: string[] = [];
  const dynamic = new Map<
    RegExp,
    (context: MockRouteContext) => MockRouteResponse
  >();
  let counter = 100;
  const nextId = (prefix: string) => `${prefix}-${++counter}`;

  const json = (body: unknown, status = 200) => ({
    status,
    contentType: "application/json",
    body: JSON.stringify(body),
  });

  function createAssessment(initiativeId: string): Record<string, unknown> {
    const seed = options.assessment ?? {};
    const assessment = {
      id: nextId("asm"),
      initiative_id: initiativeId,
      workspace_id: workspaceId,
      score: seed.score ?? 72,
      dimensions: seed.dimensions ?? DEFAULT_DIMENSIONS,
      missing_information: seed.missingInformation ?? [
        "Evidências de uso reais",
        "Impacto financeiro estimado",
      ],
      open_questions: seed.openQuestions ?? [
        "Qual canal de aquisição será priorizado?",
        "Qual o prazo esperado para o primeiro valor?",
      ],
      confidence: seed.confidence ?? 0.64,
      context_version: "mvp-v2",
      provider: "mock-provider",
      model: "mock-model",
      prompt_version: "readiness-v2",
      created_at: now(),
      created_by: "tester",
      source_context: {},
    };
    state.assessments.unshift(assessment);
    return assessment;
  }

  function mapKeyResults(raw: unknown): Array<Record<string, unknown>> {
    if (!Array.isArray(raw)) return [];
    return raw.map((item) => {
      const kr = item as Record<string, unknown>;
      const numeric = (value: unknown) =>
        value === undefined || value === null || value === "" ? null : Number(value);
      return {
        id: (kr.id as string) ?? nextId("kr"),
        metric: kr.metric ?? "",
        target: Number(kr.target ?? 0),
        due_date: kr.due_date ?? "",
        current_value: numeric(kr.current_value),
        unit: kr.unit || null,
        created_at: now(),
        updated_at: now(),
      };
    });
  }

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    const pathname = url.pathname;
    requests.push(`${method} ${pathname}`);
    fullUrls.push(`${method} ${pathname}${url.search}`);
    let body: unknown;
    const postData = request.postData();
    if (postData) {
      try {
        body = JSON.parse(postData);
      } catch {
        body = undefined;
      }
    }

    // Overrides dinâmicos têm precedência sobre os handlers internos.
    const override = [...dynamic.entries()].find(([pattern]) => pattern.test(pathname));
    if (override) {
      const response = override[1]({ method, pathname, body });
      return route.fulfill(json(response.body, response.status ?? 200));
    }

    const notFound = (detail: string) => route.fulfill(json({ detail }, 404));
    const conflict = (detail: string) => route.fulfill(json({ detail }, 409));

    // --- Products ---
    if (pathname === "/api/v1/products" && method === "GET") {
      return route.fulfill(json({ items: state.products }));
    }
    if (pathname === "/api/v1/products" && method === "POST") {
      const payload = body as {
        name?: string;
        description?: string;
        vision?: string;
        workspace_id?: string;
        created_by?: string;
      };
      const product = {
        id: nextId("prd"),
        workspace_id: payload?.workspace_id ?? workspaceId,
        name: payload?.name ?? "Produto",
        description: payload?.description ?? null,
        vision: payload?.vision ?? null,
        status: "ACTIVE",
        created_by: payload?.created_by ?? "tester",
        created_at: now(),
        updated_at: now(),
        version: 1,
      };
      state.products.unshift(product);
      return route.fulfill(json(product, 201));
    }

    // --- Objectives ---
    if (pathname === "/api/v1/objectives" && method === "GET") {
      return route.fulfill(json(state.objectives));
    }
    if (pathname === "/api/v1/objectives" && method === "POST") {
      const payload = body as {
        title?: string;
        description?: string;
        product_id?: string;
        workspace_id?: string;
        key_results?: unknown;
      };
      const objective = {
        id: nextId("obj"),
        workspace_id: payload?.workspace_id ?? workspaceId,
        title: payload?.title ?? "Objective",
        description: payload?.description ?? "",
        key_results: mapKeyResults(payload?.key_results),
        product_id: payload?.product_id ?? null,
        created_at: now(),
        updated_at: now(),
      };
      state.objectives.unshift(objective);
      return route.fulfill(json(objective, 201));
    }
    let match = pathname.match(/^\/api\/v1\/objectives\/([^/]+)$/);
    if (match && method === "PATCH") {
      const objective = state.objectives.find((item) => item.id === match?.[1]);
      if (!objective) return notFound("Objective não encontrado.");
      const payload = body as { title?: string; description?: string; key_results?: unknown };
      if (payload.title !== undefined) objective.title = payload.title;
      if (payload.description !== undefined) objective.description = payload.description;
      if (payload.key_results !== undefined) objective.key_results = mapKeyResults(payload.key_results);
      objective.updated_at = now();
      return route.fulfill(json(objective));
    }

    // --- Opportunities ---
    if (pathname === "/api/v1/opportunities" && method === "GET") {
      return route.fulfill(json(state.opportunities));
    }
    if (pathname === "/api/v1/opportunities" && method === "POST") {
      const payload = body as {
        product_id?: string;
        title?: string;
        description?: string;
        objective_ids?: string[];
        workspace_id?: string;
      };
      const opportunity = {
        id: nextId("opp"),
        product_id: payload?.product_id ?? null,
        title: payload?.title ?? "Oportunidade",
        description: payload?.description ?? "",
        objective_ids: payload?.objective_ids ?? [],
        status: "NEW",
        workspace_id: payload?.workspace_id ?? workspaceId,
        created_at: now(),
        updated_at: now(),
        version: 1,
      };
      state.opportunities.unshift(opportunity);
      return route.fulfill(json(opportunity, 201));
    }
    match = pathname.match(/^\/api\/v1\/opportunities\/([^/]+)$/);
    if (match && method === "GET") {
      const opportunity = state.opportunities.find((item) => item.id === match?.[1]);
      if (!opportunity) return notFound("Oportunidade não encontrada.");
      return route.fulfill(json(opportunity));
    }

    // --- Discovery sessions ---
    match = pathname.match(/^\/api\/v1\/opportunities\/([^/]+)\/discovery-sessions$/);
    if (match && method === "GET") {
      return route.fulfill(
        json(state.discoverySessions.filter((item) => item.opportunity_id === match?.[1])),
      );
    }
    if (match && method === "POST") {
      const session = {
        id: nextId("dsc"),
        opportunity_id: match[1],
        workspace_id: workspaceId,
        status: "ACTIVE",
        mode: "MANUAL",
        context: Object.fromEntries(DISCOVERY_CONTEXT_KEYS.map((key) => [key, null])),
        version: 1,
        created_by: "tester",
        created_at: now(),
        updated_at: now(),
        messages: [],
      };
      state.discoverySessions.unshift(session);
      return route.fulfill(json(session, 201));
    }
    match = pathname.match(/^\/api\/v1\/discovery-sessions\/([^/]+)$/);
    if (match && method === "GET") {
      const session = state.discoverySessions.find((item) => item.id === match?.[1]);
      if (!session) return notFound("Sessão de Discovery não encontrada.");
      return route.fulfill(json(session));
    }
    match = pathname.match(/^\/api\/v1\/discovery-sessions\/([^/]+)\/context$/);
    if (match && method === "PATCH") {
      const session = state.discoverySessions.find((item) => item.id === match?.[1]);
      if (!session) return notFound("Sessão de Discovery não encontrada.");
      const payload = (body ?? {}) as Record<string, unknown>;
      if (payload.expected_version !== session.version) {
        return conflict("Conflito de versão: o contexto mudou desde a última leitura.");
      }
      for (const key of DISCOVERY_CONTEXT_KEYS) {
        if (key in payload)
          session.context = {
            ...(session.context as Record<string, unknown>),
            [key]: payload[key],
          };
      }
      session.version = (session.version as number) + 1;
      session.updated_at = now();
      return route.fulfill(json(session));
    }
    match = pathname.match(/^\/api\/v1\/discovery-sessions\/([^/]+)\/complete$/);
    if (match && method === "POST") {
      const session = state.discoverySessions.find((item) => item.id === match?.[1]);
      if (!session) return notFound("Sessão de Discovery não encontrada.");
      session.status = "COMPLETED";
      session.version = (session.version as number) + 1;
      session.updated_at = now();
      return route.fulfill(json(session));
    }
    match = pathname.match(/^\/api\/v1\/discovery-sessions\/([^/]+)\/messages$/);
    if (match && method === "POST") {
      const session = state.discoverySessions.find((item) => item.id === match?.[1]);
      if (!session) return notFound("Sessão de Discovery não encontrada.");
      const messages = session.messages as Array<Record<string, unknown>>;
      messages.push({
        id: nextId("msg"),
        role: "USER",
        content: (body as { content?: string })?.content ?? "",
        sequence: messages.length + 1,
        created_by: "tester",
        created_at: now(),
      });
      session.version = (session.version as number) + 1;
      session.updated_at = now();
      return route.fulfill(json(session, 201));
    }

    // --- Business problems / hypotheses (listas usadas pela Initiative Detail) ---
    match = pathname.match(/^\/api\/v1\/opportunities\/([^/]+)\/business-problems$/);
    if (match && method === "GET") return route.fulfill(json([]));
    match = pathname.match(/^\/api\/v1\/opportunities\/([^/]+)\/hypotheses$/);
    if (match && method === "GET") return route.fulfill(json([]));
    match = pathname.match(/^\/api\/v1\/business-problems\/([^/]+)\/evidence$/);
    if (match && method === "GET") return route.fulfill(json([]));
    match = pathname.match(/^\/api\/v1\/business-problems\/([^/]+)$/);
    if (match && method === "GET") return notFound("Problema de negócio não encontrado.");

    // --- Initiatives ---
    match = pathname.match(/^\/api\/v1\/products\/([^/]+)\/initiatives$/);
    if (match && method === "GET") {
      return route.fulfill(
        json(state.initiatives.filter((item) => item.product_id === match?.[1])),
      );
    }
    match = pathname.match(/^\/api\/v1\/opportunities\/([^/]+)\/initiatives$/);
    if (match && method === "POST") {
      const opportunity = state.opportunities.find((item) => item.id === match?.[1]);
      if (!opportunity) return notFound("Oportunidade não encontrada.");
      const payload = body as {
        title?: string;
        objective?: string;
        scope?: string;
        product_id?: string;
        problem_id?: string | null;
        hypothesis_ids?: string[];
        objective_ids?: string[];
        evidence_ids?: string[];
        out_of_scope?: string;
      };
      const initiative = {
        id: nextId("ini"),
        workspace_id: workspaceId,
        product_id: payload?.product_id ?? opportunity.product_id,
        opportunity_id: match[1],
        problem_id: payload?.problem_id ?? null,
        title: payload?.title ?? "Iniciativa",
        objective: payload?.objective ?? "",
        hypothesis_ids: payload?.hypothesis_ids ?? [],
        objective_ids: payload?.objective_ids ?? [],
        evidence_ids: payload?.evidence_ids ?? [],
        scope: payload?.scope ?? "",
        out_of_scope: payload?.out_of_scope ?? null,
        status: "DRAFT",
        readiness_score: null,
        readiness_confidence: null,
        delivery_confidence: null,
        outcome_confidence: null,
        created_by: "tester",
        created_at: now(),
        updated_at: now(),
        version: 1,
      };
      state.initiatives.unshift(initiative);
      return route.fulfill(json(initiative, 201));
    }
    match = pathname.match(/^\/api\/v1\/initiatives\/([^/]+)$/);
    if (match && method === "GET") {
      const initiative = state.initiatives.find((item) => item.id === match?.[1]);
      if (!initiative) return notFound("Iniciativa não encontrada.");
      return route.fulfill(json(initiative));
    }
    if (match && method === "PATCH") {
      const initiative = state.initiatives.find((item) => item.id === match?.[1]);
      if (!initiative) return notFound("Iniciativa não encontrada.");
      const payload = (body ?? {}) as Record<string, unknown>;
      if (payload.expected_version !== initiative.version) {
        return conflict("Conflito de versão: a iniciativa mudou desde a última leitura.");
      }
      for (const key of ["title", "objective", "scope", "problem_id", "hypothesis_ids", "objective_ids", "evidence_ids", "out_of_scope"] as const) {
        if (key in payload) initiative[key] = payload[key];
      }
      initiative.version = (initiative.version as number) + 1;
      initiative.updated_at = now();
      return route.fulfill(json(initiative));
    }
    match = pathname.match(/^\/api\/v1\/initiatives\/([^/]+)\/status-transitions$/);
    if (match && method === "POST") {
      const initiative = state.initiatives.find((item) => item.id === match?.[1]);
      if (!initiative) return notFound("Iniciativa não encontrada.");
      const payload = (body ?? {}) as { target_status?: string; expected_version?: number };
      if (payload.expected_version !== initiative.version) {
        return conflict("Conflito de versão: a iniciativa mudou desde a última leitura.");
      }
      const allowed = ALLOWED_TRANSITIONS[initiative.status as string] ?? [];
      if (!allowed.includes(payload.target_status ?? "")) {
        return conflict(`Transição inválida de ${initiative.status} para ${payload.target_status}.`);
      }
      if (
        payload.target_status === "READY_FOR_DELIVERY" &&
        ((initiative.readiness_score as number | null) ?? 0) < READINESS_MIN_SCORE
      ) {
        return conflict("A Readiness exige um score mínimo para Pronto para Entrega.");
      }
      initiative.status = payload.target_status;
      initiative.version = (initiative.version as number) + 1;
      initiative.updated_at = now();
      return route.fulfill(json(initiative));
    }

    // --- Business Plan ---
    match = pathname.match(/^\/api\/v1\/initiatives\/([^/]+)\/business-plan$/);
    if (match && method === "GET") {
      const plan = state.businessPlans.find((item) => item.initiative_id === match?.[1]);
      if (!plan) return notFound("Business Plan não encontrado.");
      return route.fulfill(json(plan));
    }
    if (match && method === "PATCH") {
      const initiativeId = match[1];
      let plan = state.businessPlans.find((item) => item.initiative_id === initiativeId);
      const payload = (body ?? {}) as Record<string, unknown>;
      if (!plan) {
        plan = {
          id: nextId("bp"),
          initiative_id: initiativeId,
          workspace_id: workspaceId,
          rationale: "",
          what: null,
          why: null,
          where: null,
          when: null,
          who: null,
          how: null,
          how_much: null,
          metrics: [],
          risks: [],
          created_at: now(),
          updated_at: now(),
          version: 0,
        };
        state.businessPlans.unshift(plan);
      } else if (payload.expected_version !== plan.version) {
        return conflict("Conflito de versão: o Business Plan mudou desde a última leitura.");
      }
      for (const key of ["rationale", "what", "why", "where", "when", "who", "how", "how_much"] as const) {
        if (typeof payload[key] === "string") plan[key] = payload[key];
      }
      if (Array.isArray(payload.metrics)) plan.metrics = payload.metrics;
      if (Array.isArray(payload.risks)) plan.risks = payload.risks;
      plan.version = (plan.version as number) + 1;
      plan.updated_at = now();
      return route.fulfill(json(plan));
    }

    // --- Readiness jobs ---
    match = pathname.match(/^\/api\/v1\/initiatives\/([^/]+)\/readiness-assessment-jobs$/);
    if (match && method === "POST") {
      const initiative = state.initiatives.find((item) => item.id === match?.[1]);
      if (!initiative) return notFound("Iniciativa não encontrada.");
      const job = {
        job_id: nextId("job"),
        state: "PENDING",
        idempotency_key: request.headers()["x-idempotency-key"] ?? "",
        correlation_id: request.headers()["correlation-id"] ?? nextId("corr"),
        retry_count: 0,
        error: null,
        assessment_id: null,
        initiative_id: match[1],
      };
      jobs.push(job);
      return route.fulfill(json(job, 201));
    }
    match = pathname.match(/^\/api\/v1\/readiness-assessment-jobs\/([^/]+)$/);
    if (match && method === "GET") {
      const job = jobs.find((item) => item.job_id === match?.[1]);
      if (!job) return notFound("Job de revisão não encontrado.");
      const polls = (jobPolls.get(job.job_id as string) ?? 0) + 1;
      jobPolls.set(job.job_id as string, polls);
      if (polls >= jobPollsToFinish) {
        if (jobOutcome === "fail") {
          job.state = "FAILED";
          job.error = "O provedor de IA não respondeu a tempo.";
        } else {
          const assessment = createAssessment(job.initiative_id as string);
          job.state = "SUCCEEDED";
          job.assessment_id = assessment.id;
        }
      } else {
        job.state = "RUNNING";
      }
      return route.fulfill(json(job));
    }
    match = pathname.match(/^\/api\/v1\/readiness-assessment-jobs\/([^/]+)\/retry$/);
    if (match && method === "POST") {
      const job = jobs.find((item) => item.job_id === match?.[1]);
      if (!job) return notFound("Job de revisão não encontrado.");
      job.state = "PENDING";
      job.error = null;
      job.assessment_id = null;
      job.retry_count = (job.retry_count as number) + 1;
      jobPolls.set(job.job_id as string, 0);
      return route.fulfill(json(job));
    }

    // --- Assessments ---
    match = pathname.match(/^\/api\/v1\/readiness-assessments\/([^/]+)$/);
    if (match && method === "GET") {
      const assessment = state.assessments.find((item) => item.id === match?.[1]);
      if (!assessment) return notFound("Assessment não encontrado.");
      return route.fulfill(json(assessment));
    }
    match = pathname.match(/^\/api\/v1\/initiatives\/([^/]+)\/readiness-assessments$/);
    if (match && method === "GET") {
      return route.fulfill(
        json(state.assessments.filter((item) => item.initiative_id === match?.[1])),
      );
    }

    // --- Proposals ---
    if (pathname === "/api/v1/proposals" && method === "GET") {
      let items = state.proposals;
      const status = url.searchParams.get("status");
      const initiativeId = url.searchParams.get("initiative_id");
      if (status) items = items.filter((item) => item.status === status);
      if (initiativeId) items = items.filter((item) => item.initiative_id === initiativeId);
      return route.fulfill(json(items));
    }
    if (pathname === "/api/v1/proposals" && method === "POST") {
      const payload = body as {
        initiative_id?: string;
        assessment_id?: string;
        changes?: Record<string, unknown>;
        expected_initiative_version?: number;
      };
      const initiative = state.initiatives.find((item) => item.id === payload?.initiative_id);
      if (!initiative) return notFound("Iniciativa não encontrada.");
      if (
        payload?.expected_initiative_version !== undefined &&
        payload.expected_initiative_version !== initiative.version
      ) {
        return conflict("Proposta obsoleta: a iniciativa mudou de versão. Atualize e tente novamente.");
      }
      const proposal = {
        id: nextId("prp"),
        initiative_id: payload?.initiative_id ?? "",
        assessment_id: payload?.assessment_id ?? "",
        changes: payload?.changes ?? {},
        expected_initiative_version: payload?.expected_initiative_version ?? initiative.version,
        status: "PENDING",
        created_by: "tester",
        business_document: {
          title: "Proposta de atualização de prontidão",
          questions: [],
          manual_content: "",
        },
        decided_by: null,
        decided_at: null,
        decision_reason: null,
        created_at: now(),
        updated_at: now(),
      };
      state.proposals.unshift(proposal);
      return route.fulfill(json(proposal, 201));
    }
    match = pathname.match(/^\/api\/v1\/initiatives\/([^/]+)\/readiness-assessments\/([^/]+)\/proposals$/);
    if (match && method === "GET") {
      return route.fulfill(
        json(
          state.proposals.filter(
            (item) => item.initiative_id === match?.[1] && item.assessment_id === match?.[2],
          ),
        ),
      );
    }
    match = pathname.match(/^\/api\/v1\/initiatives\/([^/]+)\/proposals$/);
    if (match && method === "GET") {
      let items = state.proposals.filter((item) => item.initiative_id === match?.[1]);
      const status = url.searchParams.get("status");
      if (status) items = items.filter((item) => item.status === status);
      return route.fulfill(json(items));
    }
    match = pathname.match(/^\/api\/v1\/proposals\/([^/]+)\/(approve|reject)$/);
    if (match && method === "POST") {
      // RN-001/RN-007: decisões de propostas exigem papel de aprovação
      // (mesma resposta do backend: authorization.require_roles → 403 "Insufficient role").
      const canApprove = ["ADMIN", "PRODUCT_MANAGER"].some((role) => apiRoles.includes(role));
      if (!canApprove) {
        return route.fulfill(
          json({ detail: "Insufficient role" }, 403),
        );
      }
      const proposal = state.proposals.find((item) => item.id === match?.[1]);
      if (!proposal) return notFound("Proposta não encontrada.");
      if (proposal.status !== "PENDING") {
        return conflict("Proposta já decidida.");
      }
      const decision = match[2] as "approve" | "reject";
      const payload = (body ?? {}) as { decision_reason?: string };
      proposal.status = decision === "approve" ? "APPROVED" : "REJECTED";
      proposal.decided_by = "tester";
      proposal.decided_at = now();
      proposal.decision_reason = payload.decision_reason ?? null;
      proposal.updated_at = now();
      if (decision === "approve") {
        const initiative = state.initiatives.find((item) => item.id === proposal.initiative_id);
        const changes = (proposal.changes ?? {}) as Record<string, unknown>;
        if (initiative) {
          if (typeof changes.readiness_score === "number") initiative.readiness_score = changes.readiness_score;
          if (typeof changes.readiness_confidence === "number") initiative.readiness_confidence = changes.readiness_confidence;
          initiative.version = (initiative.version as number) + 1;
          initiative.updated_at = now();
        }
      }
      return route.fulfill(json(proposal));
    }

    // --- Audit ---
    if (pathname === "/api/v1/audit-events" && method === "GET") {
      // SDD: AC-AI-014 (correção M-1) — sem `workspace_id` na query, o backend
      // opera em modo tenant-scoped (eventos do tenant, incluindo
      // `workspace_id=""`); o mock reflete essa semântica em vez de filtrar
      // sempre pelo workspace (o filtro anterior mascarava a lacuna).
      const workspaceParam = url.searchParams.get("workspace_id");
      let items = workspaceParam
        ? state.auditEvents.filter((item) => item.workspace_id === workspaceParam)
        : [...state.auditEvents];
      const initiativeId = url.searchParams.get("initiative_id");
      // SDD: REQ-P1-011 — filtro por recurso com igualdade exata, como o
      // backend (shared/audit/repository.py: match exato em `resource`).
      const resource = url.searchParams.get("resource");
      if (resource) items = items.filter((item) => item.resource === resource);
      // Semântica do backend: eventos da iniciativa casam por
      // resource/resource_id OU metadata.initiative_id (repository.py).
      if (initiativeId)
        items = items.filter(
          (item) =>
            (item.resource === "initiative" && item.resource_id === initiativeId) ||
            (item.metadata as Record<string, unknown> | undefined)?.initiative_id === initiativeId,
        );
      return route.fulfill(json({ items, next_cursor: null }));
    }

    // --- Workspaces ---
    if (pathname === "/api/v1/workspaces" && method === "POST") {
      const workspace = { id: nextId("ws"), ...(body as Record<string, unknown>) };
      return route.fulfill(json(workspace, 201));
    }

    return notFound(`Endpoint não mockado: ${method} ${pathname}`);
  });

  return {
    workspaceId,
    state,
    requests,
    urls: fullUrls,
    calls: (prefix) => requests.filter((entry) => entry.startsWith(prefix)),
    route: (pattern, handler) => {
      dynamic.set(pattern, handler);
    },
  };
}