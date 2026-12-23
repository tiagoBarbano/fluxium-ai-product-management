# SDD: REQ-AI-007, NFR-AI-001, SEC-003 (decisão D12), SEC-009 — plano §7 (passo 8)
#
# Rotação da chave-mestra `FLUXIUM_AI_KEYS_SECRET`: re-criptografa TODO
# `api_key_ciphertext` de `ai_providers` da chave antiga para a nova (SEC-003
# exige procedimento de rotação obrigatório, executável e verificado — este
# script é a materialização executável do §3 do runbook-ai-providers.md).
#
# SEC-009: as chaves-mestras NUNCA são aceitas via argv (visível em `ps`/shell
# history). Fontes aceitas, exclusivamente, via variáveis de ambiente:
#   - FLUXIUM_AI_KEYS_SECRET_OLD (chave em uso antes da rotação);
#   - FLUXIUM_AI_KEYS_SECRET_NEW (chave nova, gerada ex.:
#     `python -c "import secrets; print(secrets.token_urlsafe(32))"` — SEC-003).
# Os valores nunca são impressos em logs/saídas de diagnóstico (SEC-003).
#
# Mecânica (duas fases — aborta ANTES de escrever se qualquer ciphertext não
# decifrar com a chave antiga; sem escrita parcial):
#   1. valida: decifra todos os ciphertexts com a chave OLD;
#   2. re-escreve: decifra novamente e grava o ciphertext com a chave NEW.
# Idempotência prática: após a rotação, re-executar com a chave OLD falha na
# fase 1 (os ciphertexts já estão sob a chave NEW) — comportamento esperado.
# A revogação da chave antiga (remoção das envs e reinício dos processos) é
# procedimento operacional do runbook (§3), executado APÓS a verificação.
import argparse
import asyncio
import os
import sys
from typing import Any

from app.database.mongo import get_database
from app.features.ai_providers.crypto import (
    AIKeyDecryptionError,
    APIKeyCipher,
)

# SDD: SEC-009 — chaves-mestras apenas por estas variáveis de ambiente.
OLD_SECRET_ENV_VAR = "FLUXIUM_AI_KEYS_SECRET_OLD"
NEW_SECRET_ENV_VAR = "FLUXIUM_AI_KEYS_SECRET_NEW"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Rotação da chave-mestra de criptografia das api_key dos provedores de IA "
            "(SEC-003). As chaves OLD/NEW são aceitas apenas via variáveis de ambiente "
            f"{OLD_SECRET_ENV_VAR} e {NEW_SECRET_ENV_VAR}; nunca via argumento de linha "
            "de comando (SEC-009). Falha tipada se alguma api_key não decifrar com a "
            "chave antiga (nenhuma escrita parcial)."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Apenas valida: decifra todos os ciphertexts com a chave OLD e informa quantos "
            "seriam re-criptografados, sem gravar nada."
        ),
    )
    return parser.parse_args(argv)


def resolve_master_secrets() -> tuple[str, str] | None:
    # SDD: SEC-003/SEC-009 — leitura exclusiva das envs; valores vazios/ausentes ou
    # OLD == NEW (rotação sem efeito) são configuração inválida (None → saída 2).
    old_secret = os.environ.get(OLD_SECRET_ENV_VAR, "").strip()
    new_secret = os.environ.get(NEW_SECRET_ENV_VAR, "").strip()
    if not old_secret or not new_secret or old_secret == new_secret:
        return None
    return old_secret, new_secret


async def rotate_provider_keys(
    *,
    providers: Any,
    old_cipher: APIKeyCipher,
    new_cipher: APIKeyCipher,
    dry_run: bool = False,
) -> int:
    # Núcleo testável: recebe a coleção e os ciphers prontos (sem env/settings).
    documents = [document async for document in providers.find({})]
    targets = [
        document
        for document in documents
        if str(document.get("api_key_ciphertext") or "").strip()
    ]
    if not targets:
        print("Nenhum provedor com api_key criptografada encontrada; nada a rotacionar.")
        return 0

    # Fase 1 — validação integral com a chave OLD antes de qualquer escrita.
    try:
        for document in targets:
            old_cipher.decrypt(document["api_key_ciphertext"])
    except AIKeyDecryptionError:
        # SDD: SEC-003 — mensagem sem eco de ciphertext nem de chave-mestra.
        print(
            "Falha ao decifrar uma ou mais api_key com a chave OLD "
            f"({OLD_SECRET_ENV_VAR}); NENHUMA alteração foi gravada. Verifique se a "
            "chave OLD corresponde à chave em uso (runbook-ai-providers.md §4).",
            file=sys.stderr,
        )
        return 1

    if dry_run:
        print(
            f"dry-run: {len(targets)} api_key(s) decifram com a chave OLD e seriam "
            "re-criptografadas com a chave NEW; nenhuma gravação foi feita."
        )
        return 0

    # Fase 2 — re-criptografia e gravação (apenas `api_key_ciphertext`;
    # `updated_at`/`updated_by` não mudam — rotação não é edição de cadastro).
    rotated = 0
    tenants: set[str] = set()
    for document in targets:
        # Decifra novamente (evita reter texto claro em memória entre fases).
        api_key = old_cipher.decrypt(document["api_key_ciphertext"])
        new_ciphertext = new_cipher.encrypt(api_key)
        result = await providers.update_one(
            {"_id": document["_id"]},
            {"$set": {"api_key_ciphertext": new_ciphertext}},
        )
        if result.modified_count == 1:
            rotated += 1
            tenants.add(str(document.get("tenant_id") or ""))

    print(
        f"Rotação concluída: {rotated}/{len(targets)} api_key(s) re-criptografadas "
        f"com a chave NEW ({len(tenants)} tenant(s) afetado(s))."
    )
    print(
        "Próximos passos (runbook-ai-providers.md §4): validar com teste de conexão, "
        "atualizar FLUXIUM_AI_KEYS_SECRET nos processos e revogar a chave OLD."
    )
    return 0


async def run(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    secrets = resolve_master_secrets()
    if secrets is None:
        # SDD: fail-closed — sem as duas envs distintas, nenhuma operação é feita.
        print(
            f"Configure {OLD_SECRET_ENV_VAR} e {NEW_SECRET_ENV_VAR} com valores "
            "distintos, exclusivamente via variáveis de ambiente (SEC-009). Para gerar "
            'a chave NEW: python -c "import secrets; print(secrets.token_urlsafe(32))"',
            file=sys.stderr,
        )
        return 2
    old_secret, new_secret = secrets
    old_cipher = APIKeyCipher(old_secret)
    new_cipher = APIKeyCipher(new_secret)

    database = get_database()
    try:
        return await rotate_provider_keys(
            providers=database["ai_providers"],
            old_cipher=old_cipher,
            new_cipher=new_cipher,
            dry_run=args.dry_run,
        )
    finally:
        await get_database().client.close()


def main() -> None:
    try:
        raise SystemExit(asyncio.run(run()))
    except KeyboardInterrupt:
        print("Interrompido pelo operador.", file=sys.stderr)
        raise SystemExit(130) from None


if __name__ == "__main__":
    main()