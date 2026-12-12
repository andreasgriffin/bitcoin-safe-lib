from unittest.mock import patch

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
