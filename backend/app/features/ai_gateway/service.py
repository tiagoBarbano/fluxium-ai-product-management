# SDD: RN-002, RN-003, NFR-MVP-004, NFR-MVP-008
from .domain.entities import AIGenerationCommand
from .errors import AIProviderError, AIProviderNotActiveError
from .protocols import AIProvider, ProviderResolver
from .schemas.requests import AIGenerationRequest
from .schemas.responses import AIGenerationResponse, ProviderUsageResponse


def _normalize_confidence(value: object) -> float:
    confidence = float(value)
    if 1.0 < confidence <= 100.0:
        return confidence / 100.0
    return confidence


class AIGatewayService:
    def __init__(
        self,
        provider: AIProvider | None = None,
        *,
        # SDD: REQ-AI-006/REQ-AI-011, A-1 (parâmetro aditivo e opcional — a chamada
        # legada `AIGatewayService(provider)` permanece válida; com resolver
        # injetado o provedor é resolvido a cada generate pelo tenant do comando).
        resolver: ProviderResolver | None = None,
    ) -> None:
        if provider is None and resolver is None:
            raise ValueError("AIGatewayService requires a provider or a resolver")
        self._provider = provider
        self._resolver = resolver

    async def generate(self, request: AIGenerationRequest) -> AIGenerationResponse:
        command = AIGenerationCommand(
            task=request.task,
            context=request.context,
            output_schema=request.output_schema,
            prompt_version=request.prompt_version,
            context_version=request.context_version,
            language=request.language,
            manual_content=request.manual_content,
            tenant_id=request.tenant_id,
        )
        try:
            provider = await self._resolve_provider(command)
        except AIProviderError as exc:
            # SDD: RN-AI-001/RN-AI-004 — falha tipada de resolução preserva o
            # conteúdo manual (operação manual permanece disponível — REQ-MVP-010).
            if exc.manual_content is None:
                exc.manual_content = request.manual_content
            raise
        try:
            generated = await provider.generate(command)
        except AIProviderError:
            raise
        except Exception as exc:
            raise AIProviderError(
                getattr(provider, "name", "unknown"),
                "AI provider failed",
                manual_content=request.manual_content,
            ) from exc
        result = generated.result
        result_fields = result if isinstance(result, dict) else {}
        usage = getattr(generated, "usage", None)
        return AIGenerationResponse(
            result=result,
            confidence=_normalize_confidence(result_fields.get("confidence", 0.0)),
            missing_information=result_fields.get("missing_information", []),
            open_questions=result_fields.get("open_questions", []),
            provider=generated.provider,
            model=generated.model,
            prompt_version=request.prompt_version,
            context_version=request.context_version,
            # SDD: REQ-AI-010 (campo aditivo fora da serialização — ver responses.py;
            # consumo em ai_usage_records pertence ao passo 6).
            usage=ProviderUsageResponse(
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
            )
            if usage is not None
            else None,
        )

    # SDD: REQ-AI-006, A-1 — resolução por operação: com resolver, o provedor é
    # resolvido a cada generate (sem cache congelado — SEC-007/A-8/R-4), de modo que
    # alteração/seleção valem para as operações subsequentes (REQ-AI-003/AC-AI-004).
    async def _resolve_provider(self, command: AIGenerationCommand) -> AIProvider:
        if self._resolver is None:
            return self._provider  # type: ignore[return-value]
        if not command.tenant_id:
            raise AIProviderNotActiveError(
                command.tenant_id, manual_content=command.manual_content
            )
        try:
            return await self._resolver.resolve(command.tenant_id)
        except AIProviderError:
            raise
        except Exception as exc:
            raise AIProviderNotActiveError(
                command.tenant_id, manual_content=command.manual_content
            ) from exc