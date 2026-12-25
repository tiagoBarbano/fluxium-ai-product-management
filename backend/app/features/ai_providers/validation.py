# SDD: REQ-AI-002, REQ-AI-003, REQ-AI-006, RN-AI-002, NFR-AI-001,
# REQ-HN-001, RN-HN-001
# SSRF (R-10/R-17) e regras de scheme por kind — restrições SEC-001/SEC-002 da
# avaliação de segurança (tratamento "antes do código", incorporado aqui).
# Exceção REQ-HN-001/RN-HN-001: `http` para `openai_compatible` só quando o
# host é um IP literal canônico em RFC1918.
import asyncio
import ipaddress
import re
import socket
from typing import Any, Awaitable, Callable
from urllib.parse import urlparse

from .domain.entities import PROVIDER_KINDS
from .errors import AIProviderInvalidKeyError, AIProviderValidationError

# SDD: REQ-AI-002 (decisão D2), REQ-HN-001, RN-HN-001 — kinds enumerados;
# SEC-002: kinds de nuvem exigem `https` (a `api_key` trafega em header — não
# pode ir em texto plano), exceto `openai_compatible` com `http` somente para
# IP literal canônico em RFC1918.
CLOUD_KINDS: tuple[str, ...] = ("anthropic", "openai_compatible")

# SDD: RN-AI-002, decisão A-10/D6 — mínimo comum da api_key para todos os kinds.
MAX_API_KEY_LENGTH = 512

_ALLOWED_SCHEMES = ("http", "https")

# SDD: SEC-001 — blocklist metadata/link-local expandida. Redes privadas
# (10/8, 172.16/12, 192.168/16, loopback/localhost) PERMANECEM permitidas:
# o Ollama do piloto roda em rede interna (`http://ollama:11434`) — calibração
# aceita na §7.1 da avaliação de segurança (R-17).
_BLOCKED_HOSTNAMES: frozenset[str] = frozenset(
    {
        "metadata.google.internal",
        "metadata.goog",
    }
)
_BLOCKED_NETWORKS = (
    ipaddress.ip_network("169.254.0.0/16"),  # link-local/metadata (AWS/GCP/Azure/...)
    ipaddress.ip_network("100.100.100.200/32"),  # metadata Aliyun
    ipaddress.ip_network("fe80::/10"),  # IPv6 link-local
    ipaddress.ip_network("fd00::/8"),  # IPv6 ULA — não usada na infra do piloto (SEC-001)
)
_BLOCKED_ADDRESSES = frozenset({ipaddress.ip_address("0.0.0.0")})

# SDD: REQ-HN-001, RN-HN-001 — faixas RFC1918 elegíveis para `http` em
# `openai_compatible` (IP literal apenas; hostnames não contam).
_RFC1918_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)

# Formas "IP-like" não canônicas (octal/hex/leading zeros) — rejeitadas de forma
# fail-closed em vez de interpretadas (SEC-001(a)).
_IP_LIKE_PATTERN = re.compile(r"^[0-9a-fA-FxX.]+$")
_DECIMAL_INTEGER_PATTERN = re.compile(r"^\d{1,10}$")

type _Resolver = Callable[[str, int], Awaitable[list[tuple[Any, ...]]]]


def validate_kind(kind: str) -> str:
    # SDD: REQ-AI-002 — kind ∈ {ollama, anthropic, openai_compatible}.
    if kind not in PROVIDER_KINDS:
        raise AIProviderValidationError(f"Unsupported provider kind: {kind!r}")
    return kind


def validate_api_key(kind: str, api_key: str | None) -> str:
    # SDD: REQ-AI-002, RN-AI-002, A-10 — obrigatória para TODOS os kinds; mínimo
    # comum: não vazia após trim, ≤ 512 caracteres, sem whitespace interna. Para
    # `ollama`, o placeholder `local-not-required` é aceito (D6).
    key = (api_key or "").strip()
    if not key:
        raise AIProviderInvalidKeyError("api_key is required for every provider kind")
    if len(key) > MAX_API_KEY_LENGTH:
        raise AIProviderInvalidKeyError(f"api_key exceeds the maximum length of {MAX_API_KEY_LENGTH}")
    if re.search(r"\s", key):
        raise AIProviderInvalidKeyError("api_key must not contain whitespace")
    return key


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    if ip in _BLOCKED_ADDRESSES:
        return True
    return any(ip.version == network.version and ip in network for network in _BLOCKED_NETWORKS)


def _is_rfc1918_ip_literal(host: str) -> bool:
    # SDD: REQ-HN-001, RN-HN-001 — checagem sobre o IP canônico (reusa
    # `_canonical_ip_or_none`, com normalização `ipv4_mapped` como em
    # `_is_blocked_ip`). Encodings não canônicos propagam a exceção
    # fail-closed de `_canonical_ip_or_none`; hostnames retornam `None` → False.
    ip = _canonical_ip_or_none(host)
    if ip is None:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return any(ip.version == network.version and ip in network for network in _RFC1918_NETWORKS)


def validate_base_url(kind: str, base_url: str | None) -> str:
    # SDD: REQ-AI-002/003, SEC-001, SEC-002 — scheme allowlist, host obrigatório,
    # blocklist metadata/link-local, `https` obrigatório para kinds de nuvem e
    # proibição de credenciais embutidas na URL.
    value = (base_url or "").strip()
    if not value:
        raise AIProviderValidationError("base_url is required")
    try:
        parsed = urlparse(value)
        port = parsed.port
    except ValueError as exc:
        raise AIProviderValidationError("base_url contains an invalid host or port") from exc
    scheme = parsed.scheme.lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise AIProviderValidationError("base_url scheme must be http or https")
    # SDD: REQ-HN-001, RN-HN-001, REQ-HN-002 — exceção apenas para
    # `openai_compatible` com `http` e IP literal canônico em RFC1918;
    # `anthropic` continua exigindo `https` em qualquer faixa.
    if (
        kind in CLOUD_KINDS
        and scheme != "https"
        and not (kind == "openai_compatible" and _is_rfc1918_ip_literal(parsed.hostname or ""))
    ):
        raise AIProviderValidationError("base_url must use https for cloud provider kinds")
    if parsed.username or parsed.password:
        raise AIProviderValidationError("base_url must not embed credentials")
    host = parsed.hostname
    if not host:
        raise AIProviderValidationError("base_url must include a host")
    if port is not None and not 1 <= port <= 65535:
        raise AIProviderValidationError("base_url contains an invalid port")
    ip = _canonical_ip_or_none(host)
    if ip is not None:
        if _is_blocked_ip(ip):
            raise AIProviderValidationError("base_url points to a blocked address")
    elif host.lower() in _BLOCKED_HOSTNAMES:
        raise AIProviderValidationError("base_url points to a blocked address")
    return value


def _canonical_ip_or_none(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    # SDD: SEC-001(a) — canonicalização: converte formas não canônicas de IP
    # (inteiro decimal, IPv4-mapped) para IP e aplica as regras sobre o IP;
    # formas ambíguas (octal/hex/leading zeros) são rejeitadas (fail-closed).
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        pass
    if _DECIMAL_INTEGER_PATTERN.match(host):
        value = int(host)
        if value > 0xFFFFFFFF:
            raise AIProviderValidationError("base_url contains an unsupported IP encoding")
        return ipaddress.ip_address(value)
    if host.isdigit():
        raise AIProviderValidationError("base_url contains an unsupported IP encoding")
    if "." in host and _IP_LIKE_PATTERN.match(host):
        raise AIProviderValidationError("base_url contains a non-canonical IP encoding")
    return None


async def assert_resolved_endpoint_safe(
    base_url: str,
    resolver: _Resolver | None = None,
) -> None:
    # SDD: SEC-001(b) — verificação do IP resolvido antes da conexão (mitiga DNS
    # rebinding/TOCTOU): todo IP devolvido pelo DNS precisa passar na blocklist.
    # Chamada pelos adapters no caminho de produção (client próprio).
    parsed = urlparse(base_url)
    host = parsed.hostname
    if not host:
        raise AIProviderValidationError("base_url must include a host")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    resolve = resolver or _default_resolver
    try:
        infos = await resolve(host, port)
    except (socket.gaierror, OSError) as exc:
        raise AIProviderValidationError("base_url host could not be resolved") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if _is_blocked_ip(ip):
            raise AIProviderValidationError("base_url resolves to a blocked address")


async def _default_resolver(host: str, port: int) -> list[tuple[Any, ...]]:
    loop = asyncio.get_running_loop()
    return await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)