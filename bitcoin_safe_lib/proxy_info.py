"""Shared proxy configuration for HTTP clients and Bitcoin networking."""

from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass, field
from ipaddress import ip_address
from socket import SOCK_STREAM, getaddrinfo
from struct import unpack
from threading import BoundedSemaphore, Thread
from time import monotonic
from urllib.parse import quote, unquote, urlparse

import bdkpython as bdk
import socks

SOCKS_SCHEMES = {"socks4": socks.SOCKS4, "socks5": socks.SOCKS5, "socks5h": socks.SOCKS5}
SUPPORTED_SCHEMES = frozenset(SOCKS_SCHEMES) | {"http", "https"}
DNS_TIMEOUT_SECONDS = 5.0
_dns_slot = BoundedSemaphore(1)


def _resolve_host(host: str) -> str:
    """Bound DNS waiting and allow at most one outstanding system lookup."""
    deadline = monotonic() + DNS_TIMEOUT_SECONDS
    if not _dns_slot.acquire(timeout=DNS_TIMEOUT_SECONDS):
        raise TimeoutError(f"Timed out resolving proxy host {host!r}")
    result: Future[str] = Future()

    def resolve() -> None:
        try:
            result.set_result(str(getaddrinfo(host, None, type=SOCK_STREAM)[0][4][0]))
        except Exception as exc:
            result.set_exception(exc)
        finally:
            _dns_slot.release()

    try:
        Thread(target=resolve, daemon=True).start()
    except BaseException:
        _dns_slot.release()
        raise
    try:
        return result.result(timeout=max(0, deadline - monotonic()))
    except FutureTimeoutError as exc:
        raise TimeoutError(f"Timed out resolving proxy host {host!r}") from exc


@dataclass
class ProxyInfo:
    host: str | None
    port: int | None
    scheme: str = "socks5h"
    username: str | None = field(default=None, repr=False)
    password: str | None = field(default=None, repr=False)

    def get_socks_scheme(self) -> int:
        try:
            return SOCKS_SCHEMES[self.scheme]
        except KeyError as exc:
            raise ValueError(f"Unsupported SOCKS proxy scheme: {self.scheme}") from exc

    def _endpoint(self) -> tuple[str, int]:
        if not self.host or not self.host.strip():
            raise ValueError("Proxy host is required")
        if any(
            character.isspace() or ord(character) < 32 or ord(character) == 127
            for character in unquote(self.host)
        ):
            raise ValueError("Proxy host must not contain whitespace or control characters")
        if self.port is None or not 1 <= self.port <= 65535:
            raise ValueError("Proxy port must be between 1 and 65535")
        return self.host, self.port

    def _url(self, scheme: str) -> str:
        host, port = self._endpoint()
        if ":" in host and not (host.startswith("[") and host.endswith("]")):
            host = f"[{host}]"
        if self.username is None:
            if self.password is not None:
                raise ValueError("Proxy username is required when a password is provided")
            credentials = ""
        else:
            credentials = quote(self.username, safe="")
            if self.password is not None:
                credentials += ":" + quote(self.password, safe="")
            credentials += "@"
        return f"{scheme}://{credentials}{host}:{port}"

    def get_url(self) -> str:
        return self._url(self.scheme)

    def get_url_no_h(self) -> str:
        scheme = self.scheme[:-1] if self.scheme.endswith("h") else self.scheme
        return self._url(scheme)

    def get_requests_proxy_dict(self) -> dict[str, str]:
        return {"http": self.get_url(), "https": self.get_url()}

    @classmethod
    def parse(cls, proxy_url: str) -> "ProxyInfo":
        if proxy_url != proxy_url.strip() or any(
            ord(character) < 32 or ord(character) == 127 for character in proxy_url
        ):
            raise ValueError(
                "Proxy URL must not contain leading or trailing whitespace or control characters"
            )
        if "://" not in proxy_url:
            proxy_url = f"{cls.scheme}://{proxy_url}"
        parsed = urlparse(proxy_url)
        if parsed.scheme not in SUPPORTED_SCHEMES:
            raise ValueError(f"Unsupported proxy scheme: {parsed.scheme}")
        if parsed.path or parsed.params or "?" in proxy_url or "#" in proxy_url:
            raise ValueError("Proxy URL must not contain a path, query, or fragment")
        proxy = cls(
            host=parsed.hostname,
            port=parsed.port,
            scheme=parsed.scheme,
            username=unquote(parsed.username) if parsed.username is not None else None,
            password=unquote(parsed.password) if parsed.password is not None else None,
        )
        proxy._endpoint()
        return proxy

    def to_bdk(self) -> bdk.Socks5Proxy:
        if self.scheme not in ("socks5", "socks5h"):
            raise ValueError(f"BDK only supports SOCKS5 proxies, got {self.scheme}")
        if self.username is not None or self.password is not None:
            raise ValueError("BDK does not support proxy authentication")
        host, port = self._endpoint()
        if host.startswith("[") and host.endswith("]"):
            host = host[1:-1]
        try:
            address = ip_address(host)
        except ValueError:
            address = ip_address(_resolve_host(host))
        ip = (
            bdk.IpAddress.from_ipv4(*address.packed)
            if address.version == 4
            else bdk.IpAddress.from_ipv6(*unpack("!8H", address.packed))
        )
        return bdk.Socks5Proxy(address=ip, port=port)
