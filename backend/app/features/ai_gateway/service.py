# SDD: RN-002, RN-003, NFR-MVP-004, NFR-MVP-008
import logging

from ...shared.observability.request_context import get_correlation_id
from .domain.entities import AIGenerationCommand, ProviderGeneration
from .errors import AIProviderError, AIProviderNotActiveError
from .protocols import AIProvider, ProviderResolver, UsageRecorder
from .schemas.requests import AIGenerationRequest
from .schemas.responses import AIGenerationResponse, ProviderUsageResponse

logger = logging.getLogger(__name__)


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
        # SDD: REQ-AI-010, RN-AI-006, A-7 (parâmetro aditivo e opcional — sem
        # gravador injetado nenhum registro de uso é escrito; contratos legados
        # permanecem válidos, NFR-MVP-010).
        usage_recorder: UsageRecorder | None = None,
    ) -> None:
        if provider is None and resolver is None:
            raise ValueError("AIGatewayService requires a provider or a resolver")
        self._provider = provider
        self._resolver = resolver
        self._usage_recorder = usage_recorder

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
        # SDD: REQ-AI-010, RN-AI-006, A-7 — registro best-effort do uso da
        # operação (tokens + custo quando houver preço na tabela); falha de
        # gravação NÃO derruba a operação de IA.
        if self._usage_recorder is not None:
            await self._record_usage(command, generated, request)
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

    # SDD: REQ-AI-010, RN-AI-006, A-7 — gravação best-effort do uso da operação.
    # Falha de gravação NÃO derruba a operação de IA: o erro é engolido e
    # registrado em log sem segredo (nenhum valor de chave/token é logado). Sem
    # tenant no comando (caminho legado) nenhum registro é escrito.
    async def _record_usage(
        self,
        command: AIGenerationCommand,
        generated: ProviderGeneration,
        request: AIGenerationRequest,
    ) -> None:
        if self._usage_recorder is None or not command.tenant_id:
            return
        usage = getattr(generated, "usage", None)
        try:
            await self._usage_recorder.record_operation(
                tenant_id=command.tenant_id,
                provider=generated.provider,
                model=generated.model,
                operation=command.task,
                correlation_id=request.correlation_id or get_correlation_id() or "",
                prompt_tokens=usage.prompt_tokens if usage is not None else None,
                completion_tokens=usage.completion_tokens if usage is not None else None,
            )
        except Exception:
            logger.warning(
                "AI usage record failed (tenant=%s operation=%s) — resultado da operação preservado",
                command.tenant_id,
                command.task,
                exc_info=True,
            )