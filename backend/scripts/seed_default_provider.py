# SDD: REQ-AI-012, AC-AI-013, RN-AI-002, decisões A-6/D14 (plano §1.8)
#
# Seed do provedor de IA Ollama default do tenant (bootstrap do piloto).
# Reutiliza `AIProviderService.create_provider`/`select_provider` (validação,
# criptografia da api_key e auditoria existentes) — sem inserção direta de
# documentos (mesmo padrão de `seed_first_admin.py`, que reutiliza
# IdentityService). Cria (se não existir) o provedor `ollama` default e o
# seleciona como em uso; idempotente (re-execução não duplica nem sobrescreve).
#
# SEC-009: a `api_key` NUNCA é aceita via argv (protegida contra exposição em
# `ps`/shell history). Fontes aceitas, nesta ordem:
#   1. variável de ambiente FLUXIUM_SEED_AI_PROVIDER_API_KEY (nome do plano §1.8
#      consolidado com o orquestrador; FLUXIUM_SEED_PROVIDER_API_KEY é aceito
#      como alternativa para retrocompatibilidade com o texto original do plano);
#   2. placeholder documentado `local-not-required` (Ollama local não exige
#      chave — D6/RN-AI-002; aceito pela validação de domínio).
# A api_key nunca é registrada em log/saída.
#
# `base_url`/`model` vêm das env vars existentes FLUXIUM_OLLAMA_BASE_URL /
# FLUXIUM_OLLAMA_MODEL (papel RESIDUAL de seed — D14; após o corte D10 não são
# mais caminho de configuração dos consumidores, AC-AI-012).
#
# A tabela de preços (`ai_model_prices`) NÃO é semeada aqui: atualização manual
# no piloto (premissa H7 / RN-AI-006 — decisão do orquestrador).
#
# Uso (a partir do diretório backend/; PYTHONPATH=. é necessário para importar
# o pacote app a partir de scripts/):
#   FLUXIUM_AI_KEYS_SECRET='<chave-mestra>' PYTHONPATH=. \
#       uv run python scripts/seed_default_provider.py --tenant-id tenant-1
#
# Idempotência: seleção em uso já existente → mensagem clara e saída sem
# duplicar nem sobrescrever (exit code 1).
import argparse
import asyncio
import os
import sys

from pydantic import ValidationError

from app.config.settings import get_settings
from app.database.mongo import get_database
from app.features.ai_gateway.providers.ollama import LOCAL_API_KEY_PLACEHOLDER
from app.features.ai_providers.crypto import AIKeysNotConfiguredError, APIKeyCipher
from app.features.ai_providers.repository import MongoAIProviderRepository
from app.features.ai_providers.schemas.requests import CreateAIProviderRequest
from app.features.ai_providers.service import AIProviderService
from app.shared.audit.repository import MongoAuditRepository
from app.shared.audit.service import AuditService

# SDD: SEC-009 — api_key apenas por estas variáveis de ambiente (nunca argv).
SEED_API_KEY_ENV_VAR = "FLUXIUM_SEED_AI_PROVIDER_API_KEY"
SEED_API_KEY_ENV_VAR_ALT = "FLUXIUM_SEED_PROVIDER_API_KEY"

# Identidade sintética do operador de seed (registra o ator nos eventos de
# auditoria — NFR-MVP-002 / REQ-AI-013).
SEED_SUBJECT = "system:seed-default-provider"

DEFAULT_TENANT_ID = "tenant-1"
DEFAULT_PROVIDER_NAME = "ollama-default"
DEFAULT_PROVIDER_KIND = "ollama"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Semeia o provedor de IA Ollama default do tenant (REQ-AI-012). A api_key é "
            "aceita apenas via variável de ambiente "
            f"{SEED_API_KEY_ENV_VAR} (ou {SEED_API_KEY_ENV_VAR_ALT}); nunca via argumento "
            "de linha de comando (SEC-009). Sem FLUXIUM_AI_KEYS_SECRET a seed falha "
            "tipadamente (nenhuma escrita em texto claro — NFR-AI-001)."
        ),
    )
    parser.add_argument(
        "--tenant-id",
        default=DEFAULT_TENANT_ID,
        help=f"ID do tenant que recebe o provedor default (padrão: {DEFAULT_TENANT_ID})",
    )
    parser.add_argument(
        "--provider-name",
        default=DEFAULT_PROVIDER_NAME,
        help=f"Nome do provedor default semeado (padrão: {DEFAULT_PROVIDER_NAME})",
    )
    return parser.parse_args(argv)


def resolve_api_key() -> str:
    # SDD: SEC-009, RN-AI-002 — sem env explícita, usa o placeholder documentado
    # aceito pela validação para o kind `ollama` (D6/A-10).
    api_key = os.environ.get(SEED_API_KEY_ENV_VAR, "") or os.environ.get(SEED_API_KEY_ENV_VAR_ALT, "")
    return api_key or LOCAL_API_KEY_PLACEHOLDER


async def seed_default_provider(
    *,
    service: AIProviderService,
    tenant_id: str,
    provider_name: str,
    api_key: str,
    base_url: str,
    model: str,
) -> int:
    # Núcleo testável: recebe o serviço já construído (repo + cipher + auditoria).
    listed = await service.list_providers(tenant_id)

    # Idempotência: seleção em uso já existente → nada a fazer (não sobrescreve
    # uma seleção intencional do operador).
    if any(response.in_use for response in listed):
        print(
            f"O tenant '{tenant_id}' já possui um provedor em uso; nada a fazer "
            "(seed idempotente — seleção existente preservada)."
        )
        return 1

    existing = next((response for response in listed if response.name == provider_name), None)
    if existing is not None:
        if existing.active:
            await service.select_provider(tenant_id, existing.id, SEED_SUBJECT)
            print(
                f"Provedor '{provider_name}' já existia no tenant '{tenant_id}' e foi "
                "selecionado como em uso."
            )
            return 0
        # Provedor default existe mas está inativo: não reativa nem cria duplicado
        # (nome único por tenant); decisão de reativação é do operador (UI Admin).
        print(
            f"O provedor '{provider_name}' existe no tenant '{tenant_id}' mas está inativo. "
            "Reative-o pela UI Admin ou informe outro --provider-name; nada a fazer.",
            file=sys.stderr,
        )
        return 1

    # Cria (reutiliza AIProviderService — validação + criptografia + auditoria)
    # e seleciona como em uso.
    response = await service.create_provider(
        tenant_id,
        CreateAIProviderRequest(
            name=provider_name,
            kind=DEFAULT_PROVIDER_KIND,
            base_url=base_url,
            model=model,
            api_key=api_key,
        ),
        SEED_SUBJECT,
    )
    await service.select_provider(tenant_id, response.id, SEED_SUBJECT)
    print(
        f"Provedor default semeado: name={response.name}, kind={response.kind}, "
        f"base_url={response.base_url}, model={response.model}, tenant={tenant_id} "
        "(selecionado como em uso)."
    )
    print(
        "Lembre-se: a tabela de preços é atualizada manualmente no piloto "
        "(premissa H7); sem preço, o custo de uso fica indisponível (RN-AI-006)."
    )
    return 0


async def run(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = get_settings()
    try:
        # SDD: REQ-AI-007, NFR-AI-001 — fail-closed: sem a chave-mestra, a seed
        # não escreve a api_key (nem em texto claro); erro tipado e saída 2.
        cipher = APIKeyCipher(settings.ai_keys_secret)
    except AIKeysNotConfiguredError:
        print(
            "FLUXIUM_AI_KEYS_SECRET não configurada: a seed não pode criptografar a "
            "api_key. Configure a chave-mestra antes de semear (runbook-ai-providers.md).",
            file=sys.stderr,
        )
        return 2

    # Papel residual das env vars Ollama (D14): base_url/model do seed.
    model = (settings.ollama_model or "").strip()
    if not model:
        print(
            "FLUXIUM_OLLAMA_MODEL não configurada: defina o modelo do Ollama default "
            "antes de semear (ex.: qwen3:4b-instruct).",
            file=sys.stderr,
        )
        return 2

    database = get_database()
    service = AIProviderService(
        MongoAIProviderRepository(
            providers=database["ai_providers"],
            selections=database["ai_provider_selections"],
        ),
        cipher,
        # SDD: REQ-AI-013 — criação/seleção do seed ficam auditadas (evento sem
        # material de credencial — SEC-005).
        audit=AuditService(MongoAuditRepository(database["audit_events"])),
    )
    try:
        return await seed_default_provider(
            service=service,
            tenant_id=args.tenant_id,
            provider_name=args.provider_name,
            api_key=resolve_api_key(),
            base_url=settings.ollama_base_url,
            model=model,
        )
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