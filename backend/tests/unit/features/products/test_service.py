import pytest

from app.features.products.domain.entities import Product, ProductVersionConflict
from app.features.products.domain.enums import ProductStatus
from app.features.products.schemas.requests import ArchiveProductRequest, CreateProductRequest, UpdateProductRequest
from app.features.products.service import (
    ProductAccessError,
    ProductConflictError,
    ProductNotFoundError,
    ProductService,
)


class FakeProductRepository:
    def __init__(self) -> None:
        self.products = {}

    async def ensure_indexes(self) -> None:
        return None

    async def insert(self, tenant_id, product):
        self.products[(tenant_id, product.id)] = product

    async def find_by_id(self, tenant_id, product_id):
        return self.products.get((tenant_id, product_id))

    async def list_by_workspace(self, tenant_id, workspace_id):
        return [
            product
            for (stored_tenant, _), product in self.products.items()
            if stored_tenant == tenant_id and product.workspace_id == workspace_id
        ]

    async def replace(self, tenant_id, product, expected_version):
        current = self.products.get((tenant_id, product.id))
        if current is None or product.version != expected_version + 1:
            return False
        self.products[(tenant_id, product.id)] = product
        return True


@pytest.fixture
def service() -> ProductService:
    return ProductService(FakeProductRepository())


@pytest.mark.asyncio
async def test_create_and_update_product_with_authorized_workspace(service):
    product = await service.create(
        CreateProductRequest(
            workspace_id="workspace-1",
            name="Core Product",
            created_by="user-1",
        ),
        "tenant-1",
        "user-1",
        {"workspace-1"},
    )

    updated = await service.update(
        product.id,
        UpdateProductRequest(expected_version=1, name="Updated Product"),
        "tenant-1",
        {"workspace-1"},
    )

    assert updated.name.value == "Updated Product"
    assert updated.version == 2


@pytest.mark.asyncio
async def test_product_rejects_workspace_outside_principal_scope(service):
    with pytest.raises(ProductAccessError):
        await service.create(
            CreateProductRequest(
                workspace_id="workspace-other",
                name="Forbidden Product",
                created_by="user-1",
            ),
            "tenant-1",
            "user-1",
            {"workspace-1"},
        )


@pytest.mark.asyncio
async def test_product_get_rejects_nonexistent_product(service):
    # §12.4: Product inexistente retorna erro de consulta (mapeado para 404 no router).
    with pytest.raises(ProductNotFoundError):
        await service.get("missing-product", "tenant-1")


@pytest.mark.asyncio
async def test_product_update_rejects_stale_version(service):
    product = await service.create(
        CreateProductRequest(
            workspace_id="workspace-1",
            name="Core Product",
            created_by="user-1",
        ),
        "tenant-1",
        "user-1",
        {"workspace-1"},
    )
    await service.update(
        product.id,
        UpdateProductRequest(expected_version=1, name="First Update"),
        "tenant-1",
        {"workspace-1"},
    )

    with pytest.raises(ProductVersionConflict):
        await service.update(
            product.id,
            UpdateProductRequest(expected_version=1, name="Stale Update"),
            "tenant-1",
            {"workspace-1"},
        )


@pytest.mark.asyncio
async def test_archive_product_marks_as_archived_without_deletion(service):
    product = await service.create(
        CreateProductRequest(workspace_id="workspace-1", name="Core Product", created_by="user-1"),
        "tenant-1",
        "user-1",
        {"workspace-1"},
    )

    archived = await service.archive(product.id, ArchiveProductRequest(expected_version=1), "tenant-1", {"workspace-1"})

    assert archived.status is ProductStatus.ARCHIVED
    assert archived.version == 2
    stored = await service.get(product.id, "tenant-1")
    assert stored is archived


@pytest.mark.asyncio
async def test_archive_product_rejects_stale_version(service):
    product = await service.create(
        CreateProductRequest(workspace_id="workspace-1", name="Core Product", created_by="user-1"),
        "tenant-1",
        "user-1",
        {"workspace-1"},
    )

    with pytest.raises(ProductVersionConflict):
        await service.archive(product.id, ArchiveProductRequest(expected_version=9), "tenant-1", {"workspace-1"})


@pytest.mark.asyncio
async def test_archive_product_twice_is_conflict(service):
    product = await service.create(
        CreateProductRequest(workspace_id="workspace-1", name="Core Product", created_by="user-1"),
        "tenant-1",
        "user-1",
        {"workspace-1"},
    )
    await service.archive(product.id, ArchiveProductRequest(expected_version=1), "tenant-1", {"workspace-1"})

    with pytest.raises(ProductConflictError):
        await service.archive(product.id, ArchiveProductRequest(expected_version=2), "tenant-1", {"workspace-1"})


@pytest.mark.asyncio
async def test_archived_product_cannot_be_updated(service):
    product = await service.create(
        CreateProductRequest(workspace_id="workspace-1", name="Core Product", created_by="user-1"),
        "tenant-1",
        "user-1",
        {"workspace-1"},
    )
    await service.archive(product.id, ArchiveProductRequest(expected_version=1), "tenant-1", {"workspace-1"})

    with pytest.raises(ValueError):
        await service.update(
            product.id,
            UpdateProductRequest(expected_version=2, name="Rename After Archive"),
            "tenant-1",
            {"workspace-1"},
        )


@pytest.mark.asyncio
async def test_archive_product_rejects_workspace_outside_scope(service):
    product = await service.create(
        CreateProductRequest(workspace_id="workspace-1", name="Core Product", created_by="user-1"),
        "tenant-1",
        "user-1",
        {"workspace-1"},
    )

    with pytest.raises(ProductAccessError):
        await service.archive(product.id, ArchiveProductRequest(expected_version=1), "tenant-1", {"workspace-other"})