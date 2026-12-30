from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeURL(ValueError):
    pass


def validate_public_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafeURL("Only public HTTP and HTTPS URLs are supported")

    hostname = parsed.hostname.rstrip(".").lower()
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".local"):
        raise UnsafeURL("Internal hostnames are not allowed")

    try:
        addresses = {ipaddress.ip_address(info[4][0]) for info in socket.getaddrinfo(hostname, None)}
    except (OSError, ValueError) as exc:
        raise UnsafeURL("The URL host could not be resolved") from exc

    if not addresses or any(
        address.is_private or address.is_loopback or address.is_link_local or address.is_reserved
        for address in addresses
    ):
        raise UnsafeURL("Private and internal network addresses are not allowed")
    return parsed.geturl()
