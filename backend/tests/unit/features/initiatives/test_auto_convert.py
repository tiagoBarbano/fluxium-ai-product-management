# SDD: REQ-P1-010, RN-P1-001, AC-P1-011 — transição automática de Opportunity
# para CONVERTED na criação de Initiative (somente quando QUALIFIED).
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.features.initiatives.domain.entities import Initiative
from app.features.initiatives.domain.enums import InitiativeStatus
from app.features.initiatives.router import get_initiative_service
from app.features.initiatives.schemas.requests import CreateInitiativeRequest
from app.features.initiatives.service import InitiativeConflictError, InitiativeService
from app.features.opportunities.domain.entities import Opportunity
from app.features.opportunities.domain.enums import OpportunityStatus
from app.features.opportunities.schemas.requests import UpdateOpportunityRequest
from app.features.opportunities.service import OpportunityService
from app.main import create_app
from app.shared.auth.auth_model import IdentityClaims, UserRole
from app.shared.auth.security import get_current_principal


class FakeInitiativeRepository:
    def __init__(self):
        self.item = None

    async def insert(self, tenant_id, initiative):
        self.item = initiative

    async def find_by_id(self, tenant_id, initiative_id):
        return self.item if self.item and self.item.id == initiative_id else None

    async def list_by_product(self, tenant_id, workspace_id, product_id):
        return [self.item] if self.item and self.item.product_id == product_id and self.item.workspace_id == workspace_id else []

    async def replace(self, tenant_id, initiative, expected_version):
        if self.item is None or self.item.version != expected_version + 1:
            return False
        self.item = initiative
        return True


class FakeOpportunityRepository:
    def __init__(self, status: OpportunityStatus = OpportunityStatus.QUALIFIED, replace_result: bool = True):
        self.opportunity = Opportunity(
            id="opportunity-1",
            product_id="product-1",
            title="Improve onboarding",
            description="Reduce friction in the onboarding flow.",
            status=status,
            workspace_id="workspace-1",
            created_by="owner-1",
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
            updated_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        self.replace_result = replace_result
        self.replacements: list[tuple[str, int]] = []

    async def find_by_id(self, tenant_id, opportunity_id):
        return self.opportunity if self.opportunity.id == opportunity_id else None

    async def replace(self, tenant_id, opportunity, expected_version):
        self.replacements.append((tenant_id, expected_version))
        if not self.replace_result:
            return False
        return True


class FakeProductRepository:
    async def find_by_id(self, tenant_id, product_id):
        return SimpleNamespace(id=product_id, workspace_id="workspace-1")


class FakeProblemRepository:
    async def find_by_id(self, tenant_id, workspace_ids, problem_id):
        return SimpleNamespace(id=problem_id, workspace_id="workspace-1", opportunity_id="opportunity-1", product_id="product-1")


class FakeHypothesisRepository:
    async def find_by_id(self, tenant_id, hypothesis_id):
        return SimpleNamespace(id=hypothesis_id, workspace_id="workspace-1", opportunity_id="opportunity-1")


class FakeObjectiveRepository:
    async def find_by_id(self, tenant_id, objective_id):
        return SimpleNamespace(id=objective_id, workspace_id="workspace-1", product_id="product-1")


class FakeAuditService:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def record(self, **kwargs):
        self.events.append(kwargs)


def _service(status: OpportunityStatus = OpportunityStatus.QUALIFIED, replace_result: bool = True, audit=None):
    opportunities = FakeOpportunityRepository(status=status, replace_result=replace_result)
    repository = FakeInitiativeRepository()
    service = InitiativeService(
        repository,
        FakeProductRepository(),
        opportunities,
        FakeProblemRepository(),
        FakeHypothesisRepository(),
        FakeObjectiveRepository(),
        audit=audit,
    )
    return repository, opportunities, service


def _request() -> CreateInitiativeRequest:
    return CreateInitiativeRequest(
        title="Improve onboarding",
        objective="Increase completed onboarding",
        scope="Guided onboarding flow",
    )


def _principal(role: UserRole) -> IdentityClaims:
    return IdentityClaims(
        subject="user-1",
        tenant_id="tenant-1",
        workspace_ids={"workspace-1"},
        roles={role},
    )


# --- AC-P1-011: QUALIFIED converte automaticamente, com histórico preservado ---


@pytest.mark.asyncio
async def test_opportunity_qualified_auto_converts_to_converted() -> None:
    # SDD: REQ-P1-010, RN-P1-001, AC-P1-011
    audit = FakeAuditService()
    repository, opportunities, service = _service(audit=audit)

    initiative = await service.create("opportunity-1", _request(), "tenant-1", {"workspace-1"}, "user-1")

    assert opportunities.opportunity.status is OpportunityStatus.CONVERTED
    assert opportunities.opportunity.version == 2
    # RN-007: a conversão não apaga o histórico da oportunidade.
    assert opportunities.opportunity.created_at == datetime(2026, 1, 1, tzinfo=UTC)
    assert opportunities.opportunity.created_by == "owner-1"
    assert opportunities.opportunity.title == "Improve onboarding"
    assert opportunities.opportunity.description == "Reduce friction in the onboarding flow."
    # Concorrência otimista: replace com a versão anterior ao touch().
    assert opportunities.replacements == [("tenant-1", 1)]
    assert repository.item is initiative
    assert initiative.status is InitiativeStatus.DRAFT


@pytest.mark.asyncio
async def test_auto_conversion_records_opportunity_converted_audit_event() -> None:
    # SDD: REQ-P1-010, NFR-MVP-002 — evento opportunity.converted auditado.
    audit = FakeAuditService()
    repository, _, service = _service(audit=audit)

    initiative = await service.create("opportunity-1", _request(), "tenant-1", {"workspace-1"}, "user-1")

    conversion_events = [event for event in audit.events if event["action"] == "opportunity.converted"]
    assert len(conversion_events) == 1
    event = conversion_events[0]
    assert event["resource"] == "opportunity"
    assert event["resource_id"] == "opportunity-1"
    assert event["before_version"] == 1
    assert event["after_version"] == 2
    assert event["metadata"] == {"auto": True, "initiative_id": initiative.id}
    assert event["actor"] == "user-1"
    assert event["workspace_id"] == "workspace-1"
    # O evento existente initiative.created permanece.
    assert any(event["action"] == "initiative.created" for event in audit.events)


@pytest.mark.asyncio
async def test_auto_conversion_without_audit_service_still_converts() -> None:
    # SDD: REQ-P1-010 — auditoria é opcional no serviço; a transição permanece.
    _, opportunities, service = _service()

    await service.create("opportunity-1", _request(), "tenant-1", {"workspace-1"}, "user-1")

    assert opportunities.opportunity.status is OpportunityStatus.CONVERTED


# --- RN-P1-001: demais estados mantêm o estado atual ---


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status",
    [
        OpportunityStatus.NEW,
        OpportunityStatus.DISCOVERY,
        OpportunityStatus.REJECTED,
        OpportunityStatus.CONVERTED,
    ],
)
async def test_opportunity_in_other_status_keeps_current_state(status: OpportunityStatus) -> None:
    # SDD: RN-P1-001 — nenhuma transição automática fora de QUALIFIED.
    audit = FakeAuditService()
    repository, opportunities, service = _service(status=status, audit=audit)

    initiative = await service.create("opportunity-1", _request(), "tenant-1", {"workspace-1"}, "user-1")

    assert opportunities.opportunity.status is status
    assert opportunities.replacements == []
    assert not [event for event in audit.events if event["action"] == "opportunity.converted"]
    assert repository.item is initiative


# --- AC-P1-011: conflito otimista aborta a criação (409, sem Initiative) ---


@pytest.mark.asyncio
async def test_optimistic_conflict_aborts_initiative_creation() -> None:
    # SDD: REQ-P1-010, AC-P1-011 — replace concorrente falho → conflito e
    # nenhuma Initiative criada.
    audit = FakeAuditService()
    repository, opportunities, service = _service(replace_result=False, audit=audit)

    with pytest.raises(InitiativeConflictError):
        await service.create("opportunity-1", _request(), "tenant-1", {"workspace-1"}, "user-1")

    assert repository.item is None
    assert opportunities.replacements == [("tenant-1", 1)]
    assert audit.events == []


def test_create_initiative_router_maps_conflict_to_409() -> None:
    # SDD: REQ-P1-010, AC-P1-011 — mapeamento HTTP do conflito otimista.
    class ConflictInitiativeService:
        async def create(self, opportunity_id, request, tenant_id, workspace_ids, created_by):
            raise InitiativeConflictError("Opportunity was updated by another request; retry Initiative creation")

    application = create_app()
    application.dependency_overrides[get_current_principal] = lambda: _principal(UserRole.PRODUCT_MANAGER)
    application.dependency_overrides[get_initiative_service] = ConflictInitiativeService

    response = TestClient(application).post(
        "/api/v1/opportunities/opportunity-1/initiatives",
        json={"title": "Improve onboarding", "objective": "Increase completed onboarding", "scope": "Guided onboarding flow"},
    )

    assert response.status_code == 409
    assert "another request" in response.json()["detail"]


def test_create_initiative_router_returns_created_initiative() -> None:
    # SDD: REQ-P1-010 — caminho de sucesso permanece 201 após o bloco novo.
    class CreatedInitiativeService:
        async def create(self, opportunity_id, request, tenant_id, workspace_ids, created_by):
            return Initiative.create(
                workspace_id="workspace-1",
                product_id="product-1",
                opportunity_id=opportunity_id,
                title=request.title,
                objective=request.objective,
                scope=request.scope,
                created_by=created_by,
            )

    application = create_app()
    application.dependency_overrides[get_current_principal] = lambda: _principal(UserRole.PRODUCT_MANAGER)
    application.dependency_overrides[get_initiative_service] = CreatedInitiativeService

    response = TestClient(application).post(
        "/api/v1/opportunities/opportunity-1/initiatives",
        json={"title": "Improve onboarding", "objective": "Increase completed onboarding", "scope": "Guided onboarding flow"},
    )

    assert response.status_code == 201
    assert response.json()["opportunity_id"] == "opportunity-1"


# --- AC-P1-011: atualização manual de estado permanece disponível ---


@pytest.mark.asyncio
async def test_manual_status_update_remains_available() -> None:
    # SDD: REQ-P1-010 — a mudança é aditiva; o caminho manual não foi removido.
    opportunities = FakeOpportunityRepository(status=OpportunityStatus.QUALIFIED)
    service = OpportunityService(opportunities, FakeProductRepository(), FakeObjectiveRepository())

    updated = await service.update(
        "opportunity-1",
        UpdateOpportunityRequest(status=OpportunityStatus.CONVERTED, expected_version=1),
        "tenant-1",
        {"workspace-1"},
    )

    assert updated.status is OpportunityStatus.CONVERTED
    assert updated.version == 2
    assert opportunities.replacements == [("tenant-1", 1)]