# SDD: REQ-AI-006, RN-AI-005
import json
import logging
from typing import Any

from ..domain.entities import AIGenerationCommand
from ..errors import AIProviderError

logger = logging.getLogger(__name__)


def build_generation_prompt(command: AIGenerationCommand) -> str:
    # SDD: RN-AI-005 — mesmo prompt estruturado para todos os adapters (ollama,
    # anthropic, openai_compatible), preservando o comportamento legado do gateway.
    language_name = {
        "pt-BR": "Brazilian Portuguese",
        "en-US": "English",
    }.get(command.language, command.language)
    return json.dumps(
        {
            "instruction": f"Respond exclusively in {language_name}. Keep every textual field in this language.",
            "task": command.task,
            "context": command.context,
            "output_schema": command.output_schema,
            "prompt_version": command.prompt_version,
            "context_version": command.context_version,
            "language": command.language,
            "manual_content": command.manual_content,
        },
        ensure_ascii=True,
    )


def decode_result(value: Any) -> Any:
    # SDD: REQ-AI-006 — decodificação de JSON embutido na resposta do modelo.
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


# SDD: REQ-AI-006/009, SEC-001(b) — verificação do IP RESOLVIDO antes da conexão
# (correção do achado H-1 do code review; restrição pré-código do security
# assessment incorporada ao caminho de produção dos três adapters). A blocklist
# metadata/link-local e a resolução são reutilizadas de
# `ai_providers.validation.assert_resolved_endpoint_safe` (sem duplicação).
async def ensure_connection_endpoint_safe(
    base_url: str,
    *,
    provider_name: str,
    manual_content: Any = None,
) -> None:
    # Import tardio: `ai_providers.validation` pertence a um pacote que depende
    # deste (`ai_providers.registry` importa os adapters) — um import de módulo
    # topo criaria ciclo entre as features; no momento da chamada tudo já está
    # carregado.
    from ...ai_providers.validation import (
        AIProviderValidationError,
        assert_resolved_endpoint_safe,
    )

    try:
        await assert_resolved_endpoint_safe(base_url)
    except AIProviderValidationError:
        # SDD: SEC-004 — motivo genérico ao chamador (não ecoa o endereço nem o
        # motivo do bloqueio); diagnóstico interno apenas em log, sem segredo.
        logger.warning(
            "AI provider endpoint failed resolved-IP validation (provider=%s)",
            provider_name,
            exc_info=True,
        )
        raise AIProviderError(
            provider_name,
            "AI provider endpoint failed security validation",
            manual_content=manual_content,
        )