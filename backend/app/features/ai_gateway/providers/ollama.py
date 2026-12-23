from typing import Any

import httpx

from ....config.settings import Settings, get_settings
from ..domain.entities import AIGenerationCommand, ProviderGeneration, ProviderUsage
from ..errors import AIProviderError, AIProviderTimeoutError
from ..protocols import CONNECTION_AUTH_FAILED, CONNECTION_OK, CONNECTION_UNAVAILABLE
from .common import (
    build_generation_prompt,
    decode_result,
    ensure_connection_endpoint_safe,
)

# SDD: RN-AI-002, decisão A-10/D6 — placeholder aceito como api_key para Ollama
# local (o Ollama normalmente não exige chave); o placeholder é criptografado e
# mascarado como qualquer chave e NÃO é enviado como credencial.
LOCAL_API_KEY_PLACEHOLDER = "local-not-required"


class OllamaProvider:
    name = "ollama"

    def __init__(
        self,
        settings: Settings | None = None,
        client: Any = None,
        timeout: float = 120.0,
        *,
        # SDD: REQ-AI-006, decisão A-5 — adapter parameterizado: base_url/model/
        # api_key vindos exclusivamente do cadastro (REQ-AI-011). Os defaults
        # preservam o comportamento legado (Settings + injeção de client),
        # mantendo `test_ollama.py` válido sem alteração (NFR-MVP-010).
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client
        self._timeout = timeout
        self._base_url = (base_url if base_url is not None else self._settings.ollama_base_url).rstrip("/")
        self._model = model if model is not None else self._settings.ollama_model
        self._api_key = api_key

    async def generate(self, command: AIGenerationCommand) -> ProviderGeneration:
        payload = {
            "model": self._model,
            "prompt": build_generation_prompt(command),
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
        client = self._client or httpx.AsyncClient(
            base_url=self._base_url,
            timeout=self._timeout,
        )
        try:
            # SDD: RN-AI-002/A-5 — `Authorization: Bearer` apenas quando há chave
            # real (o placeholder local não é enviado como credencial).
            if self._api_key and self._api_key != LOCAL_API_KEY_PLACEHOLDER:
                response = await client.post(
                    "/api/generate",
                    json=payload,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                )
            else:
                response = await client.post("/api/generate", json=payload)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError(
                self.name,
                "Ollama request timed out",
                manual_content=command.manual_content,
            ) from exc
        except httpx.HTTPError as exc:
            # SDD: REQ-AI-008, SEC-004 — mensagem genérica, sem eco de
            # headers/payload que possam conter a chave.
            raise AIProviderError(
                self.name,
                "Ollama request failed",
                manual_content=command.manual_content,
            ) from exc
        finally:
            if self._client is None:
                await client.aclose()

        data = response.json()
        return ProviderGeneration(
            result=decode_result(data.get("response", "")),
            provider=self.name,
            model=data.get("model") or self._model,
            # SDD: REQ-AI-010, premissa H7 — contagens de token de `/api/generate`
            # (`prompt_eval_count`/`eval_count`) propagadas como usage.
            usage=self._parse_usage(data),
        )

    @staticmethod
    def _parse_usage(data: dict[str, Any]) -> ProviderUsage | None:
        prompt_tokens = data.get("prompt_eval_count")
        completion_tokens = data.get("eval_count")
        if prompt_tokens is None and completion_tokens is None:
            return None
        return ProviderUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    async def test_connection(self) -> str:
        # SDD: REQ-AI-009 — chamada leve de verificação; motivo sem credencial.
        # SDD: SEC-001(b) (H-1) — IP resolvido validado antes da conexão de
        # produção; falha de segurança vira erro tipado (o service mapeia para
        # "unavailable" sem ecoar detalhes).
        if self._client is None:
            await ensure_connection_endpoint_safe(self._base_url, provider_name=self.name)
        client = self._client or httpx.AsyncClient(base_url=self._base_url, timeout=10.0)
        try:
            response = await client.get("/api/tags")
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