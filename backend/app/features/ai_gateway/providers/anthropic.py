# SDD: REQ-AI-006, REQ-AI-008, REQ-AI-009, REQ-AI-010
# Decisão A-2: httpx puro, sem SDK (zero dependência nova).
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

ANTHROPIC_VERSION = "2023-06-01"
# A Messages API exige `max_tokens`; valor padrão conservador para o piloto.
DEFAULT_MAX_TOKENS = 4096
CONNECTION_TEST_MAX_TOKENS = 1


class AnthropicProvider:
    name = "anthropic"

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
        return {
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        }

    async def generate(self, command: AIGenerationCommand) -> ProviderGeneration:
        payload = {
            "model": self._model,
            "max_tokens": DEFAULT_MAX_TOKENS,
            "messages": [{"role": "user", "content": build_generation_prompt(command)}],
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
            response = await client.post("/v1/messages", json=payload, headers=self._headers())
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError(
                self.name,
                "Anthropic request timed out",
                manual_content=command.manual_content,
            ) from exc
        except httpx.HTTPError as exc:
            # SDD: REQ-AI-008, SEC-004 — mensagem genérica; nunca ecoa headers
            # (`x-api-key`) nem payload com a chave.
            raise AIProviderError(
                self.name,
                "Anthropic request failed",
                manual_content=command.manual_content,
            ) from exc
        finally:
            if self._client is None:
                await client.aclose()

        data = response.json()
        return ProviderGeneration(
            result=decode_result(_extract_text(data)),
            provider=self.name,
            model=data.get("model") or self._model,
            # SDD: REQ-AI-010, premissa H7 — `usage.input_tokens`/`usage.output_tokens`.
            usage=ProviderUsage(
                prompt_tokens=(data.get("usage") or {}).get("input_tokens"),
                completion_tokens=(data.get("usage") or {}).get("output_tokens"),
            ),
        )

    async def test_connection(self) -> str:
        # SDD: REQ-AI-009 — request mínimo de mensagens com a chave cadastrada;
        # motivo sem credencial.
        payload = {
            "model": self._model,
            "max_tokens": CONNECTION_TEST_MAX_TOKENS,
            "messages": [{"role": "user", "content": "ping"}],
        }
        # SDD: SEC-001(b) (H-1) — IP resolvido validado antes da conexão de
        # produção; falha de segurança vira erro tipado (o service mapeia para
        # "unavailable" sem ecoar detalhes).
        if self._client is None:
            await ensure_connection_endpoint_safe(self._base_url, provider_name=self.name)
        client = self._client or httpx.AsyncClient(base_url=self._base_url, timeout=10.0)
        try:
            response = await client.post("/v1/messages", json=payload, headers=self._headers())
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


def _extract_text(data: dict[str, Any]) -> str:
    blocks = data.get("content")
    if not isinstance(blocks, list):
        return ""
    return "".join(
        block.get("text", "")
        for block in blocks
        if isinstance(block, dict) and isinstance(block.get("text"), str)
    )