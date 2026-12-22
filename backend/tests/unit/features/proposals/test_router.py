# SDD: REQ-MVP-001, RN-001 — decisões de propostas exigem papel de aprovação
# (§12.4: aprovação por perfil não autorizado, nível de router).
from fastapi.testclient import TestClient

from app.main import create_app
from app.shared.auth.auth_model import IdentityClaims, UserRole
from app.shared.auth.security import get_current_principal


def _principal(role: UserRole) -> IdentityClaims:
    return IdentityClaims(
        subject="user-1",
        tenant_id="tenant-1",
        workspace_ids={"workspace-1"},
        roles={role},
    )


def test_contributor_cannot_approve_proposal() -> None:
    application = create_app()
    application.dependency_overrides[get_current_principal] = lambda: _principal(UserRole.CONTRIBUTOR)

    response = TestClient(application).post("/api/v1/proposals/prp-1/approve")

    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient role"


def test_viewer_cannot_reject_proposal() -> None:
    application = create_app()
    application.dependency_overrides[get_current_principal] = lambda: _principal(UserRole.VIEWER)

    response = TestClient(application).post(
        "/api/v1/proposals/prp-1/reject",
        json={"decision_reason": "Sem evidências suficientes."},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient role"