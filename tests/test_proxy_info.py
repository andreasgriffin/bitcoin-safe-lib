from unittest.mock import patch
from threading import Event
from time import monotonic

import pytest
import socks
import bdkpython as bdk

from bitcoin_safe_lib.proxy_info import ProxyInfo


def test_parse_and_proxy_urls() -> None:
    proxy = ProxyInfo.parse("localhost:9050")
    assert proxy == ProxyInfo("localhost", 9050, "socks5h")
    assert proxy.get_url_no_h() == "socks5://localhost:9050"
    assert proxy.get_requests_proxy_dict() == {
        "http": "socks5h://localhost:9050",
        "https": "socks5h://localhost:9050",
    }
    assert proxy.get_socks_scheme() == socks.SOCKS5
    assert ProxyInfo.parse("socks4://localhost:1080").get_socks_scheme() == socks.SOCKS4


def test_bdk_proxy_resolves_host() -> None:
    proxy = ProxyInfo("proxy.local", 9050)
    with patch("bitcoin_safe_lib.proxy_info.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 0))]):
        result = proxy.to_bdk()
    assert result.port == 9050


def test_bdk_proxy_dns_timeout_does_not_wait_for_resolver(monkeypatch: pytest.MonkeyPatch) -> None:
    started = Event()
    release = Event()
    attempts: list[bool] = []

    def slow_resolver(*args: object, **kwargs: object) -> list[tuple]:
        attempts.append(True)
        started.set()
        release.wait(2)
        return [(2, 1, 6, "", ("127.0.0.1", 0))]

    monkeypatch.setattr("bitcoin_safe_lib.proxy_info.getaddrinfo", slow_resolver)
    monkeypatch.setattr("bitcoin_safe_lib.proxy_info.DNS_TIMEOUT_SECONDS", 0.05)
    start = monotonic()
    try:
        for _ in range(4):
            with pytest.raises(TimeoutError, match="Timed out resolving proxy host"):
                ProxyInfo("proxy.local", 9050).to_bdk()
        assert started.is_set()
        assert len(attempts) == 1
        assert monotonic() - start < 1
    finally:
        release.set()
    assert ProxyInfo("proxy.local", 9050).to_bdk().port == 9050
    assert len(attempts) == 2


def test_bdk_proxy_dns_errors_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_resolver(*args: object, **kwargs: object) -> list[tuple]:
        raise OSError("DNS unavailable")

    monkeypatch.setattr("bitcoin_safe_lib.proxy_info.getaddrinfo", fail_resolver)
    with pytest.raises(OSError, match="DNS unavailable"):
        ProxyInfo("proxy.local", 9050).to_bdk()


def test_ipv6_proxy_urls() -> None:
    proxy = ProxyInfo.parse("socks5h://[::1]:9050")
    assert proxy.host == "::1"
    assert proxy.get_url() == "socks5h://[::1]:9050"
    assert proxy.get_url_no_h() == "socks5://[::1]:9050"
    assert proxy.get_requests_proxy_dict() == {
        "http": "socks5h://[::1]:9050",
        "https": "socks5h://[::1]:9050",
    }
    assert ProxyInfo("[::1]", 9050).get_url() == "socks5h://[::1]:9050"


@pytest.mark.parametrize("scheme", ["socks4", "http", "https", "unknown"])
def test_bdk_rejects_non_socks5_schemes(scheme: str) -> None:
    proxy = ProxyInfo("proxy.example", 1080, scheme)
    with patch("bitcoin_safe_lib.proxy_info.getaddrinfo") as resolve:
        with pytest.raises(ValueError, match="BDK only supports SOCKS5"):
            proxy.to_bdk()
    resolve.assert_not_called()


@pytest.mark.parametrize("scheme", ["socks5", "socks5h"])
def test_bdk_accepts_socks5_schemes(scheme: str) -> None:
    assert ProxyInfo("127.0.0.1", 9050, scheme).to_bdk().port == 9050


@pytest.mark.parametrize("scheme", ["socks4", "socks5", "socks5h", "http", "https"])
def test_parse_accepts_supported_schemes(scheme: str) -> None:
    assert ProxyInfo.parse(f"{scheme}://localhost:9050").scheme == scheme


def test_unknown_schemes_are_not_treated_as_socks5() -> None:
    with pytest.raises(ValueError, match="Unsupported proxy scheme: ftp"):
        ProxyInfo.parse("ftp://localhost:9050")
    for scheme in ("http", "https", "unknown"):
        with pytest.raises(ValueError, match="Unsupported SOCKS proxy scheme"):
            ProxyInfo("localhost", 9050, scheme).get_socks_scheme()


@pytest.mark.parametrize("scheme", ["socks4", "socks5", "socks5h", "http", "https"])
def test_proxy_authentication_round_trips(scheme: str) -> None:
    proxy = ProxyInfo.parse(f"{scheme}://ali%40ce:p%3Ass%2F%E2%98%83@[::1]:9050")
    assert proxy.username == "ali@ce"
    assert proxy.password == "p:ss/☃"
    assert proxy.get_url() == f"{scheme}://ali%40ce:p%3Ass%2F%E2%98%83@[::1]:9050"
    assert proxy.get_requests_proxy_dict()["https"] == proxy.get_url()
    expected_scheme = "socks5" if scheme == "socks5h" else scheme
    assert proxy.get_url_no_h() == f"{expected_scheme}://ali%40ce:p%3Ass%2F%E2%98%83@[::1]:9050"
    assert "ali@ce" not in repr(proxy)
    assert "p:ss" not in repr(proxy)


@pytest.mark.parametrize("userinfo", ["alice", "alice:", ":secret", "alice:secret"])
def test_authentication_preserves_empty_or_missing_fields(userinfo: str) -> None:
    url = f"socks5h://{userinfo}@localhost:9050"
    assert ProxyInfo.parse(url).get_url() == url


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("socks5h://localhost", "Proxy port"),
        ("socks5h://:9050", "Proxy host"),
        ("socks5h://localhost:0", "Proxy port"),
        ("socks5h://localhost:65536", "Port out of range"),
        ("socks5h://localhost:abc", "Port could not be cast"),
        ("socks5h://localhost:-1", "Port could not be cast"),
    ],
)
def test_parse_rejects_invalid_endpoints(url: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ProxyInfo.parse(url)


@pytest.mark.parametrize(("host", "port"), [(None, 9050), ("", 9050), ("localhost", None), ("localhost", 0)])
def test_invalid_direct_endpoints_raise_value_error(host: str | None, port: int | None) -> None:
    proxy = ProxyInfo(host, port)
    with pytest.raises(ValueError, match="Proxy (host|port)"):
        proxy.get_url()
    with pytest.raises(ValueError, match="Proxy (host|port)"):
        proxy.to_bdk()


def test_bdk_rejects_proxy_authentication() -> None:
    proxy = ProxyInfo.parse("socks5h://alice:secret@localhost:9050")
    with patch("bitcoin_safe_lib.proxy_info.getaddrinfo") as resolve:
        with pytest.raises(ValueError, match="BDK does not support proxy authentication"):
            proxy.to_bdk()
    resolve.assert_not_called()


@pytest.mark.parametrize(
    ("host", "expected_groups"),
    [
        ("[::1]", (0, 0, 0, 0, 0, 0, 0, 1)),
        ("::ffff:192.0.2.1", (0, 0, 0, 0, 0, 0xFFFF, 0xC000, 0x0201)),
        ("[::ffff:192.0.2.1]", (0, 0, 0, 0, 0, 0xFFFF, 0xC000, 0x0201)),
    ],
)
def test_bdk_converts_ipv6_literals_without_dns(host: str, expected_groups: tuple[int, ...]) -> None:
    with (
        patch("bitcoin_safe_lib.proxy_info.getaddrinfo") as resolve,
        patch.object(bdk.IpAddress, "from_ipv6", wraps=bdk.IpAddress.from_ipv6) as convert,
    ):
        proxy = ProxyInfo(host, 9050).to_bdk()
    assert proxy.port == 9050
    convert.assert_called_once_with(*expected_groups)
    resolve.assert_not_called()


@pytest.mark.parametrize(
    "url",
    [
        "socks5h:// localhost :9050",
        "socks5h://local host:9050",
        "socks5h://%20localhost:9050",
        "socks5h://local\thost:9050",
        " socks5h://localhost:9050",
        "socks5h://localhost:9050 ",
        "socks5h://localhost:9050/",
        "socks5h://localhost:9050/path",
        "socks5h://localhost:9050?query",
        "socks5h://localhost:9050?",
        "socks5h://localhost:9050#fragment",
        "socks5h://localhost:9050#",
    ],
)
def test_parse_rejects_malformed_urls(url: str) -> None:
    with pytest.raises(ValueError):
        ProxyInfo.parse(url)


def test_direct_proxy_host_rejects_whitespace() -> None:
    proxy = ProxyInfo(" localhost ", 9050)
    with pytest.raises(ValueError, match="whitespace"):
        proxy.get_url()
    with pytest.raises(ValueError, match="whitespace"):
        proxy.to_bdk()


def test_encoded_delimiters_in_credentials_are_preserved() -> None:
    url = "socks5h://alice:p%3F%23%2F@localhost:9050"
    assert ProxyInfo.parse(url).get_url() == url
