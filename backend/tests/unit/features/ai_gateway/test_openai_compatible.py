# SDD: REQ-AI-006, REQ-AI-008, REQ-AI-009, REQ-AI-010, RN-AI-005, AC-AI-007, AC-AI-009,
# AC-AI-010
from typing import Any

import httpx
import pytest

from app.features.ai_gateway.domain.entities import AIGenerationCommand
from app.features.ai_gateway.errors import AIProviderError, AIProviderTimeoutError
from app.features.ai_gateway.providers.openai_compatible import OpenAICompatibleProvider

API_KEY = "sk-openai-top-secret-key"


class FakeAsyncClient:
    def __init__(self, response: httpx.Response | None = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.payload: tuple[str, dict, dict | None] | None = None

    async def post(self, url: str, *, json: dict, headers: dict | None = None) -> httpx.Response:
        self.payload = (url, json, headers)
        if self.error is not None:
            raise self.error
        return self.response


def _response(status: int = 200, json: dict | None = None) -> httpx.Response:
    return httpx.Response(
        status,
        json=json or {},
        request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"),
    )


def command() -> AIGenerationCommand:
    return AIGenerationCommand("assess", {"problem": "slow onboarding"}, {"type": "object"}, "p1", "c2")


def provider(client: Any) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider("https://api.openai.com", "gpt-test", API_KEY, client=client)


# SDD: AC-AI-007 — contrato do adapter: payload/headers esperados, resultado
# decodificado e provider/model propagados (RN-AI-005).
async def test_openai_compatible_posts_expected_payload_and_headers() -> None:
    client = FakeAsyncClient(
        response=_response(
            json={
                "model": "gpt-test",
                "choices": [{"message": {"role": "assistant", "content": '{"confidence": 0.6}'}}],
            }
        )
    )

    result = await provider(client).generate(command())

    url, payload, headers = client.payload
    assert url == "/v1/chat/completions"
    assert payload["model"] == "gpt-test"
    assert payload["stream"] is False
    assert payload["messages"][0]["role"] == "user"
    assert "slow onboarding" in payload["messages"][0]["content"]
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert result.result == {"confidence": 0.6}
    assert result.provider == "openai_compatible"
    assert result.model == "gpt-test"


# SDD: REQ-AI-010, premissa H7 — parsing de tokens de `usage.prompt_tokens`/
# `usage.completion_tokens`.
async def test_openai_compatible_parses_token_usage() -> None:
    client = FakeAsyncClient(
        response=_response(
            json={
                "model": "gpt-test",
                "choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 200, "completion_tokens": 55},
            }
        )
    )

    result = await provider(client).generate(command())

    assert result.usage is not None
    assert result.usage.prompt_tokens == 200
    assert result.usage.completion_tokens == 55


# SDD: NFR-MVP-004 — timeout e falha HTTP tipados.
async def test_openai_compatible_timeout_is_typed() -> None:
    client = FakeAsyncClient(error=httpx.ReadTimeout("timeout"))

    with pytest.raises(AIProviderTimeoutError) as error:
        await provider(client).generate(command())

    assert error.value.provider == "openai_compatible"


async def test_openai_compatible_http_failure_is_typed() -> None:
    client = FakeAsyncClient(response=_response(status=429))

    with pytest.raises(AIProviderError) as error:
        await provider(client).generate(command())

    assert error.value.provider == "openai_compatible"


# SDD: REQ-AI-008, SEC-004 — a mensagem de erro nunca ecoa a credencial nem
# headers do request.
async def test_openai_compatible_error_does_not_echo_credentials() -> None:
    client = FakeAsyncClient(error=httpx.ConnectError("connection refused"))

    with pytest.raises(AIProviderError) as error:
        await provider(client).generate(command())

    assert API_KEY not in str(error.value)
    assert "Authorization" not in str(error.value)


# SDD: AC-AI-010 — teste de conexão: ok/auth_failed/unavailable; motivo sem
# credencial.
@pytest.mark.parametrize(
    ("client", "expected"),
    [
        (FakeAsyncClient(response=_response()), "ok"),
        (FakeAsyncClient(response=_response(status=401)), "auth_failed"),
        (FakeAsyncClient(response=_response(status=403)), "auth_failed"),
        (FakeAsyncClient(response=_response(status=500)), "unavailable"),
        (FakeAsyncClient(error=httpx.ReadTimeout("timeout")), "unavailable"),
        (FakeAsyncClient(error=httpx.ConnectError("down")), "unavailable"),
    ],
)
async def test_openai_compatible_test_connection(client: Any, expected: str) -> None:
    reason = await provider(client).test_connection()

    assert reason == expected
    assert API_KEY not in reason


# SDD: REQ-HN-001, AC-HN-001 — merge do httpx sem sufixo /v1: base_url
# http://192.168.0.238:8080 gera exatamente
# http://192.168.0.238:8080/v1/chat/completions (cliente real httpx com
# MockTransport — sem DNS nem POST ao vivo).
async def test_openai_compatible_merge_without_v1_suffix() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={
                "model": "strata-local",
                "choices": [{"message": {"content": '{"confidence": 0.6}'}}],
            },
            request=request,
        )

    client = httpx.AsyncClient(
        base_url="http://192.168.0.238:8080",
        transport=httpx.MockTransport(handler),
        timeout=120.0,
    )
    try:
        result = await OpenAICompatibleProvider(
            "http://192.168.0.238:8080", "strata-local", API_KEY, client=client
        ).generate(command())
    finally:
        await client.aclose()

    assert len(captured) == 1
    assert str(captured[0].url) == "http://192.168.0.238:8080/v1/chat/completions"
    assert result.provider == "openai_compatible"
    assert result.model == "strata-local"