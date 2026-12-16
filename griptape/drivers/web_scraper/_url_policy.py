import ipaddress
import re
import socket
from dataclasses import dataclass
from urllib.parse import SplitResult, urlsplit

from urllib3.exceptions import LocationParseError
from urllib3.util import parse_url

_HOST_LABEL = re.compile(r"[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?", re.IGNORECASE | re.ASCII)
_INVALID_URL_CHAR = re.compile(r"[\x00-\x20\x7f\\]")
_AZURE_PLATFORM_IP = ipaddress.IPv4Address("168.63.129.16")
# Keep special-use ranges blocked on Python versions with older ipaddress tables.
_SPECIAL_IPV4 = tuple(ipaddress.IPv4Network(network) for network in ("192.0.0.0/24", "192.88.99.0/24"))
_GLOBAL_UNICAST_IPV6 = ipaddress.IPv6Network("2000::/3")
_SPECIAL_IPV6 = tuple(ipaddress.IPv6Network(network) for network in ("2001::/23", "2002::/16", "3fff::/20"))


@dataclass(frozen=True)
class PublicHttpTarget:
    scheme: str
    hostname: str
    authority: str
    port: int
    request_target: str
    ips: tuple[str, ...]


def reject_invalid_url_characters(url: str) -> None:
    if _INVALID_URL_CHAR.search(url):
        raise ValueError("can't access URL: invalid HTTP URL")


def resolve_public_http_target(url: str) -> PublicHttpTarget:
    reject_invalid_url_characters(url)
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise ValueError("can't access URL: invalid HTTP URL") from exc
    if port == 0:
        raise ValueError("can't access URL: invalid HTTP URL")

    if parts.scheme not in {"http", "https"}:
        raise ValueError("can't access URL: only HTTP or HTTPS URLs are allowed")

    hostname, authority = _http_authority(parts)
    port = port if port is not None else (443 if parts.scheme == "https" else 80)
    try:
        request_target = parse_url(url).request_uri
    except LocationParseError as exc:
        raise ValueError("can't access URL: invalid HTTP URL") from exc
    return PublicHttpTarget(
        parts.scheme, hostname, authority, port, request_target, _resolve_public_ips(hostname, port)
    )


def _http_authority(parts: SplitResult) -> tuple[str, str]:
    hostname = parts.hostname
    bracketed = parts.netloc.startswith("[")
    _, separator, tail = parts.netloc.partition("]" if bracketed else ":")
    suffix = tail if bracketed else separator + tail
    if not hostname or "@" in parts.netloc or "%" in hostname or not re.fullmatch(r"(?::[0-9]+)?", suffix):
        raise ValueError("can't access URL: invalid HTTP URL")

    if bracketed:
        try:
            ipaddress.IPv6Address(hostname)
        except ValueError as exc:
            raise ValueError("can't access URL: invalid HTTP URL") from exc
    else:
        try:
            hostname = parse_url(f"{parts.scheme}://{parts.netloc}").host or ""
        except LocationParseError as exc:
            raise ValueError("can't access URL: invalid hostname") from exc
        name = hostname.removesuffix(".")
        if len(name) > 253 or not all(_HOST_LABEL.fullmatch(label) for label in name.split(".")):
            raise ValueError("can't access URL: invalid hostname")

    authority = f"[{hostname}]{suffix}" if bracketed else f"{hostname}{suffix}"
    return hostname, authority


def _resolve_public_ips(hostname: str, port: int) -> tuple[str, ...]:
    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        literal = None
    if literal is not None:
        return (str(_public_ip(literal)),)

    try:
        answers = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError("can't access URL: could not resolve hostname") from exc
    if not answers:
        raise ValueError("can't access URL: could not resolve hostname")
    return tuple(dict.fromkeys(str(_public_ip(ipaddress.ip_address(answer[4][0]))) for answer in answers))


def _public_ip(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped

    allowed = address.is_global and not address.is_multicast and not address.is_reserved
    if isinstance(address, ipaddress.IPv4Address):
        allowed = allowed and address != _AZURE_PLATFORM_IP and not any(address in network for network in _SPECIAL_IPV4)
    else:
        allowed = (
            allowed
            and address.scope_id is None
            and address in _GLOBAL_UNICAST_IPV6
            and not any(address in network for network in _SPECIAL_IPV6)
        )
    if not allowed:
        raise ValueError("can't access URL: destination must resolve only to public IP addresses")
    return address
