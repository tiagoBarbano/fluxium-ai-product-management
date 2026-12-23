# SDD: REQ-AI-001, REQ-AI-002, REQ-AI-003, REQ-AI-004, REQ-AI-005, REQ-AI-009,
# REQ-AI-013, AC-AI-002
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from ...config.settings import get_settings
from ...database.mongo import get_database
from ...shared.audit.repository import MongoAuditRepository
from ...shared.audit.service import AuditService
from ...shared.auth.auth_model import IdentityClaims, UserRole
from ...shared.auth.authorization import require_roles
from .crypto import AIKeysNotConfiguredError, APIKeyCipher
from .errors import (
    AIProviderDuplicateNameError,
    AIProviderInvalidKeyError,
    AIProviderNotFoundError,
    AIProviderNotActiveError,
    AIProviderValidationError,
)
from .repository import MongoAIProviderRepository
from .schemas.requests import CreateAIProviderRequest, UpdateAIProviderRequest
from .schemas.responses import AIProviderResponse, TestConnectionResponse
from .service import AIProviderService


router = APIRouter(prefix="/ai-providers", tags=["ai-providers"])
# SDD: REQ-AI-001..005, REQ-AI-009, AC-AI-002 — gestão restrita a ADMIN; o
# escopo é sempre o tenant dos claims, nunca parâmetro do cliente (D11).
admin_dependency = require_roles(UserRole.ADMIN)


def get_ai_provider_service() -> AIProviderService:
    database = get_database()
    settings = get_settings()
    try:
        # SDD: REQ-AI-007, NFR-AI-001 — fail-closed: sem a chave-mestra, a
        # operação de cadastro falha com erro tipado (nenhuma escrita em claro).
        cipher = APIKeyCipher(settings.ai_keys_secret)
    except AIKeysNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI provider keys are not configured",
        ) from exc
    return AIProviderService(
        MongoAIProviderRepository(
            providers=database["ai_providers"],
            selections=database["ai_provider_selections"],
        ),
        cipher,
        audit=AuditService(MongoAuditRepository(database["audit_events"])),
    )


# SDD: REQ-AI-001, AC-AI-001 (listagem isolada por tenant, sem chave em claro);
# SEC-006 (limite explícito, máx. 200 — padrão SEC-004 da F1).
@router.get("", response_model=list[AIProviderResponse])
async def list_providers(
    limit: int = Query(default=50, ge=1, le=200),
    principal: IdentityClaims = Depends(admin_dependency),
    service: AIProviderService = Depends(get_ai_provider_service),
) -> list[AIProviderResponse]:
    return await service.list_providers(principal.tenant_id, limit=limit)


# SDD: REQ-AI-002, AC-AI-003/AC-AI-008 (409 duplicado; 422 kind/base_url/api_key).
@router.post("", response_model=AIProviderResponse, status_code=status.HTTP_201_CREATED)
async def create_provider(
    request: CreateAIProviderRequest,
    principal: IdentityClaims = Depends(admin_dependency),
    service: AIProviderService = Depends(get_ai_provider_service),
) -> AIProviderResponse:
    try:
        return await service.create_provider(principal.tenant_id, request, principal.subject)
    except AIProviderDuplicateNameError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except (AIProviderValidationError, AIProviderInvalidKeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# SDD: REQ-AI-003, AC-AI-004 (alteração auditada; SEC-008 — 404 opaco cross-tenant).
@router.patch("/{provider_id}", response_model=AIProviderResponse)
async def update_provider(
    provider_id: str = Path(min_length=1, max_length=100),
    request: UpdateAIProviderRequest = ...,
    principal: IdentityClaims = Depends(admin_dependency),
    service: AIProviderService = Depends(get_ai_provider_service),
) -> AIProviderResponse:
    try:
        return await service.update_provider(
            principal.tenant_id, provider_id, request, principal.subject
        )
    except AIProviderNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AIProviderDuplicateNameError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except (AIProviderValidationError, AIProviderInvalidKeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# SDD: REQ-AI-004, AC-AI-005 (desativação sem DELETE/exclusão física).
@router.post("/{provider_id}/deactivate", response_model=AIProviderResponse)
async def deactivate_provider(
    provider_id: str = Path(min_length=1, max_length=100),
    principal: IdentityClaims = Depends(admin_dependency),
    service: AIProviderService = Depends(get_ai_provider_service),
) -> AIProviderResponse:
    try:
        return await service.deactivate_provider(
            principal.tenant_id, provider_id, principal.subject
        )
    except AIProviderNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# SDD: REQ-AI-005, RN-AI-001, AC-AI-006 (seleção única; provedor inativo → 409).
@router.post("/{provider_id}/select", response_model=AIProviderResponse)
async def select_provider(
    provider_id: str = Path(min_length=1, max_length=100),
    principal: IdentityClaims = Depends(admin_dependency),
    service: AIProviderService = Depends(get_ai_provider_service),
) -> AIProviderResponse:
    try:
        return await service.select_provider(principal.tenant_id, provider_id, principal.subject)
    except AIProviderNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AIProviderNotActiveError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


# SDD: REQ-AI-009, AC-AI-010 (teste de conexão; sem alterar estado; sem credencial).
@router.post("/{provider_id}/test-connection", response_model=TestConnectionResponse)
async def test_connection(
    provider_id: str = Path(min_length=1, max_length=100),
    principal: IdentityClaims = Depends(admin_dependency),
    service: AIProviderService = Depends(get_ai_provider_service),
) -> TestConnectionResponse:
    try:
        return await service.test_connection(
            principal.tenant_id, provider_id, principal.subject
        )
    except AIProviderNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc