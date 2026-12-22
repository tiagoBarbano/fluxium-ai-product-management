import asyncio
from collections import defaultdict

import pytest

from app.config.settings import Settings
from app.features.readiness.domain.entities import DIMENSION_WEIGHTS
from app.shared.jobs import InMemoryJobStore, JobRecord
from app.workers import readiness_worker
from app.workers.readiness_worker import run_once


class FakeReadinessService:
    def __init__(self) -> None:
        self.processed: list[str] = []

    async def run_claimed(self, job_id: str) -> None:
        await asyncio.sleep(0)
        self.processed.append(job_id)


@pytest.mark.asyncio
async def test_run_once_claims_a_job_only_once_when_workers_race() -> None:
    store = InMemoryJobStore()
    job = await store.create(JobRecord(
        name="readiness-assessment",
        payload={"tenant_id": "tenant-1"},
        idempotency_key="worker-race",
        correlation_id="corr-worker",
    ))
    first_service = FakeReadinessService()
    second_service = FakeReadinessService()

    processed = await asyncio.gather(
        run_once(
            store=store,
            service=first_service,  # type: ignore[arg-type]
            owner="worker-a",
        ),
        run_once(
            store=store,
            service=second_service,  # type: ignore[arg-type]
            owner="worker-b",
        ),
    )

    assert processed == [1, 0]
    assert first_service.processed + second_service.processed == [job.id]


def test_build_service_injects_configured_weights_and_audit(monkeypatch) -> None:
    # Achados REQUIRED #1/#3 da revisão independente: o caminho de job deve
    # usar os mesmos pesos configuráveis e a auditoria do caminho síncrono
    # (spec 18.1.2 e NFR-MVP-002).
    custom_weights = {dimension: 0.125 for dimension in DIMENSION_WEIGHTS}
    settings = Settings(
        identity_jwt_secret="test-identity-secret-with-at-least-32-bytes",
        readiness_dimension_weights=custom_weights,
    )
    monkeypatch.setattr(readiness_worker, "get_database", lambda: defaultdict(lambda: None))
    monkeypatch.setattr(readiness_worker, "get_settings", lambda: settings)

    built = readiness_worker.build_service(InMemoryJobStore())

    assert built._assessments._weights == custom_weights
    assert built._assessments._audit is not None