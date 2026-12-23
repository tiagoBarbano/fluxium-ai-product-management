# SDD: REQ-AI-006, REQ-AI-008, REQ-AI-009, REQ-AI-010
# Decisão A-2: httpx puro, sem SDK. Cobre OpenAI, Azure OpenAI e gateways
# compatíveis (decisão D4 — caso "Copilot" do PO).
from typing import Any

import httpx

from ..domain.entities import AIGenerationCommand, ProviderGeneration, ProviderUsage
from ..errors import AIProviderError, AIProviderTimeoutError
from ..protocols import CONNECTION_AUTH_FAILED, CONNECTION_OK, CONNECTION_UNAVAILABLE
from .common import (
    build_generation_prompt,
    decode_result,
    ensure_connection_endpoint_safe,
)

CONNECTION_TEST_MAX_TOKENS = 1


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        timeout: float = 120.0,
        client: Any = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._api_key = api_key
        self._timeout = timeout
        self._client = client

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_key}"}

    async def generate(self, command: AIGenerationCommand) -> ProviderGeneration:
        payload = {
            "model": self._model,
            "messages": [{"role": "user", "content": build_generation_prompt(command)}],
            "stream": False,
        }
        # SDD: SEC-001(b) (H-1) — o IP RESOLVIDO do endpoint é validado contra a
        # blocklist metadata/link-local antes da conexão de produção (o adapter
        # cria o próprio cliente). Com cliente injetado (caminho de teste legado),
        # a verificação é responsabilidade de quem o injetou.
        if self._client is None:
            await ensure_connection_endpoint_safe(
                self._base_url,
                provider_name=self.name,
                manual_content=command.manual_content,
            )
        client = self._client or httpx.AsyncClient(base_url=self._base_url, timeout=self._timeout)
        try:
            response = await client.post(
                "/v1/chat/completions", json=payload, headers=self._headers()
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError(
                self.name,
                "OpenAI-compatible request timed out",
                manual_content=command.manual_content,
            ) from exc
        except httpx.HTTPError as exc:
            # SDD: REQ-AI-008, SEC-004 — mensagem genérica; nunca ecoa headers
            # (`Authorization`) nem payload com a chave.
            raise AIProviderError(
                self.name,
                "OpenAI-compatible request failed",
                manual_content=command.manual_content,
            ) from exc
        finally:
            if self._client is None:
                await client.aclose()

        data = response.json()
        return ProviderGeneration(
            result=decode_result(_extract_message_content(data)),
            provider=self.name,
            model=data.get("model") or self._model,
            # SDD: REQ-AI-010, premissa H7 — `usage.prompt_tokens`/`usage.completion_tokens`.
            usage=ProviderUsage(
                prompt_tokens=(data.get("usage") or {}).get("prompt_tokens"),
                completion_tokens=(data.get("usage") or {}).get("completion_tokens"),
            ),
        )

    async def test_connection(self) -> str:
        # SDD: REQ-AI-009 — request mínimo de chat completions com a chave
        # cadastrada; motivo sem credencial.
        payload = {
            "model": self._model,
            "messages": [{"role": "user", "content": "ping"}],
            "max_tokens": CONNECTION_TEST_MAX_TOKENS,
            "stream": False,
        }
        # SDD: SEC-001(b) (H-1) — IP resolvido validado antes da conexão de
        # produção; falha de segurança vira erro tipado (o service mapeia para
        # "unavailable" sem ecoar detalhes).
        if self._client is None:
            await ensure_connection_endpoint_safe(self._base_url, provider_name=self.name)
        client = self._client or httpx.AsyncClient(base_url=self._base_url, timeout=10.0)
        try:
            response = await client.post(
                "/v1/chat/completions", json=payload, headers=self._headers()
            )
            if response.status_code in (401, 403):
                return CONNECTION_AUTH_FAILED
            response.raise_for_status()
            return CONNECTION_OK
        except httpx.TimeoutException:
            return CONNECTION_UNAVAILABLE
        except httpx.HTTPError:
            return CONNECTION_UNAVAILABLE
        finally:
            if self._client is None:
                await client.aclose()


def _extract_message_content(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    return content if isinstance(content, str) else ""