# SDD: REQ-AI-006, REQ-AI-011, RN-AI-004, RN-AI-005, AC-AI-006, AC-AI-007
from datetime import UTC, datetime

import pytest

from app.features.ai_gateway.errors import AIProviderNotActiveError
from app.features.ai_gateway.providers.anthropic import AnthropicProvider
from app.features.ai_gateway.providers.ollama import OllamaProvider
from app.features.ai_gateway.providers.openai_compatible import OpenAICompatibleProvider
from app.features.ai_providers.crypto import APIKeyCipher
from app.features.ai_providers.domain.entities import AIProviderConfig
from app.features.ai_providers.errors import AIProviderValidationError
from app.features.ai_providers.registry import TenantProviderResolver, build_provider

TEST_MASTER_SECRET = "unit-test-master-secret-0123456789"


def _config(kind: str, **overrides) -> AIProviderConfig:
    now = datetime.now(UTC)
    base = {
        "id": "provider-1",
        "tenant_id": "tenant-1",
        "name": "provider",
        "kind": kind,
        "base_url": "https://api.exemplo.com" if kind != "ollama" else "http://ollama:11434",
        "model": "test-model",
        "api_key_ciphertext": APIKeyCipher(TEST_MASTER_SECRET).encrypt("sk-test-key"),
        "active": True,
        "created_at": now,
        "updated_at": now,
        "created_by": "admin-1",
        "updated_by": "admin-1",
    }
    base.update(overrides)
    return AIProviderConfig(**base)


# SDD: AC-AI-007 — cada kind resolve para o adapter correto a partir do cadastro.
@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("ollama", OllamaProvider),
        ("anthropic", AnthropicProvider),
        ("openai_compatible", OpenAICompatibleProvider),
    ],
)
def test_build_provider_maps_each_kind_to_its_adapter(kind: str, expected: type) -> None:
    provider = build_provider(_config(kind), APIKeyCipher(TEST_MASTER_SECRET))

    assert isinstance(provider, expected)
    assert provider.name == kind


def test_build_provider_uses_registration_exclusively() -> None:
    # SDD: REQ-AI-006/REQ-AI-011 — o adapter é construído exclusivamente do
    # cadastro (base_url/model/api_key descriptografada), não de env vars.
    cipher = APIKeyCipher(TEST_MASTER_SECRET)
    provider = build_provider(
        _config("ollama", base_url="http://cadastro.local:11434", model="modelo-livre"),
        cipher,
    )

    assert isinstance(provider, OllamaProvider)
    assert provider._base_url == "http://cadastro.local:11434"
    assert provider._model == "modelo-livre"
    assert provider._api_key == "sk-test-key"


def test_build_provider_unknown_kind_is_typed_error() -> None:
    # SDD: RN-AI-001 — kind desconhecido → falha visível, sem fallback.
    with pytest.raises(AIProviderValidationError):
        build_provider(_config("kind-desconhecido"), APIKeyCipher(TEST_MASTER_SECRET))


class FakeSelectionRepository:
    def __init__(self, in_use: dict[str, str | None], documents: dict[str, dict]) -> None:
        self._in_use = in_use
        self._documents = documents

    async def find_in_use_provider_id(self, tenant_id: str) -> str | None:
        return self._in_use.get(tenant_id)

    async def find_by_id(self, tenant_id: str, provider_id: str) -> dict | None:
        document = self._documents.get(provider_id)
        if document is None or document["tenant_id"] != tenant_id:
            return None
        return document


def _document(**overrides) -> dict:
    now = datetime.now(UTC)
    base = {
        "id": "provider-1",
        "tenant_id": "tenant-1",
        "name": "provider",
        "kind": "anthropic",
        "base_url": "https://api.anthropic.com",
        "model": "claude-test",
        "api_key_ciphertext": APIKeyCipher(TEST_MASTER_SECRET).encrypt("sk-test-key"),
        "active": True,
        "created_at": now,
        "updated_at": now,
        "created_by": "admin-1",
        "updated_by": "admin-1",
    }
    base.update(overrides)
    return base


# SDD: REQ-AI-005 — tenant sem seleção → erro tipado (sem fallback).
async def test_resolver_without_selection_fails_typed() -> None:
    resolver = TenantProviderResolver(FakeSelectionRepository({}, {}), APIKeyCipher(TEST_MASTER_SECRET))

    with pytest.raises(AIProviderNotActiveError):
        await resolver.resolve("tenant-1")


# SDD: RN-AI-004 — provedor em uso desativado → falha tipada até nova seleção.
async def test_resolver_with_inactive_provider_fails_typed() -> None:
    repository = FakeSelectionRepository({"tenant-1": "provider-1"}, {"provider-1": _document(active=False)})
    resolver = TenantProviderResolver(repository, APIKeyCipher(TEST_MASTER_SECRET))

    with pytest.raises(AIProviderNotActiveError):
        await resolver.resolve("tenant-1")


# SDD: R-4/SEC-007 — resolver sem cache de seleção: alteração de configuração vale
# para a operação seguinte (a fábrica reconstrói o adapter a cada resolve).
async def test_resolver_rebuilds_provider_from_current_registration() -> None:
    document = _document()
    repository = FakeSelectionRepository({"tenant-1": "provider-1"}, {"provider-1": document})
    captured: list[AIProviderConfig] = []

    def factory(config: AIProviderConfig):
        captured.append(config)
        return object()

    resolver = TenantProviderResolver(repository, APIKeyCipher(TEST_MASTER_SECRET), provider_factory=factory)

    await resolver.resolve("tenant-1")
    document["base_url"] = "https://nova-url.exemplo.com"
    document["model"] = "modelo-novo"
    await resolver.resolve("tenant-1")

    assert [config.base_url for config in captured] == [
        "https://api.anthropic.com",
        "https://nova-url.exemplo.com",
    ]
    assert captured[1].model == "modelo-novo"


async def test_resolver_builds_adapter_from_registration_by_default() -> None:
    repository = FakeSelectionRepository({"tenant-1": "provider-1"}, {"provider-1": _document()})
    resolver = TenantProviderResolver(repository, APIKeyCipher(TEST_MASTER_SECRET))

    provider = await resolver.resolve("tenant-1")

    assert isinstance(provider, AnthropicProvider)