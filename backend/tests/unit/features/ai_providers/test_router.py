# SDD: REQ-AI-001..005, REQ-AI-009, AC-AI-002, AC-AI-003
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.features.ai_providers.errors import (
    AIProviderDuplicateNameError,
    AIProviderInvalidKeyError,
    AIProviderNotFoundError,
    AIProviderNotActiveError,
    AIProviderValidationError,
)
from app.features.ai_providers.router import get_ai_provider_service
from app.features.ai_providers.schemas.responses import (
    AIProviderResponse,
    TestConnectionResponse,
)
from app.main import create_app
from app.shared.auth.auth_model import IdentityClaims, UserRole
from app.shared.auth.security import get_current_principal

API_PREFIX = "/api/v1/ai-providers"


def _principal(role: UserRole) -> IdentityClaims:
    return IdentityClaims(
        subject="admin-1",
        tenant_id="tenant-1",
        workspace_ids=frozenset(),
        roles=frozenset({role}),
    )


def _provider_response() -> AIProviderResponse:
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    return AIProviderResponse(
        id="provider-1",
        name="provedor-teste",
        kind="anthropic",
        base_url="https://api.anthropic.com",
        model="claude-sonnet",
        active=True,
        in_use=False,
        api_key_masked="sk-***",
        created_at=now,
        updated_at=now,
        created_by="admin-1",
        updated_by="admin-1",
    )


class FakeProviderService:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def list_providers(self, tenant_id: str, limit: int = 50) -> list[AIProviderResponse]:
        self.calls.append(("list", (tenant_id, limit)))
        if self.error is not None:
            raise self.error
        return [_provider_response()]

    async def create_provider(self, tenant_id: str, request: Any, actor: str) -> AIProviderResponse:
        self.calls.append(("create", (tenant_id, request.name, actor)))
        if self.error is not None:
            raise self.error
        return _provider_response()

    async def update_provider(self, tenant_id: str, provider_id: str, request: Any, actor: str) -> AIProviderResponse:
        self.calls.append(("update", (tenant_id, provider_id)))
        if self.error is not None:
            raise self.error
        return _provider_response()

    async def deactivate_provider(self, tenant_id: str, provider_id: str, actor: str) -> AIProviderResponse:
        self.calls.append(("deactivate", (tenant_id, provider_id)))
        if self.error is not None:
            raise self.error
        return _provider_response()

    async def select_provider(self, tenant_id: str, provider_id: str, actor: str) -> AIProviderResponse:
        self.calls.append(("select", (tenant_id, provider_id)))
        if self.error is not None:
            raise self.error
        return _provider_response()

    async def test_connection(self, tenant_id: str, provider_id: str, actor: str) -> TestConnectionResponse:
        self.calls.append(("test_connection", (tenant_id, provider_id)))
        if self.error is not None:
            raise self.error
        return TestConnectionResponse(ok=True, reason="ok")


def _client(role: UserRole, service: FakeProviderService) -> TestClient:
    application = create_app()
    application.dependency_overrides[get_current_principal] = lambda: _principal(role)
    application.dependency_overrides[get_ai_provider_service] = lambda: service
    return TestClient(application)


_OPERATIONS = [
    ("GET", API_PREFIX, None),
    ("POST", API_PREFIX, {"name": "p", "kind": "ollama", "base_url": "http://ollama:11434", "model": "m", "api_key": "local-not-required"}),
    ("PATCH", f"{API_PREFIX}/provider-1", {"model": "novo"}),
    ("POST", f"{API_PREFIX}/provider-1/deactivate", None),
    ("POST", f"{API_PREFIX}/provider-1/select", None),
    ("POST", f"{API_PREFIX}/provider-1/test-connection", None),
]


# SDD: AC-AI-002 — não-ADMIN rejeitado (403) nas 6 operações (padrão require_roles).
@pytest.mark.parametrize("role", [UserRole.PRODUCT_MANAGER, UserRole.CONTRIBUTOR, UserRole.VIEWER])
@pytest.mark.parametrize(("method", "path", "payload"), _OPERATIONS)
def test_non_admin_is_rejected_on_all_operations(role: UserRole, method: str, path: str, payload: dict | None) -> None:
    client = _client(role, FakeProviderService())

    response = client.request(method, path, json=payload)

    assert response.status_code == 403


# SDD: REQ-AI-001..005 — ADMIN alcança as operações com o tenant dos claims.
def test_admin_can_use_all_operations() -> None:
    service = FakeProviderService()
    client = _client(UserRole.ADMIN, service)

    assert client.get(API_PREFIX).status_code == 200
    assert client.post(API_PREFIX, json=_OPERATIONS[1][2]).status_code == 201
    assert client.patch(f"{API_PREFIX}/provider-1", json={"model": "novo"}).status_code == 200
    assert client.post(f"{API_PREFIX}/provider-1/deactivate").status_code == 200
    assert client.post(f"{API_PREFIX}/provider-1/select").status_code == 200
    assert client.post(f"{API_PREFIX}/provider-1/test-connection").status_code == 200

    assert service.calls[0] == ("list", ("tenant-1", 50))
    assert service.calls[1][1][0] == "tenant-1"


# SDD: SEC-006 — limite da listagem com máximo 200.
def test_list_limit_is_capped_at_200() -> None:
    service = FakeProviderService()
    client = _client(UserRole.ADMIN, service)

    response = client.get(API_PREFIX, params={"limit": 500})

    assert response.status_code == 422


# SDD: AC-AI-003 — mapeamento de erros tipados da gestão no endpoint adequado.
@pytest.mark.parametrize(
    ("error", "expected_status", "method", "path"),
    [
        (AIProviderNotFoundError(), 404, "patch", f"{API_PREFIX}/provider-1"),
        (AIProviderDuplicateNameError(), 409, "patch", f"{API_PREFIX}/provider-1"),
        (AIProviderValidationError("kind inválido"), 422, "patch", f"{API_PREFIX}/provider-1"),
        (AIProviderInvalidKeyError("api_key obrigatória"), 422, "patch", f"{API_PREFIX}/provider-1"),
        (AIProviderNotFoundError(), 404, "post", f"{API_PREFIX}/provider-1/select"),
        (AIProviderNotActiveError(), 409, "post", f"{API_PREFIX}/provider-1/select"),
    ],
)
def test_service_errors_map_to_typed_statuses(
    error: Exception, expected_status: int, method: str, path: str
) -> None:
    client = _client(UserRole.ADMIN, FakeProviderService(error=error))

    response = client.request(method, path, json={"model": "novo"})

    assert response.status_code == expected_status


# SDD: SEC-008 — 404 opaco: a resposta não revela se o recurso existe em outro tenant.
def test_cross_tenant_update_returns_opaque_404() -> None:
    client = _client(UserRole.ADMIN, FakeProviderService(error=AIProviderNotFoundError()))

    response = client.patch(f"{API_PREFIX}/provedor-de-outro-tenant", json={"model": "x"})

    assert response.status_code == 404
    assert "tenant" not in response.json()["detail"].lower()