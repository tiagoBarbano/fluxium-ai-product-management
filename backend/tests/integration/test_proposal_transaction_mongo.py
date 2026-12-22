# SDD: REQ-MVP-008, RN-001 — correção do achado #4 da revisão independente:
# decisão de proposta e aplicação na Initiative são atômicas (transação de
# replica set); nenhuma intercalação concorrente muta a Initiative sem
# decisão registrada.
import asyncio
import os
from uuid import uuid4

import pytest
from pymongo import AsyncMongoClient

from app.features.initiatives.domain.entities import Initiative
from app.features.initiatives.repository import MongoInitiativeRepository
from app.features.proposals.domain.entities import Proposal
from app.features.proposals.domain.enums import ProposalStatus
from app.features.proposals.repository import MongoProposalRepository
from app.features.proposals.service import ProposalConflictError, ProposalService
from app.shared.audit.repository import MongoAuditRepository
from app.shared.audit.service import AuditService


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("FLUXIUM_RUN_MONGO_INTEGRATION") != "1",
        reason="Set FLUXIUM_RUN_MONGO_INTEGRATION=1 to run MongoDB integration tests",
    ),
]

TENANT = "tenant-tx"
WORKSPACE = "workspace-tx"


@pytest.fixture
async def tx_env():
    database_name = f"fluxium_proposal_tx_{uuid4().hex}"
    client = AsyncMongoClient(
        os.getenv("FLUXIUM_MONGO_URI", "mongodb://localhost:27017/?replicaSet=rs0"),
        tz_aware=True,
    )
    database = client[database_name]
    try:
        yield client, database
    finally:
        await client.drop_database(database_name)
        await client.close()


async def seed_proposal(database) -> tuple[Initiative, Proposal]:
    initiatives = MongoInitiativeRepository(database["initiatives"])
    proposals = MongoProposalRepository(database["proposals"])
    initiative = Initiative.create(
        workspace_id=WORKSPACE,
        product_id="product-1",
        opportunity_id="opportunity-1",
        title="Initiative with a pending proposal",
        objective="Old objective",
        scope="Transactional decision flow",
        created_by="seed",
    )
    await initiatives.insert(TENANT, initiative)
    proposal = Proposal.create(
        initiative_id=initiative.id,
        assessment_id="assessment-1",
        changes={"objective": "New objective"},
        created_by="analyst-1",
        expected_initiative_version=initiative.version,
    )
    await proposals.insert(TENANT, proposal)
    return initiative, proposal


def build_service(
    client: AsyncMongoClient,
    database,
    *,
    proposals: MongoProposalRepository | None = None,
    initiatives: MongoInitiativeRepository | None = None,
) -> ProposalService:
    return ProposalService(
        proposals or MongoProposalRepository(database["proposals"]),
        initiatives or MongoInitiativeRepository(database["initiatives"]),
        None,
        AuditService(MongoAuditRepository(database["audit_events"])),
        client=client,
    )


@pytest.mark.asyncio
async def test_approve_applies_changes_and_audits_atomically(tx_env) -> None:
    client, database = tx_env
    initiative, proposal = await seed_proposal(database)
    service = build_service(client, database)

    decided = await service.approve(proposal.id, TENANT, {WORKSPACE}, "manager-1")

    assert decided.status is ProposalStatus.APPROVED
    initiative_doc = await database["initiatives"].find_one({"tenant_id": TENANT, "id": initiative.id})
    assert initiative_doc["objective"] == "New objective"
    assert initiative_doc["version"] == initiative.version + 1
    audit_doc = await database["audit_events"].find_one(
        {"tenant_id": TENANT, "resource_id": proposal.id, "action": "proposal.approved"}
    )
    assert audit_doc is not None
    assert audit_doc["actor"] == "manager-1"
    assert audit_doc["metadata"]["initiative_id"] == initiative.id


@pytest.mark.asyncio
async def test_approve_rolls_back_initiative_when_decision_fails_inside_transaction(tx_env, monkeypatch) -> None:
    # CAS da proposta falha após a substituição da Initiative: a transação
    # aborta e a Initiative volta ao estado anterior (sem mutação sem decisão).
    client, database = tx_env
    initiative, proposal = await seed_proposal(database)
    proposals = MongoProposalRepository(database["proposals"])

    async def failing_decide(tenant_id, prop, status, decided_by, reason, *, session=None) -> bool:
        return False

    monkeypatch.setattr(proposals, "decide", failing_decide)
    service = build_service(client, database, proposals=proposals)

    with pytest.raises(ProposalConflictError, match="another request"):
        await service.approve(proposal.id, TENANT, {WORKSPACE}, "manager-1")

    initiative_doc = await database["initiatives"].find_one({"tenant_id": TENANT, "id": initiative.id})
    assert initiative_doc["objective"] == "Old objective"
    assert initiative_doc["version"] == initiative.version
    proposal_doc = await database["proposals"].find_one({"tenant_id": TENANT, "id": proposal.id})
    assert proposal_doc["status"] == ProposalStatus.PENDING.value
    audit_count = await database["audit_events"].count_documents({"tenant_id": TENANT, "resource_id": proposal.id})
    assert audit_count == 0


@pytest.mark.asyncio
async def test_concurrent_approve_and_reject_keep_the_rn001_invariant(tx_env) -> None:
    # Cenário do achado #4: approve e reject concorrentes na mesma proposta.
    # Exatamente um decide; o estado final é consistente (mutação somente
    # com decisão registrada e auditada).
    client, database = tx_env
    initiative, proposal = await seed_proposal(database)
    service = build_service(client, database)

    async def try_approve() -> str:
        try:
            await service.approve(proposal.id, TENANT, {WORKSPACE}, "manager-1")
            return "approved"
        except ProposalConflictError:
            return "conflict"

    async def try_reject() -> str:
        try:
            await service.reject(proposal.id, TENANT, {WORKSPACE}, "manager-2", "Not aligned")
            return "rejected"
        except ProposalConflictError:
            return "conflict"

    results = await asyncio.gather(try_approve(), try_reject())
    winners = [result for result in results if result != "conflict"]
    assert len(winners) == 1

    proposal_doc = await database["proposals"].find_one({"tenant_id": TENANT, "id": proposal.id})
    initiative_doc = await database["initiatives"].find_one({"tenant_id": TENANT, "id": initiative.id})
    audit_count = await database["audit_events"].count_documents({"tenant_id": TENANT, "resource_id": proposal.id})
    assert audit_count == 1

    if proposal_doc["status"] == ProposalStatus.APPROVED.value:
        assert initiative_doc["objective"] == "New objective"
        assert initiative_doc["version"] == initiative.version + 1
    else:
        assert proposal_doc["status"] == ProposalStatus.REJECTED.value
        assert initiative_doc["objective"] == "Old objective"
        assert initiative_doc["version"] == initiative.version