# SDD: REQ-P1-006, AC-P1-007 (F2 — bootstrap do primeiro acesso; plano §1.3)
#
# Seed do primeiro ADMIN do piloto. Reutiliza IdentityService.create_user
# (hash scrypt, validações e auditoria existentes) — sem inserção direta de
# documentos de usuário. Cria o Workspace via WorkspaceRepository quando ele
# ainda não existe (caso "workspace a ser criado" da specification §5).
#
# SEC-003 (avaliação de segurança): a senha NUNCA é aceita via argv (protegida
# contra exposição em `ps`/shell history). Fontes aceitas, nesta ordem:
#   1. variável de ambiente FLUXIUM_SEED_ADMIN_PASSWORD;
#   2. prompt interativo (getpass, com confirmação).
# A senha nunca é registrada em log/saída.
#
# Uso (a partir do diretório backend/; PYTHONPATH=. é necessário para
# importar o pacote app a partir de scripts/):
#   FLUXIUM_SEED_ADMIN_PASSWORD='<senha>' PYTHONPATH=. \
#       uv run python scripts/seed_first_admin.py \
#       --username admin --workspace-id piloto --tenant-id tenant-1
#
# Idempotência: username já existente no tenant → mensagem clara e saída sem
# duplicar nem sobrescrever (exit code 1).
import argparse
import asyncio
import getpass
import os
import sys
from datetime import UTC, datetime

from pydantic import ValidationError

from app.config.settings import get_settings
from app.database.mongo import get_database
from app.features.workspaces.domain.entities import Workspace
from app.features.workspaces.repository import MongoWorkspaceRepository
from app.shared.audit.repository import MongoAuditRepository
from app.shared.audit.service import AuditService
from app.shared.auth.auth_model import IdentityClaims, UserRole
from app.shared.auth.identity_repository import MongoIdentityRepository
from app.shared.auth.identity_schemas import CreateUserRequest
from app.shared.auth.identity_service import IdentityConflictError, IdentityService

# SDD: SEC-003 — senha apenas por esta variável de ambiente ou prompt getpass.
SEED_PASSWORD_ENV_VAR = "FLUXIUM_SEED_ADMIN_PASSWORD"

# Identidade sintética do operador de seed (satisfaz _validate_workspaces e
# registra o ator nos eventos de auditoria — NFR-MVP-002).
SEED_SUBJECT = "system:seed-first-admin"

# Mesmo mínimo do CreateUserRequest (identity_schemas.py); validado antecipadamente
# para falhar antes de qualquer escrita no banco.
MIN_PASSWORD_LENGTH = 12

DEFAULT_TENANT_ID = "tenant-1"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Semeia o primeiro ADMIN do piloto (REQ-P1-006). A senha é aceita apenas "
            f"via variável de ambiente {SEED_PASSWORD_ENV_VAR} ou prompt interativo — "
            "nunca via argumento de linha de comando (SEC-003)."
        ),
    )
    parser.add_argument("--username", required=True, help="Username do primeiro ADMIN (3-80 caracteres, [a-zA-Z0-9._-])")
    parser.add_argument("--workspace-id", required=True, help="ID do workspace do piloto (criado se não existir)")
    parser.add_argument(
        "--tenant-id",
        default=DEFAULT_TENANT_ID,
        help=f"ID do tenant (mesmo valor usado no login da UI; padrão: {DEFAULT_TENANT_ID})",
    )
    parser.add_argument(
        "--workspace-name",
        default=None,
        help="Nome de exibição do workspace quando ele precisa ser criado (padrão: o próprio --workspace-id)",
    )
    return parser.parse_args(argv)


def resolve_password() -> str:
    """Obtém a senha sem expô-la em argv (SEC-003)."""
    password = os.environ.get(SEED_PASSWORD_ENV_VAR, "")
    if password:
        return password
    first = getpass.getpass(f"{SEED_PASSWORD_ENV_VAR} não definida. Digite a senha do primeiro ADMIN: ")
    second = getpass.getpass("Repita a senha: ")
    if first != second:
        raise SystemExit("As senhas digitadas não coincidem.")
    return first


async def seed_first_admin(args: argparse.Namespace, password: str) -> int:
    database = get_database()
    workspace_repository = MongoWorkspaceRepository(database["workspaces"])
    identity_repository = MongoIdentityRepository(
        users=database["identity_users"],
        consumers=database["identity_consumers"],
        refresh_tokens=database["identity_refresh_tokens"],
    )
    # SDD: NFR-MVP-002 — a criação do primeiro ADMIN fica auditada
    # (mesma composição de get_identity_service(); evento sem material de credencial — SEC-007).
    service = IdentityService(
        identity_repository,
        get_settings(),
        audit=AuditService(MongoAuditRepository(database["audit_events"])),
    )

    # 1) Workspace: cria via WorkspaceRepository quando não existe (plano §1.3).
    existing_workspace = await workspace_repository.find_by_id(args.workspace_id, args.tenant_id)
    if existing_workspace is None:
        await workspace_repository.insert(
            Workspace(
                id=args.workspace_id,
                tenant_id=args.tenant_id,
                name=(args.workspace_name or args.workspace_id).strip(),
                description=None,
                created_by=SEED_SUBJECT,
                created_at=datetime.now(UTC),
            )
        )
        print(f"Workspace '{args.workspace_id}' criado no tenant '{args.tenant_id}'.")
    else:
        print(f"Workspace '{args.workspace_id}' já existe no tenant '{args.tenant_id}'.")

    # 2) Primeiro ADMIN: reutiliza IdentityService.create_user (sem inserção direta).
    principal = IdentityClaims(
        subject=SEED_SUBJECT,
        tenant_id=args.tenant_id,
        workspace_ids=frozenset({args.workspace_id}),
        roles=frozenset({UserRole.ADMIN}),
    )
    try:
        response = await service.create_user(
            CreateUserRequest(
                username=args.username,
                password=password,
                roles={UserRole.ADMIN},
                workspace_ids={args.workspace_id},
            ),
            principal,
        )
    except IdentityConflictError:
        # Idempotente: mensagem clara, sem duplicar nem sobrescrever (SEC-003).
        print(
            f"Username '{args.username.lower()}' já existe no tenant '{args.tenant_id}'. "
            "Nenhum usuário foi criado ou sobrescrito; nada a fazer.",
            file=sys.stderr,
        )
        return 1
    print(
        "Primeiro ADMIN semeado com sucesso: "
        f"username={response.username}, tenant={response.tenant_id}, "
        f"workspace_ids={sorted(response.workspace_ids)}, roles={sorted(role.value for role in response.roles)}."
    )
    print(
        "Proceda com o onboard dos demais membros pela UI Admin (F1) e siga o "
        "runbook-bootstrap.md (R-10: manter ao menos um ADMIN ativo)."
    )
    return 0


async def run(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    password = resolve_password()
    if len(password) < MIN_PASSWORD_LENGTH:
        print(
            f"A senha deve ter pelo menos {MIN_PASSWORD_LENGTH} caracteres "
            "(mesmo mínimo do CreateUserRequest).",
            file=sys.stderr,
        )
        return 2
    try:
        return await seed_first_admin(args, password)
    finally:
        await get_database().client.close()


def main() -> None:
    try:
        raise SystemExit(asyncio.run(run()))
    except ValidationError as exc:
        print(f"Parâmetros inválidos: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    except KeyboardInterrupt:
        print("Interrompido pelo operador.", file=sys.stderr)
        raise SystemExit(130) from None


if __name__ == "__main__":
    main()
