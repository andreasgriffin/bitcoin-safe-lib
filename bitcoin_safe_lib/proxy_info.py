"""Shared proxy configuration for HTTP clients and Bitcoin networking."""

from dataclasses import dataclass
from ipaddress import ip_address
from socket import SOCK_STREAM, getaddrinfo
from urllib.parse import urlparse

import bdkpython as bdk
import socks


@dataclass
class ProxyInfo:
    host: str | None
    port: int | None
    scheme: str = "socks5h"

    def get_socks_scheme(self) -> int:
        return socks.SOCKS4 if self.scheme == "socks4" else socks.SOCKS5

    def get_url(self) -> str:
        return f"{self.scheme}://{self.host}:{self.port}"

    def get_url_no_h(self) -> str:
        scheme = self.scheme[:-1] if self.scheme.endswith("h") else self.scheme
        return f"{scheme}://{self.host}:{self.port}"

    def get_requests_proxy_dict(self) -> dict[str, str]:
        return {"http": self.get_url(), "https": self.get_url()}

    @classmethod
    def parse(cls, proxy_url: str) -> "ProxyInfo":
        if "://" not in proxy_url:
            proxy_url = f"{cls.scheme}://{proxy_url}"
        parsed = urlparse(proxy_url)
        return cls(host=parsed.hostname, port=parsed.port, scheme=parsed.scheme)

    def to_bdk(self) -> bdk.Socks5Proxy:
        assert self.host, "No host set"
        assert self.port, "No port set"
        try:
            address = ip_address(self.host)
        except ValueError:
            address = ip_address(getaddrinfo(self.host, None, type=SOCK_STREAM)[0][4][0])
        parts = [
            int(part, 16 if address.version == 6 else 10)
            for part in address.exploded.replace(":", ".").split(".")
        ]
        ip = bdk.IpAddress.from_ipv4(*parts) if address.version == 4 else bdk.IpAddress.from_ipv6(*parts)
        return bdk.Socks5Proxy(address=ip, port=self.port)
