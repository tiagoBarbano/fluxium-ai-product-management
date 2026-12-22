# SDD: REQ-P1-001, REQ-P1-002, REQ-P1-003, REQ-P1-004, REQ-P1-005
# SDD: AC-P1-001, AC-P1-002, AC-P1-003, AC-P1-004, AC-P1-005, AC-P1-006
# Restrições de segurança aplicadas: SEC-004 (limit na listagem), SEC-005
# (sobreposição de workspace), SEC-007 (auditoria sem material de credencial),
# SEC-008 (reconsulta fail-closed tenant-scoped no refresh).
from datetime import UTC
from types import SimpleNamespace

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from app.shared.audit.service import AuditService
from app.shared.auth.auth_model import IdentityClaims, UserRole
from app.shared.auth.identity_router import get_identity_service
from app.shared.auth.identity_schemas import (
    CreateUserRequest,
    UpdateMemberRequest,
)
from app.shared.auth.identity_service import IdentityService
from app.shared.auth.security import get_current_principal


JWT_SECRET = "test-identity-secret-with-at-least-32-bytes"
CREDENTIAL_KEYS = {"password", "password_hash", "password_salt", "secret", "secret_hash", "secret_salt"}


class FakeMemberRepository:
    """Fake tenant-scoped alinhado ao Protocol IdentityRepository (superfície usada)."""

    def __init__(self) -> None:
        self.users: list[dict] = []
        self.refresh_tokens: list[dict] = []

    async def insert_user(self, document):
        self.users.append(document)

    async def find_user(self, username, tenant_id):
        return next(
            (
                user
                for user in self.users
                if user["username"] == username.lower()
                and user["tenant_id"] == tenant_id
                and user["active"]
            ),
            None,
        )

    async def list_members_by_workspace(self, tenant_id, workspace_id, limit):
        return [
            user
            for user in self.users
            if user["tenant_id"] == tenant_id and workspace_id in user["workspace_ids"]
        ][:limit]

    async def find_member_by_id(self, user_id, tenant_id):
        return next(
            (
                user
                for user in self.users
                if user["id"] == user_id and user["tenant_id"] == tenant_id
            ),
            None,
        )

    async def update_member(self, user_id, tenant_id, updates):
        user = await self.find_member_by_id(user_id, tenant_id)
        if user is None:
            return False
        user.update(updates)
        return True

    async def insert_refresh_token(self, document):
        self.refresh_tokens.append(document)

    async def consume_refresh_token(self, token_hash, now, tenant_id=None):
        for token in self.refresh_tokens:
            if (
                token["token_hash"] == token_hash
                and (tenant_id is None or token["tenant_id"] == tenant_id)
                and token["used_at"] is None
                and token["revoked_at"] is None
                and token["expires_at"] > now
            ):
                token["used_at"] = now
                return {**token, "used_at": None}
        return None


class FakeAuditRepository:
    def __init__(self) -> None:
        self.events = []

    async def append(self, event, *, session=None):
        self.events.append(event)


def _settings(**overrides):
    values = {
        "identity_jwt_secret": JWT_SECRET,
        "identity_jwt_issuer": "",
        "identity_jwt_audience": "",
        "identity_refresh_token_ttl_seconds": 0,
        "default_workspace_id": "",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _principal(role: UserRole = UserRole.ADMIN, *, subject: str = "admin-1", workspace_ids=None):
    return IdentityClaims(
        subject=subject,
        tenant_id="tenant-1",
        workspace_ids=frozenset(workspace_ids or ["workspace-1"]),
        roles={role},
    )


@pytest.fixture
def audit_repository():
    return FakeAuditRepository()


@pytest.fixture
def repository():
    return FakeMemberRepository()


@pytest.fixture
def identity_service(repository, audit_repository):
    return IdentityService(
        repository,
        _settings(),
        audit=AuditService(audit_repository),
    )


async def _create_user(identity_service, *, username="alice", roles=None, workspace_ids=None, principal=None):
    return await identity_service.create_user(
        CreateUserRequest(
            username=username,
            password="a-strong-password",
            roles=roles if roles is not None else {UserRole.CONTRIBUTOR},
            workspace_ids=workspace_ids if workspace_ids is not None else {"workspace-1"},
        ),
        principal if principal is not None else _principal(),
    )


# --- AC-P1-001: listagem de membros isolada por workspace -------------------


async def test_list_members_returns_only_members_of_authorized_workspace(
    identity_service, repository
):
    # SDD: AC-P1-001
    await _create_user(identity_service, username="alice")
    await _create_user(identity_service, username="bob", roles={UserRole.PRODUCT_MANAGER})
    await identity_service.create_user(
        CreateUserRequest(
            username="carol",
            password="a-strong-password",
            workspace_ids={"workspace-2"},
        ),
        _principal(workspace_ids=["workspace-1", "workspace-2"]),
    )

    members = await identity_service.list_members("workspace-1", _principal())

    assert {member.username for member in members} == {"alice", "bob"}
    assert all("workspace-2" not in member.workspace_ids for member in members)
    assert {member.active for member in members} == {True}


async def test_list_members_includes_deactivated_members_with_status(
    identity_service, repository
):
    # SDD: REQ-P1-001, REQ-P1-004 (situação ativo/inativo na listagem)
    alice = await _create_user(identity_service, username="alice")
    await _create_user(identity_service, username="bob")
    await identity_service.update_member(
        alice.id,
        UpdateMemberRequest(active=False),
        _principal(),
    )

    members = await identity_service.list_members("workspace-1", _principal())

    by_username = {member.username: member for member in members}
    assert by_username["alice"].active is False
    assert by_username["bob"].active is True


async def test_list_members_denies_workspace_outside_principal(
    identity_service, repository
):
    # SDD: AC-P1-001 (isolamento; mesmo padrão de AC-MVP-001 — sem revelar dados)
    await _create_user(identity_service)

    with pytest.raises(PermissionError):
        await identity_service.list_members("workspace-2", _principal())


# --- SEC-004: limit na listagem ----------------------------------------------


async def test_list_members_applies_limit(identity_service, repository):
    # SDD: SEC-004
    for index in range(3):
        await _create_user(identity_service, username=f"user-{index}")

    members = await identity_service.list_members("workspace-1", _principal(), limit=2)

    assert len(members) == 2


# --- AC-P1-003 / NFR-MVP-002: criação com papel e auditoria ------------------


async def test_created_user_appears_in_listing_with_role_and_workspace(
    identity_service, repository
):
    # SDD: AC-P1-003
    created = await _create_user(
        identity_service,
        username="dave",
        roles={UserRole.PRODUCT_MANAGER},
    )

    members = await identity_service.list_members("workspace-1", _principal())

    member = next(member for member in members if member.id == created.id)
    assert member.roles == {UserRole.PRODUCT_MANAGER}
    assert member.workspace_ids == {"workspace-1"}


async def test_create_user_emits_audit_event_per_workspace_without_credentials(
    identity_service, audit_repository
):
    # SDD: REQ-P1-002, NFR-MVP-002; SEC-007 (sem material de credencial; actor = subject)
    await _create_user(
        identity_service,
        workspace_ids={"workspace-1", "workspace-2"},
        principal=_principal(workspace_ids=["workspace-1", "workspace-2"]),
    )

    created_events = [
        event for event in audit_repository.events if event.action == "identity.user.created"
    ]
    assert {event.workspace_id for event in created_events} == {"workspace-1", "workspace-2"}
    for event in created_events:
        assert event.actor == "admin-1"
        assert event.resource == "identity_user"
        assert not CREDENTIAL_KEYS & set(event.metadata)
        assert "password" not in str(event.metadata).lower()


def test_create_user_with_unknown_role_is_rejected():
    # SDD: AC-P1-003 (papel inexistente → erro de validação)
    with pytest.raises(ValidationError):
        CreateUserRequest(
            username="alice",
            password="a-strong-password",
            roles={"SUPERUSER"},
            workspace_ids={"workspace-1"},
        )


# --- AC-P1-004: alteração de papel auditada e aplicada ------------------------


async def test_update_member_roles_persists_and_is_audited(
    identity_service, repository, audit_repository
):
    # SDD: REQ-P1-003, AC-P1-004, NFR-MVP-002; SEC-007
    alice = await _create_user(identity_service)

    updated = await identity_service.update_member(
        alice.id,
        UpdateMemberRequest(roles={UserRole.PRODUCT_MANAGER}),
        _principal(subject="admin-1"),
    )

    assert updated.roles == {UserRole.PRODUCT_MANAGER}
    stored = await repository.find_member_by_id(alice.id, "tenant-1")
    assert stored["roles"] == ["PRODUCT_MANAGER"]
    assert stored["updated_by"] == "admin-1"
    assert stored["updated_at"] is not None
    events = [event for event in audit_repository.events if event.action == "identity.user.roles_updated"]
    assert len(events) == 1
    assert events[0].actor == "admin-1"
    assert events[0].metadata["roles_before"] == ["CONTRIBUTOR"]
    assert events[0].metadata["roles_after"] == ["PRODUCT_MANAGER"]
    assert not CREDENTIAL_KEYS & set(events[0].metadata)


async def test_update_member_roles_apply_on_next_refresh(identity_service, repository):
    # SDD: AC-P1-004 (plano §2.4: papel novo vale no refresh via reconsulta)
    identity_service._settings.identity_refresh_token_ttl_seconds = 3600
    alice = await _create_user(identity_service)
    issued = await identity_service.issue_user_token(
        "alice", "a-strong-password", "tenant-1", 3600
    )

    await identity_service.update_member(
        alice.id,
        UpdateMemberRequest(roles={UserRole.ADMIN}),
        _principal(),
    )
    refreshed = await identity_service.refresh_user_token(issued.refresh_token, 3600)

    claims = jwt.decode(refreshed.access_token, options={"verify_signature": False})
    assert claims["roles"] == ["ADMIN"]


async def test_update_member_reactivation_is_rejected():
    # SDD: AC-P1-005 (R-14: reativação fora do escopo — active aceita apenas false)
    with pytest.raises(ValidationError):
        UpdateMemberRequest(active=True)


async def test_update_member_requires_at_least_one_field():
    # SDD: plano §1.2 op. 2 (corpo vazio → rejeitado)
    with pytest.raises(ValidationError):
        UpdateMemberRequest()
    with pytest.raises(ValidationError):
        UpdateMemberRequest(roles=set())


async def test_update_member_unknown_user_raises_lookup(identity_service, repository):
    # SDD: plano §1.2 op. 2 (usuário inexistente → 404 no router)
    with pytest.raises(LookupError):
        await identity_service.update_member(
            "missing-user",
            UpdateMemberRequest(roles={UserRole.VIEWER}),
            _principal(),
        )


# --- SEC-005: sobreposição de workspace (semântica user-global documentada) ---


async def test_update_member_allowed_with_overlapping_workspace(
    identity_service, repository
):
    # SDD: SEC-005 — papel é do usuário (user-global); ADMIN de A pode alterar
    # usuário compartilhado de A∩B (comportamento documentado no plano §1.2).
    shared = await _create_user(
        identity_service,
        username="shared",
        workspace_ids={"workspace-1", "workspace-2"},
        principal=_principal(workspace_ids=["workspace-1", "workspace-2"]),
    )

    updated = await identity_service.update_member(
        shared.id,
        UpdateMemberRequest(roles={UserRole.VIEWER}),
        _principal(workspace_ids=["workspace-1"]),
    )

    assert updated.roles == {UserRole.VIEWER}


async def test_update_member_denied_without_shared_workspace(
    identity_service, repository
):
    # SDD: AC-P1-002 (isolamento: sem workspace em comum → 403, sem revelar dados)
    other = await _create_user(
        identity_service,
        username="other",
        workspace_ids={"workspace-2"},
        principal=_principal(workspace_ids=["workspace-2"]),
    )

    with pytest.raises(PermissionError):
        await identity_service.update_member(
            other.id,
            UpdateMemberRequest(roles={UserRole.VIEWER}),
            _principal(workspace_ids=["workspace-1"]),
        )


# --- AC-P1-005: desativação — perda de acesso, sem exclusão física -----------


async def test_deactivated_member_loses_access_without_physical_deletion(
    identity_service, repository, audit_repository
):
    # SDD: REQ-P1-004, AC-P1-005 (login bloqueado; refresh fail-closed; sem DELETE)
    identity_service._settings.identity_refresh_token_ttl_seconds = 3600
    alice = await _create_user(identity_service)
    issued = await identity_service.issue_user_token(
        "alice", "a-strong-password", "tenant-1", 3600
    )

    await identity_service.update_member(
        alice.id,
        UpdateMemberRequest(active=False),
        _principal(),
    )

    # Sem exclusão física: documento preservado (histórico/dados — AC-P1-005).
    stored = await repository.find_member_by_id(alice.id, "tenant-1")
    assert stored is not None
    assert stored["active"] is False

    # Login bloqueado (find_user filtra active: True).
    with pytest.raises(PermissionError):
        await identity_service.issue_user_token(
            "alice", "a-strong-password", "tenant-1", 3600
        )

    # Refresh fail-closed (SEC-008): usuário desativado não renova.
    with pytest.raises(PermissionError):
        await identity_service.refresh_user_token(issued.refresh_token, 3600)

    events = [event for event in audit_repository.events if event.action == "identity.user.deactivated"]
    assert len(events) == 1
    assert events[0].actor == "admin-1"
    assert events[0].metadata["active"] is False
    assert not CREDENTIAL_KEYS & set(events[0].metadata)


# --- SEC-008: reconsulta no refresh (fail-closed, tenant-scoped) -------------


async def test_refresh_fail_closed_when_user_missing(identity_service, repository):
    # SDD: SEC-008 (usuário ausente → PermissionError/401, sem revelar motivo)
    identity_service._settings.identity_refresh_token_ttl_seconds = 3600
    alice = await _create_user(identity_service)
    issued = await identity_service.issue_user_token(
        "alice", "a-strong-password", "tenant-1", 3600
    )
    repository.users.clear()

    with pytest.raises(PermissionError):
        await identity_service.refresh_user_token(issued.refresh_token, 3600)


async def test_refresh_lookup_is_tenant_scoped(identity_service, repository):
    # SDD: SEC-008 (lookup tenant-scoped pelo tenant_id do documento de refresh)
    identity_service._settings.identity_refresh_token_ttl_seconds = 3600
    alice = await _create_user(identity_service)
    issued = await identity_service.issue_user_token(
        "alice", "a-strong-password", "tenant-1", 3600
    )
    repository.users[0]["tenant_id"] = "tenant-2"

    with pytest.raises(PermissionError):
        await identity_service.refresh_user_token(issued.refresh_token, 3600)


async def test_refresh_emits_claims_from_current_document(identity_service, repository):
    # SDD: REQ-P1-005, AC-P1-006 (estrutura de claims inalterada; fonte = documento atual)
    identity_service._settings.identity_refresh_token_ttl_seconds = 3600
    alice = await _create_user(identity_service)
    issued = await identity_service.issue_user_token(
        "alice", "a-strong-password", "tenant-1", 3600
    )
    repository.users[0]["roles"] = ["VIEWER"]
    repository.users[0]["workspace_ids"] = ["workspace-1", "workspace-2"]

    refreshed = await identity_service.refresh_user_token(issued.refresh_token, 3600)

    claims = jwt.decode(refreshed.access_token, options={"verify_signature": False})
    assert claims["roles"] == ["VIEWER"]
    assert claims["workspace_ids"] == ["workspace-1", "workspace-2"]
    assert claims["sub"] == f"user:{alice.id}"
    assert claims["tenant_id"] == "tenant-1"


# --- Testes de rota (autorização AC-P1-002, validação SEC-004, mapeamentos) ---


class FakeMemberService:
    def __init__(self, result=None, error=None):
        self._result = result
        self._error = error
        self.calls = []

    async def list_members(self, workspace_id, principal, limit=50):
        self.calls.append(("list_members", workspace_id, limit))
        if self._error:
            raise self._error
        return self._result

    async def update_member(self, user_id, request, principal):
        self.calls.append(("update_member", user_id))
        if self._error:
            raise self._error
        return self._result


def _member_payload(user_id="user-1"):
    return {
        "id": user_id,
        "username": "alice",
        "roles": ["CONTRIBUTOR"],
        "workspace_ids": ["workspace-1"],
        "active": True,
        "created_at": "2026-12-22T00:00:00Z",
        "updated_at": None,
    }


def _client(principal, service):
    application = create_app()
    application.dependency_overrides[get_current_principal] = lambda: principal
    application.dependency_overrides[get_identity_service] = lambda: service
    return TestClient(application)


@pytest.mark.parametrize("role", [UserRole.PRODUCT_MANAGER, UserRole.CONTRIBUTOR, UserRole.VIEWER])
def test_non_admin_roles_cannot_list_members(role):
    # SDD: AC-P1-002
    client = _client(_principal(role), FakeMemberService(result=[]))

    response = client.get("/api/v1/identity/users", params={"workspace_id": "workspace-1"})

    assert response.status_code == 403


@pytest.mark.parametrize("role", [UserRole.PRODUCT_MANAGER, UserRole.CONTRIBUTOR, UserRole.VIEWER])
def test_non_admin_roles_cannot_update_member(role):
    # SDD: AC-P1-002
    client = _client(_principal(role), FakeMemberService(result=_member_payload()))

    response = client.patch(
        "/api/v1/identity/users/user-1",
        json={"roles": ["VIEWER"]},
    )

    assert response.status_code == 403


def test_admin_lists_members_via_api():
    # SDD: REQ-P1-001, AC-P1-001
    service = FakeMemberService(result=[_member_payload(), _member_payload("user-2")])
    client = _client(_principal(), service)

    response = client.get(
        "/api/v1/identity/users",
        params={"workspace_id": "workspace-1", "limit": 10},
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == ["user-1", "user-2"]
    assert service.calls == [("list_members", "workspace-1", 10)]


def test_list_members_rejects_foreign_workspace_without_data_leak():
    # SDD: AC-P1-001 (403 sem revelar dados — padrão AC-MVP-001)
    service = FakeMemberService(error=PermissionError("Workspace access denied"))
    client = _client(_principal(), service)

    response = client.get(
        "/api/v1/identity/users",
        params={"workspace_id": "workspace-2"},
    )

    assert response.status_code == 403
    assert "workspace-2" not in response.json().get("detail", "")


@pytest.mark.parametrize("limit", [0, 201, -5])
def test_list_members_limit_bounds(limit):
    # SDD: SEC-004 (limit ge=1, le=200)
    client = _client(_principal(), FakeMemberService(result=[]))

    response = client.get(
        "/api/v1/identity/users",
        params={"workspace_id": "workspace-1", "limit": limit},
    )

    assert response.status_code == 422


def test_list_members_requires_workspace_id():
    # SDD: REQ-P1-001 (workspace_id é obrigatório)
    client = _client(_principal(), FakeMemberService(result=[]))

    response = client.get("/api/v1/identity/users")

    assert response.status_code == 422


def test_update_member_rejects_reactivation_and_empty_body():
    # SDD: AC-P1-005 (R-14) e plano §1.2 op. 2 (422 para payload inválido)
    client = _client(_principal(), FakeMemberService(result=_member_payload()))

    assert client.patch("/api/v1/identity/users/user-1", json={"active": True}).status_code == 422
    assert client.patch("/api/v1/identity/users/user-1", json={}).status_code == 422
    assert client.patch(
        "/api/v1/identity/users/user-1", json={"roles": ["SUPERUSER"]}
    ).status_code == 422


def test_update_member_maps_not_found_and_access_denied():
    # SDD: plano §1.2 op. 2 (404 usuário inexistente; 403 sem workspace em comum)
    not_found = _client(_principal(), FakeMemberService(error=LookupError("Member not found")))
    assert not_found.patch("/api/v1/identity/users/missing", json={"active": False}).status_code == 404

    denied = _client(_principal(), FakeMemberService(error=PermissionError("Workspace access denied")))
    response = denied.patch("/api/v1/identity/users/user-1", json={"active": False})
    assert response.status_code == 403


def test_update_member_returns_member_via_api():
    # SDD: REQ-P1-003, AC-P1-004
    payload = _member_payload()
    payload["roles"] = ["ADMIN"]
    service = FakeMemberService(result=payload)
    client = _client(_principal(), service)

    response = client.patch("/api/v1/identity/users/user-1", json={"roles": ["ADMIN"]})

    assert response.status_code == 200
    assert response.json()["roles"] == ["ADMIN"]
    assert service.calls == [("update_member", "user-1")]