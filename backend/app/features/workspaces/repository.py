from typing import Any, Protocol

from pymongo import ASCENDING
from pymongo.asynchronous.collection import AsyncCollection

from .domain.entities import Workspace


class WorkspaceRepository(Protocol):
    async def ensure_indexes(self) -> None: ...
    async def insert(self, workspace: Workspace) -> None: ...

    # SDD: REQ-P1-006, AC-P1-007 (checagem de existência no seed_first_admin.py; plano §1.3)
    async def find_by_id(self, workspace_id: str, tenant_id: str) -> dict[str, Any] | None: ...


class MongoWorkspaceRepository:
    def __init__(self, collection: AsyncCollection) -> None:
        self._collection = collection

    async def ensure_indexes(self) -> None:
        await self._collection.create_index(
            [("tenant_id", ASCENDING), ("name", ASCENDING)],
            unique=True,
            name="uq_workspaces_tenant_name",
        )

    async def insert(self, workspace: Workspace) -> None:
        await self._collection.insert_one(self._to_document(workspace))

    # SDD: REQ-P1-006, AC-P1-007 (tenant-scoped; usado pelo seed_first_admin.py)
    async def find_by_id(self, workspace_id: str, tenant_id: str) -> dict[str, Any] | None:
        return await self._collection.find_one({"id": workspace_id, "tenant_id": tenant_id})

    @staticmethod
    def _to_document(workspace: Workspace) -> dict[str, Any]:
        return {
            "id": workspace.id,
            "tenant_id": workspace.tenant_id,
            "name": workspace.name,
            "description": workspace.description,
            "status": workspace.status,
            "created_by": workspace.created_by,
            "created_at": workspace.created_at,
        }