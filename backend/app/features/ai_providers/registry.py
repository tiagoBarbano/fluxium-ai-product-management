# SDD: REQ-AI-006, REQ-AI-011, RN-AI-004, RN-AI-005
# Factory por kind + resolução por tenant por operação (decisões A-1/A-5; R-4/R-8).
from collections.abc import Callable
from datetime import datetime

from ..ai_gateway.errors import AIProviderNotActiveError
from ..ai_gateway.protocols import AIProvider
from ..ai_gateway.providers.anthropic import AnthropicProvider
from ..ai_gateway.providers.ollama import OllamaProvider
from ..ai_gateway.providers.openai_compatible import OpenAICompatibleProvider
from .crypto import APIKeyCipher
from .domain.entities import AIProviderConfig
from .errors import AIProviderValidationError

# SDD: REQ-AI-006 (NFR-MVP-004/R-8) — timeout de 120 s por chamada, menor que o
# lease de 300 s do job.
DEFAULT_PROVIDER_TIMEOUT_SECONDS = 120.0


def build_provider(
    config: AIProviderConfig,
    cipher: APIKeyCipher,
    *,
    timeout: float = DEFAULT_PROVIDER_TIMEOUT_SECONDS,
) -> AIProvider:
    # SDD: REQ-AI-006 — o adapter é construído exclusivamente a partir do cadastro
    # (`base_url`, `model`, `api_key` descriptografada, timeout). Kind desconhecido
    # → erro tipado (falha visível, sem fallback — RN-AI-001).
    api_key = cipher.decrypt(config.api_key_ciphertext)
    if config.kind == "ollama":
        return OllamaProvider(
            base_url=config.base_url,
            model=config.model,
            api_key=api_key,
            timeout=timeout,
        )
    if config.kind == "anthropic":
        return AnthropicProvider(config.base_url, config.model, api_key, timeout=timeout)
    if config.kind == "openai_compatible":
        return OpenAICompatibleProvider(config.base_url, config.model, api_key, timeout=timeout)
    raise AIProviderValidationError(f"Unsupported provider kind: {config.kind!r}")


class TenantProviderResolver:
    # SDD: REQ-AI-006/REQ-AI-011, decisões A-1/A-8 — resolve o provedor a cada
    # operação a partir do tenant, SEM cache de seleção (SEC-007/R-4): alteração ou
    # nova seleção valem para as operações subsequentes.
    def __init__(
        self,
        repository,
        cipher: APIKeyCipher,
        provider_factory: Callable[[AIProviderConfig], AIProvider] | None = None,
    ) -> None:
        self._repository = repository
        self._cipher = cipher
        self._factory = provider_factory or (
            lambda config: build_provider(config, cipher)
        )

    async def resolve(self, tenant_id: str) -> AIProvider:
        provider_id = await self._repository.find_in_use_provider_id(tenant_id)
        if not provider_id:
            # SDD: REQ-AI-005 — tenant sem seleção de provedor.
            raise AIProviderNotActiveError(tenant_id)
        document = await self._repository.find_by_id(tenant_id, provider_id)
        if document is None or not document.get("active", False):
            # SDD: RN-AI-004 — provedor em uso desativado: a falha é tipada até
            # nova seleção (a seleção não é apagada — RN-AI-007).
            raise AIProviderNotActiveError(tenant_id)
        return self._factory(config_from_document(document))


def config_from_document(document: dict) -> AIProviderConfig:
    return AIProviderConfig(
        id=str(document["id"]),
        tenant_id=str(document["tenant_id"]),
        name=str(document["name"]),
        kind=str(document["kind"]),
        base_url=str(document["base_url"]),
        model=str(document["model"]),
        api_key_ciphertext=str(document["api_key_ciphertext"]),
        active=bool(document.get("active", False)),
        created_at=document.get("created_at") or datetime.min,
        updated_at=document.get("updated_at") or datetime.min,
        created_by=str(document.get("created_by", "")),
        updated_by=str(document.get("updated_by", "")),
    )