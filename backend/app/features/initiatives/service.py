# SDD: REQ-MVP-006, RN-007, REQ-MVP-007
from ...shared.audit.service import AuditService
from ...shared.observability.request_context import get_correlation_id, get_trace_id
from ..business_problems.repository import BusinessProblemRepository
from ..okrs.repository import ObjectiveRepository
from ..opportunities.domain.entities import Opportunity
from ..opportunities.domain.enums import OpportunityStatus
from ..opportunities.repository import OpportunityRepository
from ..products.repository import ProductRepository
from ..evidence.repository import HypothesisReferenceRepository
from ..readiness.repository import ReadinessAssessmentRepository
from .domain.entities import Initiative
from .domain.enums import InitiativeStatus
from .repository import InitiativeRepository
from .schemas.requests import CreateInitiativeRequest, TransitionInitiativeStatusRequest, UpdateInitiativeRequest


class InitiativeNotFoundError(LookupError):
    pass


class InitiativeReferenceError(ValueError):
    pass


class InitiativeAccessError(PermissionError):
    pass


class InitiativeConflictError(ValueError):
    pass


class InitiativeService:
    def __init__(
        self,
        repository: InitiativeRepository,
        products: ProductRepository,
        opportunities: OpportunityRepository,
        problems: BusinessProblemRepository,
        hypotheses: HypothesisReferenceRepository,
        objectives: ObjectiveRepository,
        *,
        readiness: ReadinessAssessmentRepository | None = None,
        min_readiness_score: float = 70.0,
        audit: AuditService | None = None,
    ) -> None:
        self._repository = repository
        self._products = products
        self._opportunities = opportunities
        self._problems = problems
        self._hypotheses = hypotheses
        self._objectives = objectives
        self._readiness = readiness
        self._min_readiness_score = min_readiness_score
        self._audit = audit

    async def create(
        self,
        opportunity_id: str,
        request: CreateInitiativeRequest,
        tenant_id: str,
        workspace_ids: frozenset[str] | set[str],
        created_by: str,
    ) -> Initiative:
        opportunity = await self._opportunities.find_by_id(tenant_id, opportunity_id)
        workspace_id = self._validate_opportunity(opportunity, workspace_ids)
        product = await self._products.find_by_id(tenant_id, opportunity.product_id)
        self._validate_reference(product, workspace_id, "Product")
        if request.product_id is not None and request.product_id != product.id:
            raise InitiativeReferenceError("Product does not belong to the opportunity")
        await self._validate_references(request, tenant_id, workspace_id, opportunity)
        # SDD: REQ-P1-010, RN-P1-001, AC-P1-011 — auto-CONVERTED somente quando
        # a Opportunity está QUALIFIED; demais estados mantêm o estado atual.
        # A transição é executada antes do insert da Initiative e o histórico da
        # Opportunity é preservado (RN-007): replace otimista sobre o documento
        # existente; conflito concorrente aborta a criação com 409.
        converted = opportunity.status is OpportunityStatus.QUALIFIED
        before_conversion_version = opportunity.version
        if converted:
            opportunity.transition_to(OpportunityStatus.CONVERTED)
            opportunity.touch()
            if not await self._opportunities.replace(tenant_id, opportunity, before_conversion_version):
                raise InitiativeConflictError("Opportunity was updated by another request; retry Initiative creation")
        initiative = Initiative.create(
            workspace_id=workspace_id,
            product_id=product.id,
            opportunity_id=opportunity.id,
            title=request.title,
            objective=request.objective,
            scope=request.scope,
            created_by=created_by,
            problem_id=request.problem_id,
            hypothesis_ids=request.hypothesis_ids,
            objective_ids=request.objective_ids,
            evidence_ids=request.evidence_ids,
            out_of_scope=request.out_of_scope,
            readiness_score=request.readiness_score,
            readiness_confidence=request.readiness_confidence,
            delivery_confidence=request.delivery_confidence,
            outcome_confidence=request.outcome_confidence,
        )
        await self._repository.insert(tenant_id, initiative)
        await self._record_audit(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            actor=created_by,
            action="initiative.created",
            initiative=initiative,
            before_version=None,
            after_version=initiative.version,
        )
        if converted:
            # SDD: REQ-P1-010, NFR-MVP-002 — transição automática é alteração do
            # sistema e entra auditada (a transição manual não audita).
            await self._record_opportunity_conversion(
                tenant_id=tenant_id,
                workspace_id=workspace_id,
                actor=created_by,
                opportunity=opportunity,
                initiative=initiative,
                before_version=before_conversion_version,
            )
        return initiative

    async def get(self, initiative_id: str, tenant_id: str, workspace_ids: frozenset[str] | set[str]) -> Initiative:
        initiative = await self._repository.find_by_id(tenant_id, initiative_id)
        if initiative is None:
            raise InitiativeNotFoundError("Initiative not found")
        self._check_workspace(initiative.workspace_id, workspace_ids)
        return initiative

    async def list_by_product(self, product_id: str, tenant_id: str, workspace_ids: frozenset[str] | set[str]) -> list[Initiative]:
        product = await self._products.find_by_id(tenant_id, product_id)
        if product is None:
            raise InitiativeReferenceError("Product not found")
        self._check_workspace(product.workspace_id, workspace_ids)
        return await self._repository.list_by_product(tenant_id, product.workspace_id, product_id)

    async def update(
        self,
        initiative_id: str,
        request: UpdateInitiativeRequest,
        tenant_id: str,
        workspace_ids: frozenset[str] | set[str],
        actor: str = "unknown",
    ) -> Initiative:
        initiative = await self.get(initiative_id, tenant_id, workspace_ids)
        opportunity = await self._opportunities.find_by_id(tenant_id, initiative.opportunity_id)
        if opportunity is None or opportunity.workspace_id != initiative.workspace_id:
            raise InitiativeReferenceError("Opportunity not found")
        await self._validate_references(request, tenant_id, initiative.workspace_id, opportunity)
        before_version = initiative.version
        try:
            initiative.update(
                expected_version=request.expected_version,
                **request.model_dump(exclude={"expected_version"}, exclude_none=True),
            )
        except ValueError as exc:
            raise InitiativeConflictError(str(exc)) from exc
        if not await self._repository.replace(tenant_id, initiative, request.expected_version):
            raise InitiativeConflictError("Initiative was updated by another request")
        await self._record_audit(
            tenant_id=tenant_id,
            workspace_id=initiative.workspace_id,
            actor=actor,
            action="initiative.updated",
            initiative=initiative,
            before_version=before_version,
            after_version=initiative.version,
        )
        return initiative

    async def transition(
        self,
        initiative_id: str,
        request: TransitionInitiativeStatusRequest,
        tenant_id: str,
        workspace_ids: frozenset[str] | set[str],
        actor: str,
    ) -> Initiative:
        initiative = await self.get(initiative_id, tenant_id, workspace_ids)
        before_version = initiative.version
        from_status = initiative.status.value
        if request.target_status is InitiativeStatus.READY_FOR_DELIVERY:
            await self._assert_readiness_gate(initiative, tenant_id, workspace_ids)
        try:
            initiative.transition_to(request.target_status, expected_version=request.expected_version)
        except ValueError as exc:
            raise InitiativeConflictError(str(exc)) from exc
        if not await self._repository.replace(tenant_id, initiative, request.expected_version):
            raise InitiativeConflictError("Initiative was updated by another request")
        await self._record_audit(
            tenant_id=tenant_id,
            workspace_id=initiative.workspace_id,
            actor=actor,
            action="initiative.status_transitioned",
            initiative=initiative,
            before_version=before_version,
            after_version=initiative.version,
            metadata={"from_status": from_status, "to_status": request.target_status.value},
        )
        return initiative

    async def _assert_readiness_gate(
        self, initiative: Initiative, tenant_id: str, workspace_ids: frozenset[str] | set[str]
    ) -> None:
        if self._readiness is None:
            raise InitiativeConflictError("Readiness assessments are not available for this transition")
        assessments = await self._readiness.list_by_initiative(tenant_id, set(workspace_ids), initiative.id)
        latest = assessments[0] if assessments else None
        if latest is None or latest.score < self._min_readiness_score:
            raise InitiativeConflictError(
                f"Initiative requires a readiness score of at least {self._min_readiness_score} "
                "to reach READY_FOR_DELIVERY"
            )

    async def _record_audit(
        self,
        *,
        tenant_id: str,
        workspace_id: str,
        actor: str,
        action: str,
        initiative: Initiative,
        before_version: int | None,
        after_version: int,
        metadata: dict | None = None,
    ) -> None:
        if self._audit is None:
            return
        await self._audit.record(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            actor=actor,
            action=action,
            resource="initiative",
            resource_id=initiative.id,
            before_version=before_version,
            after_version=after_version,
            correlation_id=get_correlation_id() or None,
            trace_id=get_trace_id() or None,
            metadata=metadata or {},
        )

    async def _record_opportunity_conversion(
        self,
        *,
        tenant_id: str,
        workspace_id: str,
        actor: str,
        opportunity: Opportunity,
        initiative: Initiative,
        before_version: int,
    ) -> None:
        # SDD: REQ-P1-010, AC-P1-011, NFR-MVP-002
        if self._audit is None:
            return
        await self._audit.record(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            actor=actor,
            action="opportunity.converted",
            resource="opportunity",
            resource_id=opportunity.id,
            before_version=before_version,
            after_version=opportunity.version,
            correlation_id=get_correlation_id() or None,
            trace_id=get_trace_id() or None,
            metadata={"auto": True, "initiative_id": initiative.id},
        )

    async def _validate_references(self, request: object, tenant_id: str, workspace_id: str, opportunity: object) -> None:
        problem_id = getattr(request, "problem_id", None)
        if problem_id is not None:
            problem = await self._problems.find_by_id(tenant_id, {workspace_id}, problem_id)
            self._validate_reference(problem, workspace_id, "Business Problem")
            if problem.opportunity_id != opportunity.id or problem.product_id != opportunity.product_id:
                raise InitiativeReferenceError("Business Problem does not belong to the opportunity")
        for hypothesis_id in getattr(request, "hypothesis_ids", None) or []:
            hypothesis = await self._hypotheses.find_by_id(tenant_id, hypothesis_id)
            self._validate_reference(hypothesis, workspace_id, "Hypothesis")
            if getattr(hypothesis, "opportunity_id", None) != opportunity.id:
                raise InitiativeReferenceError("Hypothesis does not belong to the opportunity")
        for objective_id in getattr(request, "objective_ids", None) or []:
            objective = await self._objectives.find_by_id(tenant_id, objective_id)
            self._validate_reference(objective, workspace_id, "Objective")
            if getattr(objective, "product_id", None) != opportunity.product_id:
                raise InitiativeReferenceError("Objective does not belong to the product")

    @staticmethod
    def _validate_opportunity(opportunity: object | None, workspace_ids: frozenset[str] | set[str]) -> str:
        if opportunity is None:
            raise InitiativeReferenceError("Opportunity not found")
        workspace_id = getattr(opportunity, "workspace_id", None)
        InitiativeService._check_workspace(workspace_id, workspace_ids)
        return workspace_id

    @staticmethod
    def _validate_reference(reference: object | None, workspace_id: str, name: str) -> None:
        if reference is None:
            raise InitiativeReferenceError(f"{name} not found")
        if getattr(reference, "workspace_id", None) != workspace_id:
            raise InitiativeReferenceError(f"{name} does not belong to the initiative workspace")

    @staticmethod
    def _check_workspace(workspace_id: str | None, workspace_ids: frozenset[str] | set[str]) -> None:
        if workspace_id is None or workspace_id not in workspace_ids:
            raise InitiativeAccessError("Workspace access denied")