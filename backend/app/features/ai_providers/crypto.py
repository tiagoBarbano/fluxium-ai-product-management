# SDD: REQ-AI-007, REQ-AI-008, NFR-AI-001, NFR-AI-002
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

# SDD: REQ-AI-007 (decisão D12) — fail-closed: sem chave-mestra configurada,
# nenhuma escrita em texto claro e nenhuma operação de criptografia é permitida.
class AIKeysNotConfiguredError(RuntimeError):
    """A chave-mestra `FLUXIUM_AI_KEYS_SECRET` não está configurada."""


class AIKeyDecryptionError(RuntimeError):
    """O ciphertext armazenado não pôde ser decifrado (chave incorreta/rotacionada)."""


def derive_fernet_key(master_secret: str) -> bytes:
    # SDD: REQ-AI-007 — derivação com entropia Fernet completa (SHA-256 → 32 bytes
    # → urlsafe-base64) a partir da chave-mestra do env (decisão A-3: chave-mestra
    # única no piloto; a chave-mestra nunca entra no banco nem no compose versionado).
    digest = hashlib.sha256(master_secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def mask_api_key(api_key: str) -> str:
    # SDD: REQ-AI-008, NFR-AI-002 — masking `prefixo***`: até o primeiro separador
    # `-` (inclusive, conforme o exemplo `sk-***` da specification) + `***`,
    # nunca mais que 8 caracteres do original. A chave nunca é retornada por
    # completo (respostas, logs, erros, auditoria).
    separator_index = api_key.find("-")
    prefix = api_key[: separator_index + 1] if separator_index != -1 else api_key
    return f"{prefix[:8]}***"


class APIKeyCipher:
    """Criptografia reversível da `api_key` em repouso (REQ-AI-007)."""

    def __init__(self, master_secret: str) -> None:
        if not master_secret or not master_secret.strip():
            raise AIKeysNotConfiguredError("FLUXIUM_AI_KEYS_SECRET is not configured")
        self._fernet = Fernet(derive_fernet_key(master_secret))

    def encrypt(self, api_key: str) -> str:
        return self._fernet.encrypt(api_key.encode("utf-8")).decode("ascii")

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError, ValueError, TypeError) as exc:
            # SDD: REQ-AI-008 — a mensagem não ecoa o ciphertext nem a chave.
            raise AIKeyDecryptionError("Stored AI provider key could not be decrypted") from exc


class LazyAPIKeyCipher:
    # SDD: REQ-AI-007, NFR-AI-001 — cipher diferido até o primeiro uso. Permite que
    # consumidores (worker/router — corte D10/A-9) montem suas dependências sem
    # falhar na inicialização quando `FLUXIUM_AI_KEYS_SECRET` ainda não está
    # configurada; o fail-closed permanece: o primeiro `encrypt`/`decrypt` lança o
    # erro tipado `AIKeysNotConfiguredError` e nenhuma escrita em texto claro ocorre.
    def __init__(self, master_secret: str) -> None:
        self._master_secret = master_secret
        self._cipher: APIKeyCipher | None = None

    def encrypt(self, api_key: str) -> str:
        return self._resolved().encrypt(api_key)

    def decrypt(self, ciphertext: str) -> str:
        return self._resolved().decrypt(ciphertext)

    def _resolved(self) -> APIKeyCipher:
        if self._cipher is None:
            self._cipher = APIKeyCipher(self._master_secret)
        return self._cipher