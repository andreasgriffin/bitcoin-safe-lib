from unittest.mock import patch

import pytest
import socks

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
