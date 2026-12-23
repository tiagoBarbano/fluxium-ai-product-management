# SDD: REQ-AI-006, REQ-AI-008, REQ-AI-009, REQ-AI-010, RN-AI-005, AC-AI-007, AC-AI-009,
# AC-AI-010
from typing import Any

import httpx
import pytest

from app.features.ai_gateway.domain.entities import AIGenerationCommand
from app.features.ai_gateway.errors import AIProviderError, AIProviderTimeoutError
from app.features.ai_gateway.providers.anthropic import AnthropicProvider

API_KEY = "sk-ant-top-secret-key"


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
        request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
    )


def command() -> AIGenerationCommand:
    return AIGenerationCommand(
        "assess",
        {"problem": "slow onboarding"},
        {"type": "object"},
        "p1",
        "c2",
        manual_content="rascunho",
    )


def provider(client: Any) -> AnthropicProvider:
    return AnthropicProvider("https://api.anthropic.com", "claude-test", API_KEY, client=client)


# SDD: AC-AI-007 — contrato do adapter: payload/headers esperados, resultado
# decodificado e provider/model propagados (RN-AI-005).
async def test_anthropic_posts_expected_payload_and_headers() -> None:
    client = FakeAsyncClient(
        response=_response(
            json={
                "model": "claude-test",
                "content": [{"type": "text", "text": '{"confidence": 0.75}'}],
            }
        )
    )

    result = await provider(client).generate(command())

    url, payload, headers = client.payload
    assert url == "/v1/messages"
    assert payload["model"] == "claude-test"
    assert payload["max_tokens"] == 4096
    assert payload["messages"][0]["role"] == "user"
    assert "slow onboarding" in payload["messages"][0]["content"]
    assert headers["x-api-key"] == API_KEY
    assert headers["anthropic-version"] == "2023-06-01"
    assert result.result == {"confidence": 0.75}
    assert result.provider == "anthropic"
    assert result.model == "claude-test"


# SDD: REQ-AI-010, premissa H7 — parsing de tokens de `usage.input_tokens`/
# `usage.output_tokens`.
async def test_anthropic_parses_token_usage() -> None:
    client = FakeAsyncClient(
        response=_response(
            json={
                "model": "claude-test",
                "content": [{"type": "text", "text": "ok"}],
                "usage": {"input_tokens": 120, "output_tokens": 34},
            }
        )
    )

    result = await provider(client).generate(command())

    assert result.usage is not None
    assert result.usage.prompt_tokens == 120
    assert result.usage.completion_tokens == 34


# SDD: NFR-MVP-004 — timeout e falha HTTP tipados.
async def test_anthropic_timeout_is_typed() -> None:
    client = FakeAsyncClient(error=httpx.ReadTimeout("timeout"))

    with pytest.raises(AIProviderTimeoutError) as error:
        await provider(client).generate(command())

    assert error.value.manual_content == "rascunho"


async def test_anthropic_http_failure_is_typed() -> None:
    client = FakeAsyncClient(response=_response(status=503))

    with pytest.raises(AIProviderError) as error:
        await provider(client).generate(command())

    assert error.value.manual_content == "rascunho"


# SDD: REQ-AI-008, SEC-004 — a mensagem de erro nunca ecoa a credencial nem
# headers do request.
async def test_anthropic_error_does_not_echo_credentials() -> None:
    client = FakeAsyncClient(error=httpx.ConnectError("connection refused"))

    with pytest.raises(AIProviderError) as error:
        await provider(client).generate(command())

    # SDD: SEC-004 — mensagem genérica; headers (`x-api-key`) não são ecoados.
    assert API_KEY not in str(error.value)
    assert "x-api-key" not in str(error.value)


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
async def test_anthropic_test_connection(client: Any, expected: str) -> None:
    reason = await provider(client).test_connection()

    assert reason == expected
    assert API_KEY not in reason