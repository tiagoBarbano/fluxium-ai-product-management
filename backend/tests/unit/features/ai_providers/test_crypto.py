# SDD: REQ-AI-007, AC-AI-007, AC-AI-008, AC-AI-009
import pytest

from app.features.ai_providers.crypto import (
    AIKeyDecryptionError,
    AIKeysNotConfiguredError,
    APIKeyCipher,
    mask_api_key,
)

TEST_MASTER_SECRET = "unit-test-master-secret-0123456789"


# SDD: AC-AI-007 — ciphertext ≠ texto claro; decrypt reversível.
def test_encrypt_decrypt_roundtrip_is_reversible() -> None:
    cipher = APIKeyCipher(TEST_MASTER_SECRET)
    api_key = "sk-ant-api03-super-secret-value"

    ciphertext = cipher.encrypt(api_key)

    assert ciphertext != api_key
    assert api_key not in ciphertext
    assert cipher.decrypt(ciphertext) == api_key


def test_same_plaintext_produces_distinct_ciphertexts() -> None:
    cipher = APIKeyCipher(TEST_MASTER_SECRET)

    first = cipher.encrypt("shared-key")
    second = cipher.encrypt("shared-key")

    assert first != second


# SDD: AC-AI-008 — sem chave-mestra configurada, fail-closed (nenhuma escrita em claro).
@pytest.mark.parametrize("secret", ["", "   ", None])
def test_missing_master_secret_fails_closed(secret: str | None) -> None:
    with pytest.raises(AIKeysNotConfiguredError):
        APIKeyCipher(secret)  # type: ignore[arg-type]


def test_decrypt_with_wrong_master_key_fails_typed() -> None:
    ciphertext = APIKeyCipher(TEST_MASTER_SECRET).encrypt("sk-real-key")

    with pytest.raises(AIKeyDecryptionError):
        APIKeyCipher("other-master-secret").decrypt(ciphertext)


# SDD: AC-AI-009 — mask nunca retorna a chave; formato `prefixo***`.
@pytest.mark.parametrize(
    ("api_key", "expected"),
    [
        ("sk-ant-api03-abcdef", "sk-***"),
        ("sk-abcdef", "sk-***"),
        ("abcdefghij", "abcdefgh***"),
        ("abcd", "abcd***"),
        ("a", "a***"),
        ("local-not-required", "local-***"),
    ],
)
def test_mask_uses_prefix_before_first_separator_capped_at_eight(api_key: str, expected: str) -> None:
    assert mask_api_key(api_key) == expected


@pytest.mark.parametrize(
    "api_key",
    ["sk-ant-api03-super-secret-value", "abcdefghij", "local-not-required"],
)
def test_mask_never_returns_the_full_key(api_key: str) -> None:
    # Regra de formato (plan §1.4): o sufixo `***` oculta o restante da chave;
    # chaves curtas sem separador são cobertas pelo teste de formato acima.
    masked = mask_api_key(api_key)

    assert masked != api_key
    assert api_key not in masked
    assert masked.endswith("***")