import ipaddress
import socket
from urllib.parse import urlparse

from app.core.config import settings


def validate_application_url(url: str) -> str:
    """Only allow public http(s) URLs to be opened in the browser.

    Blocks localhost and private/loopback IPs so a user cannot make the
    server open internal addresses. Note: a normal domain that resolves
    to a private IP is not caught here (no DNS lookup).
    """

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Application URL must start with http:// or https://")

    if settings.allow_local_application_urls:
        return url

    host = parsed.hostname.lower()

    if (
        host == "localhost"
        or host.endswith(".localhost")
        or host.endswith(".local")
        or host.endswith(".internal")
    ):
        raise ValueError("Local addresses are not allowed.")

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        try:
            # catches forms like 2130706433 or 0x7f.1 that browsers accept
            ip = ipaddress.ip_address(socket.inet_ntoa(socket.inet_aton(host)))
        except OSError:
            return url  # normal domain name

    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped

    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    ):
        raise ValueError("Private network addresses are not allowed.")

    return url


def resolve_host(host: str) -> list[str]:
    """IP addresses a host name points to (replaced in tests)."""

    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve {host}.") from exc

    return sorted({info[4][0] for info in infos})


def is_public_ip(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])

    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped

    return ip.is_global and not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def assert_public_url(url: str) -> str:
    """validate_application_url plus a DNS check, used for every request
    the browser makes (including each redirect).

    A normal-looking name that points to a private address is refused. A
    DNS answer can still change between this check and the browser's own
    lookup (DNS rebinding), so this lowers the risk and does not remove it.
    """

    validate_application_url(url)

    if settings.allow_local_application_urls:
        return url

    host = (urlparse(url).hostname or "").lower()

    try:
        ipaddress.ip_address(host)
        return url  # a literal address was already judged above
    except ValueError:
        pass

    addresses = resolve_host(host)

    if not addresses or not all(is_public_ip(address) for address in addresses):
        raise ValueError(f"{host} points to a private network address.")

    return url
