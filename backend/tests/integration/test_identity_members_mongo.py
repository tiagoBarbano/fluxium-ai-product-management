# SDD: REQ-P1-001, REQ-P1-003, REQ-P1-004, AC-P1-001, AC-P1-004, AC-P1-005
# Integração opt-in (plano §5.1/§6): persistência de listagem/atualização de
# membros, reconsulta fail-closed no refresh (SEC-008), bloqueio de desativado
# no login e índice (tenant_id, workspace_ids) (plano §1.16).
import os
from uuid import uuid4

import pytest
import pytest_asyncio
from pymongo import ASCENDING, AsyncMongoClient

from app.config.settings import Settings
from app.shared.auth.auth_model import IdentityClaims, UserRole
from app.shared.auth.identity_repository import MongoIdentityRepository
from app.shared.auth.identity_schemas import (
    CreateUserRequest,
    UpdateMemberRequest,
)
from app.shared.auth.identity_service import IdentityService


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("FLUXIUM_RUN_MONGO_INTEGRATION") != "1",
        reason="Set FLUXIUM_RUN_MONGO_INTEGRATION=1 to run MongoDB integration tests",
    ),
]

TENANT = "tenant-members-integration"
WORKSPACE = "workspace-members-integration"
PASSWORD = "integration-password-123"


def _principal() -> IdentityClaims:
    return IdentityClaims(
        subject="integration-admin",
        tenant_id=TENANT,
        workspace_ids=frozenset({WORKSPACE}),
        roles=frozenset({UserRole.ADMIN}),
    )


@pytest_asyncio.fixture
async def identity_env():
    database_name = f"fluxium_identity_members_{uuid4().hex}"
    client = AsyncMongoClient(
        os.getenv("FLUXIUM_MONGO_URI", "mongodb://localhost:27017/?replicaSet=rs0")
    )
    database = client[database_name]
    repository = MongoIdentityRepository(
        users=database["identity_users"],
        consumers=database["identity_consumers"],
        refresh_tokens=database["identity_refresh_tokens"],
    )
    service = IdentityService(
        repository,
        Settings(
            mongo_database=database_name,
            identity_jwt_secret="integration-secret-with-at-least-32-bytes",
            identity_refresh_token_ttl_seconds=7200,
        ),
    )
    try:
        yield repository, service, database
    finally:
        await client.drop_database(database_name)
        await client.close()


# SDD: REQ-P1-001, AC-P1-001 (listagem persistida inclui inativos);
# REQ-P1-003/REQ-P1-004, AC-P1-004/AC-P1-005 (papel e situação persistidos;
# sem exclusão física).
@pytest.mark.asyncio
async def test_member_lifecycle_persists_and_updates_against_mongodb(identity_env) -> None:
    repository, service, database = identity_env

    await repository.ensure_indexes()
    created = await service.create_user(
        CreateUserRequest(
            username=f"member-{uuid4().hex[:8]}",
            password=PASSWORD,
            roles={UserRole.CONTRIBUTOR},
            workspace_ids={WORKSPACE},
        ),
        _principal(),
    )

    listed = await service.list_members(WORKSPACE, _principal())
    assert [member.id for member in listed] == [created.id]
    assert listed[0].username == created.username
    assert listed[0].roles == {UserRole.CONTRIBUTOR}
    assert listed[0].active is True

    stored = await database["identity_users"].find_one({"id": created.id})
    assert stored is not None
    assert "password" not in stored
    assert stored["roles"] == ["CONTRIBUTOR"]
    assert stored["workspace_ids"] == [WORKSPACE]
    assert stored["active"] is True

    role_change = await service.update_member(
        created.id,
        UpdateMemberRequest(roles={UserRole.PRODUCT_MANAGER}),
        _principal(),
    )
    assert role_change.roles == {UserRole.PRODUCT_MANAGER}
    assert role_change.updated_at is not None

    listed_after_role = await service.list_members(WORKSPACE, _principal())
    assert listed_after_role[0].roles == {UserRole.PRODUCT_MANAGER}

    deactivated = await service.update_member(
        created.id,
        UpdateMemberRequest(active=False),
        _principal(),
    )
    assert deactivated.active is False

    # AC-P1-005: sem exclusão física; documento preservado com dados/histórico.
    stored_after = await database["identity_users"].find_one({"id": created.id})
    assert stored_after is not None
    assert stored_after["active"] is False
    assert stored_after["roles"] == ["PRODUCT_MANAGER"]
    assert stored_after["updated_by"] == "integration-admin"

    # Listagem inclui membros inativos (REQ-P1-001; SEC-004 permanece no limit).
    listed_with_inactive = await service.list_members(WORKSPACE, _principal())
    assert [member.id for member in listed_with_inactive] == [created.id]
    assert listed_with_inactive[0].active is False


# SDD: REQ-P1-004, AC-P1-005 (desativado perde acesso; SEC-008 reconsulta
# fail-closed no refresh); REQ-P1-005 (claims inalterados no ciclo válido).
@pytest.mark.asyncio
async def test_deactivated_member_blocked_at_login_and_refresh(identity_env) -> None:
    repository, service, database = identity_env

    created = await service.create_user(
        CreateUserRequest(
            username=f"member-{uuid4().hex[:8]}",
            password=PASSWORD,
            roles={UserRole.CONTRIBUTOR},
            workspace_ids={WORKSPACE},
        ),
        _principal(),
    )

    token = await service.issue_user_token(
        created.username,
        PASSWORD,
        TENANT,
        3600,
    )
    assert token.refresh_token is not None

    await service.update_member(
        created.id,
        UpdateMemberRequest(active=False),
        _principal(),
    )

    with pytest.raises(PermissionError):
        await service.issue_user_token(created.username, PASSWORD, TENANT, 3600)

    # SEC-008: reconsulta fail-closed — refresh pós-desativação falha (401).
    with pytest.raises(PermissionError):
        await service.refresh_user_token(token.refresh_token, 3600)

    # Documento permanece em disco (nenhuma exclusão física).
    stored = await database["identity_users"].find_one({"id": created.id})
    assert stored is not None
    assert stored["active"] is False


# SDD: REQ-P1-001, AC-P1-001 (índice de listagem criado por ensure_indexes;
# plano §1.16).
@pytest.mark.asyncio
async def test_member_list_index_created_against_mongodb(identity_env) -> None:
    repository, _service, database = identity_env

    await repository.ensure_indexes()
    cursor = await database["identity_users"].list_indexes()
    indexes = [index async for index in cursor]
    member_index = next(
        (index for index in indexes if index.get("name") == "ix_identity_users_tenant_workspace_ids"),
        None,
    )
    assert member_index is not None
    assert dict(member_index["key"]) == {"tenant_id": ASCENDING, "workspace_ids": ASCENDING}