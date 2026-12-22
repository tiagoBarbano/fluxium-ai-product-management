# SDD: REQ-MVP-006, REQ-MVP-007
from fastapi import APIRouter, Depends, HTTPException, Path, status

from ...config.settings import get_settings
from ...database.mongo import get_database
from ...shared.audit.repository import MongoAuditRepository
from ...shared.audit.service import AuditService
from ...shared.auth import IdentityClaims, UserRole
from ...shared.auth.authorization import require_roles
from ..business_problems.repository import MongoBusinessProblemRepository
from ..evidence.repository import MongoHypothesisReferenceRepository
from ..okrs.repository import MongoObjectiveRepository
from ..opportunities.repository import MongoOpportunityRepository
from ..products.repository import MongoProductRepository
from ..readiness.repository import MongoReadinessAssessmentRepository
from .repository import MongoInitiativeRepository
from .schemas.requests import CreateInitiativeRequest, TransitionInitiativeStatusRequest, UpdateInitiativeRequest
from .schemas.responses import InitiativeResponse
from .service import InitiativeAccessError, InitiativeConflictError, InitiativeNotFoundError, InitiativeReferenceError, InitiativeService


router = APIRouter(tags=["initiatives"])
write_roles = require_roles(UserRole.ADMIN, UserRole.PRODUCT_MANAGER, UserRole.CONTRIBUTOR)
read_roles = require_roles(UserRole.ADMIN, UserRole.PRODUCT_MANAGER, UserRole.CONTRIBUTOR, UserRole.VIEWER)


def get_initiative_service() -> InitiativeService:
    database = get_database()
    settings = get_settings()
    return InitiativeService(
        MongoInitiativeRepository(database["initiatives"]),
        MongoProductRepository(database["products"]),
        MongoOpportunityRepository(database["opportunities"]),
        MongoBusinessProblemRepository(database["business_problems"]),
        MongoHypothesisReferenceRepository(database["hypotheses"]),
        MongoObjectiveRepository(database["objectives"]),
        readiness=MongoReadinessAssessmentRepository(database["assessments"], database["initiatives"]),
        min_readiness_score=settings.readiness_min_score,
        audit=AuditService(MongoAuditRepository(database["audit_events"])),
    )


@router.post("/opportunities/{opportunity_id}/initiatives", response_model=InitiativeResponse, status_code=status.HTTP_201_CREATED)
async def create_initiative(
    request: CreateInitiativeRequest,
    opportunity_id: str = Path(min_length=1, max_length=100),
    principal: IdentityClaims = Depends(write_roles),
    service: InitiativeService = Depends(get_initiative_service),
) -> InitiativeResponse:
    try:
        return InitiativeResponse.from_entity(await service.create(opportunity_id, request, principal.tenant_id, principal.workspace_ids, principal.subject))
    except InitiativeReferenceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InitiativeAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except InitiativeConflictError as exc:
        # SDD: REQ-P1-010, AC-P1-011 — conflito otimista na auto-transição da
        # Opportunity aborta a criação da Initiative com 409.
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/initiatives/{initiative_id}", response_model=InitiativeResponse)
async def get_initiative(
    initiative_id: str = Path(min_length=1, max_length=100),
    principal: IdentityClaims = Depends(read_roles),
    service: InitiativeService = Depends(get_initiative_service),
) -> InitiativeResponse:
    try:
        return InitiativeResponse.from_entity(await service.get(initiative_id, principal.tenant_id, principal.workspace_ids))
    except InitiativeNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InitiativeAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.get("/products/{product_id}/initiatives", response_model=list[InitiativeResponse])
async def list_product_initiatives(
    product_id: str = Path(min_length=1, max_length=100),
    principal: IdentityClaims = Depends(read_roles),
    service: InitiativeService = Depends(get_initiative_service),
) -> list[InitiativeResponse]:
    try:
        return [InitiativeResponse.from_entity(item) for item in await service.list_by_product(product_id, principal.tenant_id, principal.workspace_ids)]
    except InitiativeReferenceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InitiativeAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.patch("/initiatives/{initiative_id}", response_model=InitiativeResponse)
async def update_initiative(
    request: UpdateInitiativeRequest,
    initiative_id: str = Path(min_length=1, max_length=100),
    principal: IdentityClaims = Depends(write_roles),
    service: InitiativeService = Depends(get_initiative_service),
) -> InitiativeResponse:
    try:
        return InitiativeResponse.from_entity(
            await service.update(initiative_id, request, principal.tenant_id, principal.workspace_ids, principal.subject)
        )
    except InitiativeNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InitiativeReferenceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InitiativeAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except InitiativeConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post(
    "/initiatives/{initiative_id}/status-transitions",
    response_model=InitiativeResponse,
    status_code=status.HTTP_200_OK,
)
async def transition_initiative_status(
    request: TransitionInitiativeStatusRequest,
    initiative_id: str = Path(min_length=1, max_length=100),
    principal: IdentityClaims = Depends(write_roles),
    service: InitiativeService = Depends(get_initiative_service),
) -> InitiativeResponse:
    try:
        return InitiativeResponse.from_entity(
            await service.transition(initiative_id, request, principal.tenant_id, principal.workspace_ids, principal.subject)
        )
    except InitiativeNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InitiativeAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except InitiativeConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc