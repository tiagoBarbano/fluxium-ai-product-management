# SDD: REQ-AI-002, REQ-AI-003, RN-AI-002, AC-AI-003, AC-AI-008
import pytest

from app.features.ai_providers.domain.entities import PROVIDER_KINDS
from app.features.ai_providers.errors import (
    AIProviderInvalidKeyError,
    AIProviderValidationError,
)
from app.features.ai_providers.validation import (
    assert_resolved_endpoint_safe,
    validate_api_key,
    validate_base_url,
    validate_kind,
)


@pytest.mark.parametrize("kind", PROVIDER_KINDS)
def test_valid_kinds_are_accepted(kind: str) -> None:
    assert validate_kind(kind) == kind


@pytest.mark.parametrize("kind", ["openai", "azure", "", "OLLAMA", "cloud"])
def test_invalid_kind_is_rejected(kind: str) -> None:
    with pytest.raises(AIProviderValidationError):
        validate_kind(kind)


# SDD: AC-AI-008 — api_key obrigatória para TODOS os kinds (RN-AI-002/A-10).
@pytest.mark.parametrize("kind", PROVIDER_KINDS)
@pytest.mark.parametrize("api_key", ["", "   ", None])
def test_missing_api_key_is_rejected_for_every_kind(kind: str, api_key: str | None) -> None:
    with pytest.raises(AIProviderInvalidKeyError):
        validate_api_key(kind, api_key)


@pytest.mark.parametrize("kind", PROVIDER_KINDS)
def test_api_key_with_internal_whitespace_is_rejected(kind: str) -> None:
    with pytest.raises(AIProviderInvalidKeyError):
        validate_api_key(kind, "sk-123 456")


@pytest.mark.parametrize("kind", PROVIDER_KINDS)
def test_api_key_over_512_chars_is_rejected(kind: str) -> None:
    with pytest.raises(AIProviderInvalidKeyError):
        validate_api_key(kind, "k" * 513)


@pytest.mark.parametrize("kind", PROVIDER_KINDS)
def test_valid_api_key_is_trimmed_and_accepted(kind: str) -> None:
    assert validate_api_key(kind, "  sk-real-key  ") == "sk-real-key"


def test_ollama_accepts_local_placeholder() -> None:
    # SDD: RN-AI-002/A-10/D6 — placeholder documentado para Ollama local.
    assert validate_api_key("ollama", "local-not-required") == "local-not-required"


# SDD: SEC-002 — https obrigatório para kinds de nuvem; http só para ollama.
@pytest.mark.parametrize("kind", ["anthropic", "openai_compatible"])
def test_cloud_kinds_require_https(kind: str) -> None:
    with pytest.raises(AIProviderValidationError):
        validate_base_url(kind, "http://api.exemplo.com")


@pytest.mark.parametrize("kind", PROVIDER_KINDS)
def test_https_is_accepted_for_every_kind(kind: str) -> None:
    assert validate_base_url(kind, "https://api.exemplo.com") == "https://api.exemplo.com"


def test_ollama_accepts_internal_http() -> None:
    # Calibração aceita (§7.1 R-17): Ollama do piloto em rede interna.
    assert validate_base_url("ollama", "http://ollama:11434") == "http://ollama:11434"


# SDD: SEC-001 — blocklist metadata/link-local expandida.
@pytest.mark.parametrize(
    "base_url",
    [
        "http://169.254.169.254/latest/meta-data",
        "https://metadata.google.internal/",
        "https://metadata.goog/",
        "http://100.100.100.200/",
        "http://[fe80::1]/",
        "http://0.0.0.0/",
    ],
)
def test_metadata_and_link_local_addresses_are_blocked(base_url: str) -> None:
    with pytest.raises(AIProviderValidationError):
        validate_base_url("anthropic" if base_url.startswith("https") else "ollama", base_url)


# SDD: SEC-001(a) — encodings alternativos de IP não escapam das regras.
@pytest.mark.parametrize(
    "base_url",
    [
        "http://2852039166/",  # decimal de 169.254.169.254
        "http://0251.0376.0251.0376/",  # octal — forma não canônica (fail-closed)
        "http://0xa9.0xfe.0xa9.0xfe/",  # hex — forma não canônica (fail-closed)
        "http://[::ffff:169.254.169.254]/",  # IPv4-mapped
        "http://2852039166:8080/",
    ],
)
def test_alternative_ip_encodings_do_not_bypass_blocklist(base_url: str) -> None:
    with pytest.raises(AIProviderValidationError):
        validate_base_url("ollama", base_url)


@pytest.mark.parametrize(
    "base_url",
    [
        "http://10.0.0.5:11434",
        "http://172.16.0.9:11434",
        "http://192.168.1.10:11434",
        "http://localhost:11434",
        "http://ollama:11434",
    ],
)
def test_private_networks_remain_allowed(base_url: str) -> None:
    # Calibração aceita (§7.1 R-17): redes privadas permitidas (Ollama interno).
    assert validate_base_url("ollama", base_url) == base_url


@pytest.mark.parametrize(
    "base_url",
    [
        "",
        "ftp://api.exemplo.com",
        "http://",
        "http://user:pass@host.example.com",
        "https://host.example.com:99999/",
        "http://99999999999/",
    ],
)
def test_malformed_base_urls_are_rejected(base_url: str) -> None:
    with pytest.raises(AIProviderValidationError):
        validate_base_url("ollama", base_url)


# SDD: SEC-001(b) — verificação do IP resolvido na conexão (DNS rebinding).
async def test_resolved_metadata_ip_is_blocked_at_connection_time() -> None:
    async def resolver(host: str, port: int) -> list:
        return [(2, 6, 17, "", ("169.254.169.254", 443))]

    with pytest.raises(AIProviderValidationError):
        await assert_resolved_endpoint_safe("https://api.exemplo.com", resolver=resolver)


async def test_resolved_private_ip_is_allowed_at_connection_time() -> None:
    async def resolver(host: str, port: int) -> list:
        return [(2, 6, 17, "", ("10.0.0.5", 11434))]

    await assert_resolved_endpoint_safe("http://ollama:11434", resolver=resolver)


async def test_unresolvable_host_is_typed_error_at_connection_time() -> None:
    import socket

    async def resolver(host: str, port: int) -> list:
        raise socket.gaierror("name or service not known")

    with pytest.raises(AIProviderValidationError):
        await assert_resolved_endpoint_safe("https://inexistente.exemplo", resolver=resolver)