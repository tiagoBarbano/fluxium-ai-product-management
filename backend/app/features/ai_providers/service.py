# SDD: REQ-AI-001, REQ-AI-002, REQ-AI-003, REQ-AI-004, REQ-AI-005, REQ-AI-009,
# REQ-AI-013, RN-AI-001..004, NFR-AI-001/002
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pymongo.errors import DuplicateKeyError

from ...shared.audit.service import AuditService
from ...shared.observability.request_context import get_correlation_id, get_trace_id
from ..ai_gateway.protocols import AIProvider, CONNECTION_OK
from .crypto import AIKeyDecryptionError, APIKeyCipher, mask_api_key
from .domain.entities import AIProviderConfig
from .errors import AIProviderDuplicateNameError, AIProviderNotFoundError, AIProviderNotActiveError
from .registry import build_provider, config_from_document
from .repository import AIProviderRepository
from .schemas.requests import CreateAIProviderRequest, UpdateAIProviderRequest
from .schemas.responses import AIProviderResponse, TestConnectionResponse
from .validation import validate_api_key, validate_base_url, validate_kind

# SDD: REQ-AI-009 — timeout curto para não bloquear a UI.
CONNECTION_TEST_TIMEOUT_SECONDS = 10.0

logger = logging.getLogger(__name__)


class AIProviderService:
    def __init__(
        self,
        repository: AIProviderRepository,
        cipher: APIKeyCipher,
        audit: AuditService | None = None,
        provider_factory: Callable[[AIProviderConfig], AIProvider] | None = None,
    ) -> None:
        self._repository = repository
        self._cipher = cipher
        self._audit = audit
        # SDD: REQ-AI-009 — fábrica injetável para os testes de conexão (o padrão
        # constrói o adapter do kind com timeout curto).
        self._connection_factory = provider_factory or (
            lambda config: build_provider(
                config, cipher, timeout=CONNECTION_TEST_TIMEOUT_SECONDS
            )
        )

    # SDD: REQ-AI-001, SEC-006, SEC-008 — listagem tenant-scoped com limite
    # explícito; resposta sem a chave em claro (apenas masking).
    async def list_providers(self, tenant_id: str, limit: int = 50) -> list[AIProviderResponse]:
        documents = await self._repository.find_by_tenant(tenant_id, limit=limit)
        in_use_provider_id = await self._repository.find_in_use_provider_id(tenant_id)
        return [
            self._to_response(document, in_use_provider_id=in_use_provider_id)
            for document in documents
        ]

    # SDD: REQ-AI-002, AC-AI-003, AC-AI-008 — criação validada, chave
    # criptografada (REQ-AI-007) e auditada (REQ-AI-013).
    async def create_provider(
        self,
        tenant_id: str,
        request: CreateAIProviderRequest,
        actor: str,
    ) -> AIProviderResponse:
        kind = validate_kind(request.kind)
        base_url = validate_base_url(kind, request.base_url)
        api_key = validate_api_key(kind, request.api_key)
        name = request.name.strip()
        if await self._repository.find_by_name(tenant_id, name) is not None:
            raise AIProviderDuplicateNameError()
        now = datetime.now(UTC)
        document: dict[str, Any] = {
            "id": str(uuid4()),
            "tenant_id": tenant_id,
            "name": name,
            "kind": kind,
            "base_url": base_url,
            "model": request.model.strip(),
            # SDD: REQ-AI-007 — fail-closed: sem chave-mestra, `encrypt` lança
            # erro tipado e nenhuma escrita em texto claro ocorre.
            "api_key_ciphertext": self._cipher.encrypt(api_key),
            "active": request.active,
            "created_at": now,
            "updated_at": now,
            "created_by": actor,
            "updated_by": actor,
        }
        try:
            await self._repository.create(document)
        except DuplicateKeyError as exc:
            # SDD: REQ-AI-002, AC-AI-003 (achado L-1 do code review) — criação
            # concorrente entre o check-then-insert acima e o insert: o índice
            # único `tenant_id+name` converte a corrida em 409 tipado (o router
            # já mapeia `AIProviderDuplicateNameError` → 409).
            raise AIProviderDuplicateNameError() from exc
        await self._record_audit(
            tenant_id=tenant_id,
            actor=actor,
            action="ai_provider.created",
            document=document,
        )
        return self._to_response(document, in_use_provider_id=None)

    # SDD: REQ-AI-003, AC-AI-004 — alteração parcial auditada; vale para as
    # operações subsequentes (o resolver reconstrói o adapter a cada operação —
    # sem cache congelado, R-4).
    async def update_provider(
        self,
        tenant_id: str,
        provider_id: str,
        request: UpdateAIProviderRequest,
        actor: str,
    ) -> AIProviderResponse:
        document = await self._require_document(tenant_id, provider_id)
        updates: dict[str, Any] = {}
        if request.name is not None:
            name = request.name.strip()
            if name != document["name"]:
                if await self._repository.find_by_name(tenant_id, name) is not None:
                    raise AIProviderDuplicateNameError()
                updates["name"] = name
        if request.base_url is not None:
            updates["base_url"] = validate_base_url(document["kind"], request.base_url)
        if request.model is not None:
            updates["model"] = request.model.strip()
        if request.api_key is not None:
            updates["api_key_ciphertext"] = self._cipher.encrypt(
                validate_api_key(document["kind"], request.api_key)
            )
        if request.active is not None:
            # SDD: RN-AI-003 — reativação via alteração de situação.
            updates["active"] = request.active
        if not updates:
            return self._to_response(document, in_use_provider_id=None)
        updates["updated_at"] = datetime.now(UTC)
        updates["updated_by"] = actor
        try:
            updated = await self._repository.update_fields(tenant_id, provider_id, updates)
        except DuplicateKeyError as exc:
            # SDD: REQ-AI-003 (achado L-1 do code review) — rename concorrente:
            # o índice único `tenant_id+name` (único índice único desta coleção
            # tocado pelo update) converte a corrida em 409 tipado.
            raise AIProviderDuplicateNameError() from exc
        final_document = updated or {**document, **updates}
        await self._record_audit(
            tenant_id=tenant_id,
            actor=actor,
            action="ai_provider.updated",
            document=final_document,
        )
        return self._to_response(final_document, in_use_provider_id=None)

    # SDD: REQ-AI-004, AC-AI-005, RN-AI-004/RN-AI-007 — desativação sem
    # exclusão física; a seleção em uso NÃO é apagada (histórico), mas a
    # resolução subsequentemente falha tipadamente (AIProviderNotActiveError no
    # gateway) até nova seleção.
    async def deactivate_provider(
        self,
        tenant_id: str,
        provider_id: str,
        actor: str,
    ) -> AIProviderResponse:
        document = await self._require_document(tenant_id, provider_id)
        updates = {
            "active": False,
            "updated_at": datetime.now(UTC),
            "updated_by": actor,
        }
        updated = await self._repository.update_fields(tenant_id, provider_id, updates)
        final_document = updated or {**document, **updates}
        await self._record_audit(
            tenant_id=tenant_id,
            actor=actor,
            action="ai_provider.deactivated",
            document=final_document,
        )
        return self._to_response(final_document, in_use_provider_id=None)

    # SDD: REQ-AI-005, RN-AI-001, SEC-007 — seleção única por tenant, atômica
    # (replace_one + upsert na coleção `ai_provider_selections`); auditada.
    async def select_provider(
        self,
        tenant_id: str,
        provider_id: str,
        actor: str,
    ) -> AIProviderResponse:
        document = await self._require_document(tenant_id, provider_id)
        if not document.get("active", False):
            raise AIProviderNotActiveError()
        await self._repository.select_provider(
            tenant_id, provider_id, actor, datetime.now(UTC)
        )
        await self._record_audit(
            tenant_id=tenant_id,
            actor=actor,
            action="ai_provider.selected",
            document=document,
        )
        return self._to_response(document, in_use_provider_id=provider_id)

    # SDD: REQ-AI-009, AC-AI-010, SEC-004/SEC-005 — teste de conexão: não altera
    # o estado do provedor nem da seleção; motivo sem credencial; evento de
    # auditoria sem material credencial (actor = subject do ADMIN).
    async def test_connection(
        self,
        tenant_id: str,
        provider_id: str,
        actor: str,
    ) -> TestConnectionResponse:
        document = await self._require_document(tenant_id, provider_id)
        config = config_from_document(document)
        try:
            # SDD: SEC-001 — revalidação defensiva da URL antes da chamada.
            validate_base_url(config.kind, config.base_url)
            provider = self._connection_factory(config)
            reason = await provider.test_connection()
        except Exception:
            # SDD: REQ-AI-008, SEC-004 — nenhuma superfície ecoa a credencial nem
            # detalhes da falha; indisponibilidade é o motivo genérico.
            reason = "unavailable"
        ok = reason == CONNECTION_OK
        await self._record_audit(
            tenant_id=tenant_id,
            actor=actor,
            action="ai_provider.tested",
            document=document,
            metadata={"ok": ok, "reason": reason},
        )
        return TestConnectionResponse(ok=ok, reason=reason)

    async def _require_document(self, tenant_id: str, provider_id: str) -> dict[str, Any]:
        # SDD: SEC-008 — lookup tenant-scoped; recurso inexistente ou de outro
        # tenant → 404 opaco (não 403, para não revelar existência).
        document = await self._repository.find_by_id(tenant_id, provider_id)
        if document is None:
            raise AIProviderNotFoundError()
        return document

    # SDD: REQ-AI-008, NFR-AI-002, achado M-2 do code review — ciphertext
    # corrompido (ou de chave antiga pós-rotação incompleta) NÃO pode derrubar a
    # leitura inteira com 500 all-or-nothing: fallback POR LINHA com marcador
    # explícito + log warning sem segredo (o marcador não contém material da
    # chave nem do ciphertext).
    API_KEY_UNAVAILABLE_MARKER = "unavailable"

    def _masked_api_key(self, document: dict[str, Any]) -> str:
        try:
            return mask_api_key(self._cipher.decrypt(document["api_key_ciphertext"]))
        except AIKeyDecryptionError:
            logger.warning(
                "Stored AI provider api_key could not be decrypted (provider_id=%s kind=%s)",
                document.get("id"),
                document.get("kind"),
            )
            return self.API_KEY_UNAVAILABLE_MARKER

    def _to_response(
        self,
        document: dict[str, Any],
        *,
        in_use_provider_id: str | None,
    ) -> AIProviderResponse:
        # SDD: REQ-AI-008, NFR-AI-002 — masking `prefixo***`; a chave nunca é
        # retornada em claro.
        return AIProviderResponse(
            id=str(document["id"]),
            name=str(document["name"]),
            kind=str(document["kind"]),
            base_url=str(document["base_url"]),
            model=str(document["model"]),
            active=bool(document.get("active", False)),
            in_use=str(document["id"]) == in_use_provider_id,
            api_key_masked=self._masked_api_key(document),
            created_at=document["created_at"],
            updated_at=document["updated_at"],
            created_by=str(document.get("created_by", "")),
            updated_by=str(document.get("updated_by", "")),
        )

    async def _record_audit(
        self,
        *,
        tenant_id: str,
        actor: str,
        action: str,
        document: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        # SDD: REQ-AI-013, SEC-005 — metadados sem segredo (kind/model apenas);
        # escopo tenant (a aba ignora workspace — QO-002), logo workspace vazio.
        if self._audit is None:
            return
        await self._audit.record(
            tenant_id=tenant_id,
            workspace_id="",
            actor=actor,
            action=action,
            resource="ai_provider",
            resource_id=str(document["id"]),
            provider=str(document.get("kind", "")),
            model=str(document.get("model", "")),
            correlation_id=get_correlation_id() or None,
            trace_id=get_trace_id() or None,
            metadata=dict(metadata or {}),
        )