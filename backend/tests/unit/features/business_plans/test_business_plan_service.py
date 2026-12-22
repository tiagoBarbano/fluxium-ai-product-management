import pytest

from app.features.business_plans.domain.entities import BusinessPlan, BusinessPlanVersionConflict
from app.features.business_plans.domain.models import InitiativeReference
from app.features.business_plans.schemas.requests import UpdateBusinessPlanRequest
from app.features.business_plans.service import (
    BusinessPlanAccessError,
    BusinessPlanInitiativeNotFoundError,
    BusinessPlanService,
)


class FakeBusinessPlanRepository:
    def __init__(self, initiative: InitiativeReference | None) -> None:
        self.initiative = initiative
        self.plan: BusinessPlan | None = None

    async def find_initiative(self, tenant_id: str, initiative_id: str) -> InitiativeReference | None:
        return self.initiative if tenant_id == "tenant-1" and self.initiative and self.initiative.id == initiative_id else None

    async def find_by_initiative(self, tenant_id: str, workspace_ids: set[str], initiative_id: str) -> BusinessPlan | None:
        return self.plan if self.plan and self.plan.initiative_id == initiative_id and self.plan.workspace_id in workspace_ids else None

    async def insert(self, tenant_id: str, plan: BusinessPlan) -> None:
        self.plan = plan

    async def replace(self, tenant_id: str, plan: BusinessPlan, expected_version: int) -> bool:
        if self.plan is None or self.plan.version != expected_version + 1:
            return False
        self.plan = plan
        return True


def make_service(audit=None) -> tuple[BusinessPlanService, FakeBusinessPlanRepository]:
    repository = FakeBusinessPlanRepository(InitiativeReference("initiative-1", "workspace-1"))
    return BusinessPlanService(repository, audit=audit), repository


@pytest.mark.asyncio
async def test_deve_criar_business_plan_para_initiative_existente() -> None:
    service, repository = make_service()

    plan = await service.update(
        "initiative-1",
        UpdateBusinessPlanRequest(expected_version=0, rationale="Reduce claim handling time", metrics=["time to resolution"]),
        "tenant-1",
        {"workspace-1"},
        "user-1",
    )

    assert plan.workspace_id == "workspace-1"
    assert plan.version == 1
    assert repository.plan is plan


@pytest.mark.asyncio
async def test_deve_rejeitar_initiative_inexistente_e_workspace_nao_autorizado() -> None:
    service, _ = make_service()

    with pytest.raises(BusinessPlanInitiativeNotFoundError):
        await service.get("missing", "tenant-1", {"workspace-1"})
    with pytest.raises(BusinessPlanAccessError):
        await service.get("initiative-1", "tenant-1", {"workspace-other"})


@pytest.mark.asyncio
async def test_deve_aplicar_conflito_otimista_no_update() -> None:
    service, _ = make_service()
    await service.update(
        "initiative-1", UpdateBusinessPlanRequest(expected_version=0, rationale="Initial rationale"), "tenant-1", {"workspace-1"}, "user-1"
    )

    with pytest.raises(BusinessPlanVersionConflict):
        await service.update(
            "initiative-1", UpdateBusinessPlanRequest(expected_version=0, rationale="Stale update"), "tenant-1", {"workspace-1"}, "user-1"
        )


class FakeAuditRecorder:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def record(self, **kwargs) -> None:
        self.events.append(kwargs)


@pytest.mark.asyncio
async def test_deve_registrar_evento_de_auditoria_na_criacao() -> None:
    # §12.4/AC-MVP-012: 5W2H versionado e auditável (achado REQUIRED da revisão independente).
    audit = FakeAuditRecorder()
    service, _ = make_service(audit=audit)

    await service.update(
        "initiative-1",
        UpdateBusinessPlanRequest(expected_version=0, rationale="Initial rationale"),
        "tenant-1",
        {"workspace-1"},
        "user-1",
    )

    assert len(audit.events) == 1
    event = audit.events[0]
    assert event["action"] == "business_plan.created"
    assert event["resource"] == "business_plan"
    assert event["actor"] == "user-1"
    assert event["tenant_id"] == "tenant-1"
    assert event["workspace_id"] == "workspace-1"
    assert event["before_version"] is None
    assert event["after_version"] == 1
    assert event["metadata"] == {"initiative_id": "initiative-1"}


@pytest.mark.asyncio
async def test_deve_registrar_evento_de_auditoria_na_atualizacao() -> None:
    audit = FakeAuditRecorder()
    service, _ = make_service(audit=audit)
    await service.update(
        "initiative-1", UpdateBusinessPlanRequest(expected_version=0, rationale="Initial rationale"), "tenant-1", {"workspace-1"}, "user-1"
    )

    await service.update(
        "initiative-1", UpdateBusinessPlanRequest(expected_version=1, rationale="Updated rationale"), "tenant-1", {"workspace-1"}, "user-2"
    )

    assert [event["action"] for event in audit.events] == ["business_plan.created", "business_plan.updated"]
    updated = audit.events[1]
    assert updated["actor"] == "user-2"
    assert updated["before_version"] == 1
    assert updated["after_version"] == 2


@pytest.mark.asyncio
async def test_nao_registra_auditoria_quando_service_sem_audit() -> None:
    service, _ = make_service()

    await service.update(
        "initiative-1", UpdateBusinessPlanRequest(expected_version=0, rationale="Initial rationale"), "tenant-1", {"workspace-1"}, "user-1"
    )