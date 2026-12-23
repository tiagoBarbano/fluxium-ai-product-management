# SDD: REQ-AI-006, REQ-AI-010, RN-AI-002, RN-AI-005, AC-AI-007, AC-AI-010,
# AC-AI-011 (premissa H7 — parsing de tokens do Ollama), decisão A-5
# Extensão aditiva dos testes de `test_ollama.py` (que permanece imutável —
# NFR-MVP-010/R-14): parsing de usage e comportamento de Authorization.
from types import SimpleNamespace

import httpx
import pytest

from app.features.ai_gateway.domain.entities import AIGenerationCommand
from app.features.ai_gateway.providers.ollama import (
    LOCAL_API_KEY_PLACEHOLDER,
    OllamaProvider,
)


class FakeAsyncClient:
    def __init__(self, response: httpx.Response | None = None) -> None:
        self.response = response
        self.payload: tuple[str, dict, dict | None] | None = None

    async def post(self, url: str, *, json: dict, headers: dict | None = None) -> httpx.Response:
        self.payload = (url, json, headers)
        return self.response


def _response(json: dict) -> httpx.Response:
    return httpx.Response(
        200,
        json=json,
        request=httpx.Request("POST", "http://ollama/api/generate"),
    )


def command() -> AIGenerationCommand:
    return AIGenerationCommand("assess", {"problem": "x"}, {"type": "object"}, "p1", "c1")


def _legacy_settings() -> SimpleNamespace:
    return SimpleNamespace(ollama_base_url="http://ollama", ollama_model="llama3")


# SDD: AC-AI-011/H7 — `prompt_eval_count`/`eval_count` de `/api/generate`
# propagados como usage.
@pytest.mark.asyncio
async def test_ollama_parses_token_usage() -> None:
    client = FakeAsyncClient(
        _response(
            {
                "model": "llama3",
                "response": "ok",
                "prompt_eval_count": 80,
                "eval_count": 25,
            }
        )
    )

    result = await OllamaProvider(_legacy_settings(), client=client).generate(command())

    assert result.usage is not None
    assert result.usage.prompt_tokens == 80
    assert result.usage.completion_tokens == 25


@pytest.mark.asyncio
async def test_ollama_usage_is_none_when_provider_omits_counts() -> None:
    client = FakeAsyncClient(_response({"model": "llama3", "response": "ok"}))

    result = await OllamaProvider(_legacy_settings(), client=client).generate(command())

    assert result.usage is None


# SDD: RN-AI-002/decisão A-5 — placeholder `local-not-required` NÃO é enviado
# como credencial (nenhum header Authorization).
@pytest.mark.asyncio
async def test_ollama_does_not_send_placeholder_as_credential() -> None:
    client = FakeAsyncClient(_response({"model": "llama3", "response": "ok"}))
    provider = OllamaProvider(
        _legacy_settings(),
        client=client,
        api_key=LOCAL_API_KEY_PLACEHOLDER,
    )

    await provider.generate(command())

    assert client.payload is not None
    assert client.payload[2] is None


@pytest.mark.asyncio
async def test_ollama_sends_bearer_header_only_with_real_key() -> None:
    client = FakeAsyncClient(_response({"model": "llama3", "response": "ok"}))
    provider = OllamaProvider(_legacy_settings(), client=client, api_key="sk-real-key")

    await provider.generate(command())

    assert client.payload is not None
    assert client.payload[2] == {"Authorization": "Bearer sk-real-key"}


# SDD: decisão A-5 — defaults legados preservados (Settings + injeção de client);
# cadastro (base_url/model) tem precedência quando informado.
def test_ollama_legacy_defaults_are_preserved() -> None:
    provider = OllamaProvider(_legacy_settings(), client=object())

    assert provider._base_url == "http://ollama"
    assert provider._model == "llama3"
    assert provider._api_key is None


def test_ollama_registration_values_take_precedence() -> None:
    provider = OllamaProvider(
        _legacy_settings(),
        client=object(),
        base_url="http://cadastro.local:11434",
        model="modelo-livre",
    )

    assert provider._base_url == "http://cadastro.local:11434"
    assert provider._model == "modelo-livre"


@pytest.mark.asyncio
async def test_ollama_test_connection_reports_credential_free_reasons() -> None:
    from app.features.ai_gateway.protocols import (
        CONNECTION_AUTH_FAILED,
        CONNECTION_OK,
        CONNECTION_UNAVAILABLE,
    )

    class FakeGetClient:
        def __init__(self, response: httpx.Response | None = None, error: Exception | None = None):
            self.response = response
            self.error = error

        async def get(self, url: str) -> httpx.Response:
            if self.error is not None:
                raise self.error
            return self.response

    async def _tags(status: int = 200) -> str:
        client = FakeGetClient(
            httpx.Response(status, json={}, request=httpx.Request("GET", "http://ollama/api/tags"))
        )
        return await OllamaProvider(_legacy_settings(), client=client).test_connection()

    assert await _tags(200) == CONNECTION_OK
    assert await _tags(401) == CONNECTION_AUTH_FAILED
    assert await _tags(403) == CONNECTION_AUTH_FAILED
    assert await _tags(500) == CONNECTION_UNAVAILABLE