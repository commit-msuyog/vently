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
