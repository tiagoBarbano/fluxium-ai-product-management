# SDD: REQ-AI-006, RN-AI-005
import json
from typing import Any

from ..domain.entities import AIGenerationCommand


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