# SDD: SEC-001(b) — correção do achado H-1 do code review: verificação do IP
# RESOLVIDO (blocklist metadata/link-local) no caminho de conexão de produção
# dos três adapters (o adapter cria o próprio cliente; `self._client is None`).
# A suíte imutável `test_ollama.py` (cliente injetado) permanece intacta.
import socket
from typing import Any

import httpx
import pytest

from app.features.ai_gateway.domain.entities import AIGenerationCommand
from app.features.ai_gateway.errors import AIProviderError
from app.features.ai_gateway.protocols import CONNECTION_OK
from app.features.ai_gateway.providers.anthropic import AnthropicProvider
from app.features.ai_gateway.providers.ollama import OllamaProvider
from app.features.ai_gateway.providers.openai_compatible import OpenAICompatibleProvider

METADATA_IP = "169.254.169.254"
PRIVATE_IP = "10.20.30.40"


def command() -> AIGenerationCommand:
    return AIGenerationCommand(
        "assess", {"problem": "slow onboarding"}, {"type": "object"}, "p1", "c2"
    )


def _resolver_for(ip: str):
    async def fake_resolver(host: str, port: int) -> list[tuple[Any, ...]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

    return fake_resolver


@pytest.fixture
def patch_resolver(monkeypatch):
    def _apply(ip: str) -> None:
        monkeypatch.setattr(
            "app.features.ai_providers.validation._default_resolver",
            _resolver_for(ip),
        )

    return _apply


class RecordingAsyncClient:
    """Substitute for `httpx.AsyncClient` on the production path (client próprio)."""

    instances: list["RecordingAsyncClient"] = []

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.calls: list[tuple[str, str]] = []
        RecordingAsyncClient.instances.append(self)

    async def post(self, url: str, **kwargs: Any) -> httpx.Response:
        self.calls.append(("POST", url))
        return httpx.Response(
            200,
            json={"model": "llama3", "response": "ok", "content": [{"text": "ok"}],
                  "choices": [{"message": {"content": "ok"}}]},
            request=httpx.Request("POST", url),
        )

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        self.calls.append(("GET", url))
        return httpx.Response(200, json={"models": []}, request=httpx.Request("GET", url))

    async def aclose(self) -> None:
        pass


@pytest.fixture
def patch_async_client(monkeypatch):
    RecordingAsyncClient.instances = []
    monkeypatch.setattr(httpx, "AsyncClient", RecordingAsyncClient)
    return RecordingAsyncClient


def _providers() -> list[Any]:
    return [
        OllamaProvider(base_url="http://cadastro.local:11434", model="llama3", api_key="local-not-required"),
        AnthropicProvider("https://cadastro.local", "claude-test", "sk-test"),
        OpenAICompatibleProvider("https://cadastro.local", "gpt-test", "sk-test"),
    ]


# SDD: SEC-001(b)/H-1 — DNS resolvendo para IP de metadata é bloqueado ANTES de
# qualquer POST nos três adapters; nenhum cliente é construído e a mensagem não
# ecoa o endereço (SEC-004).
@pytest.mark.parametrize("provider", _providers(), ids=lambda p: p.name)
@pytest.mark.asyncio
async def test_connection_blocked_when_dns_resolves_to_metadata_ip(
    provider: Any, patch_resolver, patch_async_client
) -> None:
    patch_resolver(METADATA_IP)

    with pytest.raises(AIProviderError) as error:
        await provider.generate(command())

    assert patch_async_client.instances == []
    assert METADATA_IP not in str(error.value)
    assert "cadastro.local" not in str(error.value)


@pytest.mark.asyncio
async def test_test_connection_blocked_when_dns_resolves_to_metadata_ip(
    patch_resolver, patch_async_client
) -> None:
    patch_resolver(METADATA_IP)
    provider = OllamaProvider(base_url="http://cadastro.local:11434", model="llama3")

    with pytest.raises(AIProviderError):
        await provider.test_connection()

    assert patch_async_client.instances == []


@pytest.mark.asyncio
async def test_dns_failure_fails_closed(patch_async_client, monkeypatch) -> None:
    async def failing_resolver(host: str, port: int) -> list[tuple[Any, ...]]:
        raise socket.gaierror("name resolution failed")

    monkeypatch.setattr(
        "app.features.ai_providers.validation._default_resolver", failing_resolver
    )
    provider = OllamaProvider(base_url="http://cadastro.local:11434", model="llama3")

    with pytest.raises(AIProviderError):
        await provider.generate(command())

    assert patch_async_client.instances == []


# SDD: SEC-001(b)/H-1 — IP privado legítimo (rede interna do Ollama do piloto,
# calibração aceita na §7.1 do security assessment / R-17) passa e a conexão
# acontece normalmente.
@pytest.mark.asyncio
async def test_ollama_connects_to_legitimate_private_ip(
    patch_resolver, patch_async_client
) -> None:
    patch_resolver(PRIVATE_IP)
    provider = OllamaProvider(base_url="http://ollama:11434", model="llama3")

    result = await provider.generate(command())

    assert result.provider == "ollama"
    assert patch_async_client.instances[0].calls == [("POST", "/api/generate")]


@pytest.mark.asyncio
async def test_ollama_test_connection_passes_for_legitimate_private_ip(
    patch_resolver, patch_async_client
) -> None:
    patch_resolver(PRIVATE_IP)
    provider = OllamaProvider(base_url="http://ollama:11434", model="llama3")

    reason = await provider.test_connection()

    assert reason == CONNECTION_OK
    assert patch_async_client.instances[0].calls == [("GET", "/api/tags")]


# SDD: SEC-001(b)/H-1 — o caminho legado com cliente injetado (suíte imutável
# `test_ollama.py`) não executa a verificação: o contrato público do adapter e
# os testes existentes permanecem válidos sem alteração.
@pytest.mark.asyncio
async def test_injected_client_bypasses_production_guard(monkeypatch) -> None:
    async def exploding_resolver(host: str, port: int) -> list[tuple[Any, ...]]:
        raise AssertionError("resolver must not be called for injected clients")

    monkeypatch.setattr(
        "app.features.ai_providers.validation._default_resolver", exploding_resolver
    )

    class FakeAsyncClient:
        async def post(self, url: str, **kwargs: Any) -> httpx.Response:
            return httpx.Response(
                200,
                json={"model": "llama3", "response": "ok"},
                request=httpx.Request("POST", url),
            )

        async def aclose(self) -> None:
            pass

    provider = OllamaProvider(base_url="http://ollama", model="llama3", client=FakeAsyncClient())

    result = await provider.generate(command())

    assert result.result == "ok"