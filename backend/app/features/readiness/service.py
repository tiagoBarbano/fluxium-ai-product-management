# SDD: REQ-MVP-007, REQ-MVP-009, RN-003, RN-004, RN-005
import dataclasses
from collections.abc import Mapping
from typing import Any

from ...shared.audit.service import AuditService
from ...shared.observability.request_context import get_correlation_id, get_trace_id
from .domain.entities import ReadinessAssessment, ReadinessDimensionScore
from .repository import ReadinessAssessmentRepository
from .schemas.requests import CreateReadinessAssessmentRequest


class ReadinessAssessmentNotFoundError(LookupError):
    pass


class ReadinessAssessmentAccessError(PermissionError):
    pass


class ReadinessInitiativeNotFoundError(LookupError):
    pass


class ReadinessAssessmentService:
    def __init__(
        self,
        repository: ReadinessAssessmentRepository,
        *,
        weights: Mapping[str, float] | None = None,
        audit: AuditService | None = None,
    ) -> None:
        self._repository = repository
        self._weights = dict(weights) if weights is not None else None
        self._audit = audit

    async def create(
        self,
        initiative_id: str,
        request: CreateReadinessAssessmentRequest,
        tenant_id: str,
        workspace_ids: set[str] | frozenset[str],
        created_by: str,
        job_id: str | None = None,
        source_context: dict[str, Any] | None = None,
    ) -> ReadinessAssessment:
        initiative = await self._repository.find_initiative_context(tenant_id, initiative_id)
        if initiative is None:
            raise ReadinessInitiativeNotFoundError("Initiative not found")
        self._check_workspace(initiative.workspace_id, workspace_ids)
        dimensions = tuple(ReadinessDimensionScore(**dimension.model_dump()) for dimension in request.dimensions)
        assessment = ReadinessAssessment.create(
            initiative_id=initiative.id,
            workspace_id=initiative.workspace_id,
            dimensions=dimensions,
            missing_information=tuple(request.missing_information),
            open_questions=tuple(request.open_questions),
            confidence=request.confidence,
            context_version=request.context_version,
            provider=request.provider,
            model=request.model,
            prompt_version=request.prompt_version,
            created_by=created_by,
            source_context=source_context if source_context is not None else self._build_snapshot(initiative, dimensions),
            weights=self._weights,
        )
        await self._repository.insert(tenant_id, assessment, job_id)
        if self._audit is not None:
            await self._audit.record(
                tenant_id=tenant_id,
                workspace_id=initiative.workspace_id,
                actor=created_by,
                action="readiness.assessment_created",
                resource="readiness_assessment",
                resource_id=assessment.id,
                assessment=assessment.id,
                provider=assessment.provider,
                model=assessment.model,
                prompt=assessment.prompt_version,
                correlation_id=get_correlation_id() or None,
                trace_id=get_trace_id() or None,
                metadata={"initiative_id": initiative.id, "score": assessment.score, "confidence": assessment.confidence},
            )
        return assessment

    @staticmethod
    def _build_snapshot(
        initiative: Any,
        dimensions: tuple[ReadinessDimensionScore, ...],
    ) -> dict[str, Any]:
        """Freeze the evaluated Product Model so the assessment stays reproducible (RN-004, 18.1.4)."""
        try:
            initiative_snapshot = dataclasses.asdict(initiative)
        except TypeError:
            initiative_snapshot = {
                key: value
                for key, value in vars(initiative).items()
            } if not isinstance(initiative, type) else {}
        return {
            "initiative": initiative_snapshot,
            "submitted_context": {},
            "readiness_dimensions": {dimension.name: dimension.score for dimension in dimensions},
            "manual_content": None,
        }

    async def find_id_by_job(
        self, job_id: str, tenant_id: str, workspace_ids: set[str] | frozenset[str]
    ) -> str | None:
        return await self._repository.find_id_by_job(tenant_id, set(workspace_ids), job_id)

    async def get_initiative_context(
        self, initiative_id: str, tenant_id: str, workspace_ids: set[str] | frozenset[str]
    ) -> dict[str, object]:
        initiative = await self._repository.find_initiative_context(tenant_id, initiative_id)
        if initiative is None:
            raise ReadinessInitiativeNotFoundError("Initiative not found")
        self._check_workspace(initiative.workspace_id, workspace_ids)
        return {
            "id": initiative.id, "workspace_id": initiative.workspace_id, "product_id": initiative.product_id,
            "opportunity_id": initiative.opportunity_id, "problem_id": initiative.problem_id,
            "title": initiative.title, "objective": initiative.objective,
            "hypothesis_ids": initiative.hypothesis_ids, "objective_ids": initiative.objective_ids,
            "evidence_ids": initiative.evidence_ids, "scope": initiative.scope,
            "out_of_scope": initiative.out_of_scope, "status": initiative.status, "version": initiative.version,
        }

    async def list_by_initiative(
        self, initiative_id: str, tenant_id: str, workspace_ids: set[str] | frozenset[str]
    ) -> list[ReadinessAssessment]:
        initiative = await self._repository.find_initiative(tenant_id, initiative_id)
        if initiative is None:
            raise ReadinessInitiativeNotFoundError("Initiative not found")
        self._check_workspace(initiative.workspace_id, workspace_ids)
        return await self._repository.list_by_initiative(tenant_id, set(workspace_ids), initiative_id)

    async def get(
        self, assessment_id: str, tenant_id: str, workspace_ids: set[str] | frozenset[str]
    ) -> ReadinessAssessment:
        assessment = await self._repository.find_by_id(tenant_id, set(workspace_ids), assessment_id)
        if assessment is None:
            raise ReadinessAssessmentNotFoundError("Readiness assessment not found")
        return assessment

    @staticmethod
    def _check_workspace(workspace_id: str, workspace_ids: set[str] | frozenset[str]) -> None:
        if workspace_id not in workspace_ids:
            raise ReadinessAssessmentAccessError("Workspace access denied")