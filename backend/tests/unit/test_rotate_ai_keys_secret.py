# SDD: REQ-AI-007, NFR-AI-001, SEC-003 (D12), SEC-009 — plano §7 (passo 8)
# Rotação da chave-mestra: re-criptografia OLD→NEW, falha tipada com chave
# errada SEM escrita parcial, dry-run sem gravação, chaves apenas por env e
# nenhuma superfície ecoando material de credencial.
from typing import Any

import pytest

from app.features.ai_providers.crypto import AIKeyDecryptionError, APIKeyCipher
from scripts.rotate_ai_keys_secret import (
    NEW_SECRET_ENV_VAR,
    OLD_SECRET_ENV_VAR,
    parse_args,
    resolve_master_secrets,
    rotate_provider_keys,
)


OLD_SECRET = "rotation-test-old-master-secret-0001"
NEW_SECRET = "rotation-test-new-master-secret-0002"
UNRELATED_SECRET = "rotation-test-unrelated-master-0003"


def _provider_document(provider_id: str, tenant_id: str, api_key: str | None) -> dict[str, Any]:
    document: dict[str, Any] = {
        "_id": f"obj-{provider_id}",
        "id": provider_id,
        "tenant_id": tenant_id,
        "name": f"provider-{provider_id}",
        "kind": "openai_compatible",
    }
    if api_key is not None:
        document["api_key_ciphertext"] = APIKeyCipher(OLD_SECRET).encrypt(api_key)
    else:
        document["api_key_ciphertext"] = ""
    return document


class FakeUpdateResult:
    def __init__(self, modified_count: int) -> None:
        self.modified_count = modified_count


class FakeAsyncCursor:
    def __init__(self, documents: list[dict[str, Any]]) -> None:
        self._documents = documents

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        for document in self._documents:
            yield document


class FakeProvidersCollection:
    # Fake mínimo da coleção `ai_providers` (find vazio + update_one por _id).
    def __init__(self, documents: list[dict[str, Any]]) -> None:
        self._documents = [dict(document) for document in documents]

    def find(self, _filter: dict[str, Any]) -> FakeAsyncCursor:
        return FakeAsyncCursor(self._documents)

    async def update_one(
        self, filter: dict[str, Any], update: dict[str, Any]
    ) -> FakeUpdateResult:
        document_id = filter.get("_id")
        for document in self._documents:
            if document["_id"] == document_id:
                new_ciphertext = update["$set"]["api_key_ciphertext"]
                if document.get("api_key_ciphertext") == new_ciphertext:
                    return FakeUpdateResult(0)
                document["api_key_ciphertext"] = new_ciphertext
                return FakeUpdateResult(1)
        return FakeUpdateResult(0)


async def test_rotation_reencrypts_all_keyed_documents(capsys: pytest.CaptureFixture) -> None:
    # SDD: SEC-003 — todas as api_key mudam de OLD para NEW; documentos sem
    # chave não são tocados; saída não ecoa material de credencial.
    documents = [
        _provider_document("p1", "tenant-1", "sk-old-key-one"),
        _provider_document("p2", "tenant-2", "sk-old-key-two"),
        _provider_document("p3", "tenant-1", None),
    ]
    collection = FakeProvidersCollection(documents)

    exit_code = await rotate_provider_keys(
        providers=collection,
        old_cipher=APIKeyCipher(OLD_SECRET),
        new_cipher=APIKeyCipher(NEW_SECRET),
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "2/2" in output
    assert "2 tenant" in output
    assert OLD_SECRET not in output and NEW_SECRET not in output

    new_cipher = APIKeyCipher(NEW_SECRET)
    old_cipher = APIKeyCipher(OLD_SECRET)
    keyed = [doc for doc in collection._documents if doc["api_key_ciphertext"]]
    assert len(keyed) == 2
    expected_by_id = {"p1": "sk-old-key-one", "p2": "sk-old-key-two"}
    for document in keyed:
        expected = expected_by_id[document["id"]]
        assert new_cipher.decrypt(document["api_key_ciphertext"]) == expected
        with pytest.raises(AIKeyDecryptionError):
            old_cipher.decrypt(document["api_key_ciphertext"])
    untouched = next(doc for doc in collection._documents if doc["id"] == "p3")
    assert untouched["api_key_ciphertext"] == ""


async def test_wrong_old_key_aborts_without_writing(capsys: pytest.CaptureFixture) -> None:
    # SDD: SEC-003 — chave OLD incorreta → falha tipada, NENHUMA escrita parcial.
    documents = [
        _provider_document("p1", "tenant-1", "sk-old-key-one"),
        _provider_document("p2", "tenant-2", "sk-old-key-two"),
    ]
    collection = FakeProvidersCollection(documents)
    ciphertexts_before = [doc["api_key_ciphertext"] for doc in documents]

    exit_code = await rotate_provider_keys(
        providers=collection,
        old_cipher=APIKeyCipher(UNRELATED_SECRET),
        new_cipher=APIKeyCipher(NEW_SECRET),
    )
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "NENHUMA alteração" in captured.err
    assert UNRELATED_SECRET not in captured.err
    assert NEW_SECRET not in captured.err
    assert [doc["api_key_ciphertext"] for doc in collection._documents] == ciphertexts_before


async def test_dry_run_validates_without_writing(capsys: pytest.CaptureFixture) -> None:
    # SEC-003 (verificação prévia) — dry-run informa a quantidade e não grava.
    documents = [_provider_document("p1", "tenant-1", "sk-old-key-one")]
    collection = FakeProvidersCollection(documents)
    ciphertext_before = documents[0]["api_key_ciphertext"]

    exit_code = await rotate_provider_keys(
        providers=collection,
        old_cipher=APIKeyCipher(OLD_SECRET),
        new_cipher=APIKeyCipher(NEW_SECRET),
        dry_run=True,
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "dry-run" in output
    assert "1 api_key" in output
    assert collection._documents[0]["api_key_ciphertext"] == ciphertext_before
    assert APIKeyCipher(OLD_SECRET).decrypt(ciphertext_before) == "sk-old-key-one"


async def test_no_keyed_providers_nothing_to_rotate(capsys: pytest.CaptureFixture) -> None:
    collection = FakeProvidersCollection([])

    exit_code = await rotate_provider_keys(
        providers=collection,
        old_cipher=APIKeyCipher(OLD_SECRET),
        new_cipher=APIKeyCipher(NEW_SECRET),
    )

    assert exit_code == 0
    assert "nada a rotacionar" in capsys.readouterr().out


def test_resolve_master_secrets_requires_distinct_env_values(monkeypatch: pytest.MonkeyPatch) -> None:
    # SDD: SEC-009 — apenas envs; ausentes/vazias/iguais → configuração inválida.
    monkeypatch.delenv(OLD_SECRET_ENV_VAR, raising=False)
    monkeypatch.delenv(NEW_SECRET_ENV_VAR, raising=False)
    assert resolve_master_secrets() is None

    monkeypatch.setenv(OLD_SECRET_ENV_VAR, OLD_SECRET)
    assert resolve_master_secrets() is None  # NEW ausente

    monkeypatch.setenv(NEW_SECRET_ENV_VAR, OLD_SECRET)
    assert resolve_master_secrets() is None  # OLD == NEW sem efeito

    monkeypatch.setenv(NEW_SECRET_ENV_VAR, NEW_SECRET)
    assert resolve_master_secrets() == (OLD_SECRET, NEW_SECRET)


def test_parse_args_dry_run_flag() -> None:
    assert parse_args(["--dry-run"]).dry_run is True
    assert parse_args([]).dry_run is False


def test_script_accepts_no_secret_via_argv() -> None:
    # SDD: SEC-009 — o parser não expõe nenhum argumento de chave/segredo:
    # chaves-mestras só por env (argv é visível em `ps`/shell history).
    assert set(vars(parse_args([]))) == {"dry_run"}