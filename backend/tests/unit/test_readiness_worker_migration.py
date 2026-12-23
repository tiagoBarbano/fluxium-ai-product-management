# SDD: REQ-AI-010, REQ-AI-011, REQ-AI-012, RN-AI-001, RN-AI-004, RN-AI-006,
# AC-AI-011, AC-AI-012, AC-AI-013, NFR-MVP-004, NFR-MVP-007
# Plano §5.1/§6/§7 (passo 6) — migração total dos consumidores (D10/A-9):
# worker e router resolvem o provedor EXCLUSIVAMENTE pelo cadastro por
# operação; cenários de transição (1)–(4) da Analysis §7 QO-003; escrita
# best-effort de uso (`ai_usage_records`) sem derrubar a operação.
import asyncio
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config.settings import Settings
from app.features.ai_gateway.domain.entities import ProviderGeneration
from app.features.ai_gateway.errors import AIProviderNotActiveError
from app.features.ai_gateway.fakes import FakeAIProvider
from app.features.ai_gateway.service import AIGatewayService
from app.features.ai_providers.crypto import APIKeyCipher
from app.features.ai_providers.registry import TenantProviderResolver
from app.features.readiness.async_service import ReadinessAssessmentJobService
from app.features.readiness.schemas.async_requests import CreateReadinessAssessmentJobRequest
from app.shared.jobs import InMemoryJobStore, JobService, JobState
from app.workers import readiness_worker
from app.workers.readiness_worker import run_once


_DIMENSIONS = [
    {"name": "problem", "score": 100, "justification": "Problem is explicit."},
    {"name": "evidence", "score": 90, "justification": "Evidence is documented."},
    {"name": "hypothesis", "score": 80, "justification": "Hypothesis is testable."},
    {"name": "value", "score": 70, "justification": "Value is described."},
    {"name": "kpi", "score": 60, "justification": "KPI is measurable."},
    {"name": "scope", "score": 50, "justification": "Scope is bounded."},
    {"name": "ux", "score": 40, "justification": "UX is partially defined."},
    {"name": "technical_discovery", "score": 30, "justification": "Discovery is partial."},
]


class FakeProviderRepository:
    # SDD: REQ-AI-011 — repositório fake do cadastro (seleção + documentos),
    # exercitando o `TenantProviderResolver` real sem MongoDB.
    def __init__(
        self,
        selections: dict[str, str] | None = None,
        documents: dict[str, dict] | None = None,
    ) -> None:
        self._selections = selections or {}
        self._documents = documents or {}

    async def find_in_use_provider_id(self, tenant_id: str) -> str | None:
        return self._selections.get(tenant_id)

    async def find_by_id(self, tenant_id: str, provider_id: str) -> dict | None:
        document = self._documents.get(provider_id)
        if document is None or document.get("tenant_id") != tenant_id:
            return None
        return document


class FakeAssessmentsService:
    # SDD: REQ-MVP-007 — fake mínimo do serviço de readiness usado pelo job.
    def __init__(self) -> None:
        self.assessments: list[SimpleNamespace] = []

    async def get_initiative_context(self, initiative_id, tenant_id, workspace_ids):
        return {"id": initiative_id, "title": "Improve onboarding", "objective": "Reduce friction"}

    async def create(
        self, initiative_id, request, tenant_id, workspace_ids, created_by, *, job_id=None, source_context=None
    ):
        assessment = SimpleNamespace(
            id=f"assessment-{len(self.assessments) + 1}",
            initiative_id=initiative_id,
            job_id=job_id,
        )
        self.assessments.append(assessment)
        return assessment

    async def find_id_by_job(self, job_id, tenant_id, workspace_ids):
        for assessment in self.assessments:
            if assessment.job_id == job_id:
                return assessment.id
        return None


class FakeUsageRecorder:
    # SDD: REQ-AI-010 — fake do gravador de uso; registra as operações ou
    # simula falha de gravação (best-effort — AC-AI-011).
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.records: list[dict] = []

    async def record_operation(self, **kwargs) -> None:
        if self.error is not None:
            raise self.error
        self.records.append(kwargs)


def _provider_document(tenant_id: str = "tenant-1", provider_id: str = "provider-1") -> dict:
    return {
        "id": provider_id,
        "tenant_id": tenant_id,
        "name": "ollama-default",
        "kind": "ollama",
        "base_url": "http://ollama:11434",
        "model": "qwen3:4b-instruct",
        "api_key_ciphertext": "ciphertext",
        "active": True,
    }


def _resolver(
    repository: FakeProviderRepository,
    generation: ProviderGeneration | None = None,
) -> tuple[TenantProviderResolver, FakeAIProvider]:
    provider = FakeAIProvider(
        generation
        or ProviderGeneration({"dimensions": _DIMENSIONS, "confidence": 0.8}, "fake", "test-model")
    )
    resolver = TenantProviderResolver(
        repository,
        APIKeyCipher("migration-test-secret-with-at-least-32-bytes"),
        provider_factory=lambda config: provider,
    )
    return resolver, provider


def _job_request() -> CreateReadinessAssessmentJobRequest:
    return CreateReadinessAssessmentJobRequest(
        context={"initiative": "Improve onboarding"},
        context_version="initiative-v3",
        prompt_version="readiness-v1",
        manual_content={"draft": "Keep this content"},
    )


def _job_service(
    gateway: AIGatewayService, assessments: FakeAssessmentsService | None = None
) -> tuple[ReadinessAssessmentJobService, InMemoryJobStore, FakeAssessmentsService]:
    store = InMemoryJobStore()
    assessments = assessments or FakeAssessmentsService()
    service = ReadinessAssessmentJobService(
        JobService(store), store, assessments, gateway
    )
    return service, store, assessments


# SDD: AC-AI-012, QO-003 cenário (1) — jobs PENDING enfileirados antes do corte
# são processados pelo código novo com resolução por cadastro: o tenant do
# payload resolve o provedor em uso e a operação usa o adapter do cadastro.
@pytest.mark.asyncio
async def test_pending_job_is_processed_with_registry_resolution() -> None:
    repository = FakeProviderRepository(
        selections={"tenant-1": "provider-1"},
        documents={"provider-1": _provider_document()},
    )
    resolver, provider = _resolver(repository)
    usage_recorder = FakeUsageRecorder()
    service, store, assessments = _job_service(
        AIGatewayService(resolver=resolver, usage_recorder=usage_recorder)
    )

    job = await service.submit(
        "initiative-1",
        _job_request(),
        tenant_id="tenant-1",
        workspace_ids={"workspace-1"},
        created_by="user-1",
        idempotency_key="tenant-1:req-migration-1",
        correlation_id="corr-migration-1",
    )

    assert await run_once(store=store, service=service, owner="migration-worker") == 1
    status = await service.get_status(job.job_id)

    assert status.state is JobState.SUCCEEDED
    # O adapter do cadastro foi usado (resolução por tenant, sem env/Ollama fixo).
    assert provider.commands[0].tenant_id == "tenant-1"
    assert len(assessments.assessments) == 1
    # SDD: REQ-AI-010, NFR-MVP-007 — uso registrado com correlation_id do job.
    assert usage_recorder.records == [
        {
            "tenant_id": "tenant-1",
            "provider": "fake",
            "model": "test-model",
            "operation": "Assess Product Readiness",
            "correlation_id": "corr-migration-1",
            "prompt_tokens": None,
            "completion_tokens": None,
        }
    ]


# SDD: AC-AI-012, QO-003 cenário (2) — jobs RUNNING no restart ficam órfãos
# até retry/manual: `run_once` enxerga apenas PENDING e não re-enfileira.
@pytest.mark.asyncio
async def test_running_job_is_orphaned_and_not_requeued_automatically() -> None:
    repository = FakeProviderRepository(
        selections={"tenant-1": "provider-1"},
        documents={"provider-1": _provider_document()},
    )
    resolver, _provider = _resolver(repository)
    service, store, assessments = _job_service(AIGatewayService(resolver=resolver))

    job = await service.submit(
        "initiative-1",
        _job_request(),
        tenant_id="tenant-1",
        workspace_ids={"workspace-1"},
        created_by="user-1",
        idempotency_key="tenant-1:req-migration-2",
        correlation_id="corr-migration-2",
    )
    # Simula worker que claimou o job e morreu: estado RUNNING no store.
    await service._jobs.transition(job.job_id, JobState.RUNNING)

    assert await run_once(store=store, service=service, owner="migration-worker") == 0
    orphan = await store.get(job.job_id)
    assert orphan.state is JobState.RUNNING
    # Sem re-enfileiramento automático: nenhuma avaliação criada, job segue
    # aguardando retry manual (router.py) ou o lease expirar.
    assert assessments.assessments == []
    assert await run_once(store=store, service=service, owner="migration-worker") == 0


# SDD: AC-AI-012, AC-AI-006, QO-003 cenário (3) — tenant sem provider
# configurado: falha tipada (RN-AI-004/NFR-MVP-004), job FAILED com motivo
# visível na gestão, SEM fallback para outro provedor; caminho manual
# (REQ-MVP-010) permanece disponível fora do job.
@pytest.mark.asyncio
async def test_tenant_without_provider_fails_job_with_typed_visible_error() -> None:
    repository = FakeProviderRepository()  # nenhuma seleção/documento
    resolver, provider = _resolver(repository)
    service, store, assessments = _job_service(AIGatewayService(resolver=resolver))

    job = await service.submit(
        "initiative-1",
        _job_request(),
        tenant_id="tenant-1",
        workspace_ids={"workspace-1"},
        created_by="user-1",
        idempotency_key="tenant-1:req-migration-3",
        correlation_id="corr-migration-3",
    )

    assert await run_once(store=store, service=service, owner="migration-worker") == 1
    status = await service.get_status(job.job_id)

    assert status.state is JobState.FAILED
    # Motivo visível na gestão (NFR-MVP-004); mensagem sem dados de outro tenant.
    assert status.error == "No active AI provider selected for this tenant"
    assert status.assessment_id is None
    assert assessments.assessments == []
    # Sem fallback: nenhum adapter foi construído/usado.
    assert provider.commands == []


# SDD: AC-AI-012, QO-003 cenário (3) — provedor selecionado DESATIVADO:
# falha tipada até nova seleção (RN-AI-004); a seleção não é apagada (RN-AI-007).
@pytest.mark.asyncio
async def test_deactivated_selected_provider_fails_job_typed() -> None:
    document = _provider_document()
    document["active"] = False
    repository = FakeProviderRepository(
        selections={"tenant-1": "provider-1"},
        documents={"provider-1": document},
    )
    resolver, provider = _resolver(repository)
    service, store, _assessments = _job_service(AIGatewayService(resolver=resolver))

    job = await service.submit(
        "initiative-1",
        _job_request(),
        tenant_id="tenant-1",
        workspace_ids={"workspace-1"},
        created_by="user-1",
        idempotency_key="tenant-1:req-migration-4",
        correlation_id="corr-migration-4",
    )

    assert await run_once(store=store, service=service, owner="migration-worker") == 1
    status = await service.get_status(job.job_id)

    assert status.state is JobState.FAILED
    assert status.error == "No active AI provider selected for this tenant"
    assert provider.commands == []


# SDD: AC-AI-011 — falha de gravação de uso NÃO derruba a operação de IA
# (best-effort, A-7): o job conclui com sucesso mesmo com o recorder quebrado.
@pytest.mark.asyncio
async def test_usage_recording_failure_does_not_break_the_job() -> None:
    repository = FakeProviderRepository(
        selections={"tenant-1": "provider-1"},
        documents={"provider-1": _provider_document()},
    )
    resolver, _provider = _resolver(repository)
    usage_recorder = FakeUsageRecorder(error=RuntimeError("mongo down"))
    service, store, assessments = _job_service(
        AIGatewayService(resolver=resolver, usage_recorder=usage_recorder)
    )

    job = await service.submit(
        "initiative-1",
        _job_request(),
        tenant_id="tenant-1",
        workspace_ids={"workspace-1"},
        created_by="user-1",
        idempotency_key="tenant-1:req-migration-5",
        correlation_id="corr-migration-5",
    )

    assert await run_once(store=store, service=service, owner="migration-worker") == 1
    status = await service.get_status(job.job_id)

    assert status.state is JobState.SUCCEEDED
    assert len(assessments.assessments) == 1
    assert usage_recorder.records == []


# SDD: AC-AI-012, D10/A-9 — corte no `build_service` do worker: o gateway não
# instancia mais `OllamaProvider` por env; passa a usar o resolver do cadastro.
# O cipher é lazy (NFR-AI-001): montar as dependências não falha sem
# `FLUXIUM_AI_KEYS_SECRET` (falha tipada apenas na primeira operação que a exigir).
def test_build_service_uses_registry_resolver_not_static_ollama(monkeypatch) -> None:
    settings = Settings(
        identity_jwt_secret="test-identity-secret-with-at-least-32-bytes",
    )
    monkeypatch.setattr(readiness_worker, "get_database", lambda: defaultdict(lambda: None))
    monkeypatch.setattr(readiness_worker, "get_settings", lambda: settings)

    built = readiness_worker.build_service(InMemoryJobStore())

    gateway = built._ai_gateway
    assert gateway._provider is None  # sem OllamaProvider estático por env
    assert gateway._resolver is not None  # resolução por cadastro
    assert gateway._usage_recorder is not None  # registro best-effort de uso


# SDD: AC-AI-012, A-8/R-4 — corte no router: `lru_cache` removido (instâncias
# novas por request) e gateway com resolver do cadastro (sem cache congelado).
def test_router_job_service_is_not_cached_and_uses_resolver(monkeypatch) -> None:
    from app.features.readiness import router as readiness_router

    settings = Settings(
        identity_jwt_secret="test-identity-secret-with-at-least-32-bytes",
        ai_keys_secret="router-test-secret-with-at-least-32-bytes",
    )
    monkeypatch.setattr(readiness_router, "get_database", lambda: defaultdict(lambda: None))
    monkeypatch.setattr(readiness_router, "get_settings", lambda: settings)

    class _FakeRedisStore:
        @classmethod
        def from_settings(cls, settings=None):
            return cls()

    monkeypatch.setattr(readiness_router, "RedisJobStore", _FakeRedisStore)

    first = readiness_router.get_readiness_assessment_job_service()
    second = readiness_router.get_readiness_assessment_job_service()

    # A-8/R-4: sem cache — cada chamada constrói dependências novas.
    assert first is not second
    gateway = first._ai_gateway
    assert gateway._provider is None
    assert gateway._resolver is not None
    assert gateway._usage_recorder is not None


# SDD: AC-AI-012 — verificação por grep de não regressão: nenhum consumidor
# (worker/router/async service) lê mais env Ollama ou instancia OllamaProvider
# como caminho de configuração após o corte (D10). As env vars mantêm apenas
# papel residual de seed (D14) — fora destes arquivos.
@pytest.mark.parametrize(
    "module_path",
    [
        "app/workers/readiness_worker.py",
        "app/features/readiness/router.py",
        "app/features/readiness/async_service.py",
        "app/features/readiness/service.py",
    ],
)
def test_consumers_have_no_ollama_env_or_provider_references(module_path: str) -> None:
    source = Path(__file__).resolve().parents[2].joinpath(module_path).read_text(encoding="utf-8")
    for forbidden in ("OllamaProvider", "ollama_base_url", "ollama_model", "FLUXIUM_OLLAMA"):
        assert forbidden not in source, f"{module_path} ainda referencia {forbidden!r} após o corte D10"