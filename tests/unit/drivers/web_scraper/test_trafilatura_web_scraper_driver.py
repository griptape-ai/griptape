import socket
import ssl
from http.client import HTTPResponse as HttpClientResponse
from io import BytesIO

import pytest
from requests.certs import where as ca_bundle_path
from urllib3 import connection as urllib3_connection
from urllib3.exceptions import NewConnectionError, SSLError
from urllib3.response import HTTPResponse

from griptape.drivers.web_scraper.trafilatura_web_scraper_driver import TrafilaturaWebScraperDriver

PUBLIC_IPV4 = "93.184.216.34"
PUBLIC_IPV6 = "2606:4700::1111"
USER_AGENT = "Griptape (+https://github.com/griptape-ai/griptape)"
HTML = f'<!DOCTYPE html><html>{"x" * 243}<a href="foobar.com">foobar</a></html>'
HTML_BYTES = HTML.encode()


def dns_answer(address, port=443):
    if ":" in address:
        return socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, port, 0, 0)
    return socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, port)


def response(body=HTML_BYTES, *, status=200, headers=None):
    return HTTPResponse(body=BytesIO(body), status=status, headers=headers, preload_content=False)


class TestTrafilaturaWebScraperDriver:
    @pytest.fixture(autouse=True)
    def _disable_legacy_downloader(self, mocker):
        mocker.patch("trafilatura.fetch_url", side_effect=AssertionError("unexpected Trafilatura download"))

    @pytest.fixture(autouse=True)
    def resolver(self, mocker):
        return mocker.patch("socket.getaddrinfo", return_value=[dns_answer(PUBLIC_IPV4)])

    @pytest.fixture(autouse=True)
    def http_pool(self, mocker):
        return mocker.patch("urllib3.HTTPConnectionPool")

    @pytest.fixture(autouse=True)
    def https_pool(self, mocker):
        pool = mocker.patch("urllib3.HTTPSConnectionPool")
        pool.return_value.__enter__.return_value.urlopen.return_value = response()
        return pool

    @pytest.fixture()
    def transport(self, https_pool):
        return https_pool.return_value.__enter__.return_value.urlopen

    @pytest.fixture()
    def web_scraper(self):
        return TrafilaturaWebScraperDriver(include_links=True)

    @pytest.mark.parametrize(
        "url",
        [
            "example.com",
            "file:///tmp/example.html",
            "https:///missing-host",
            "https://example.com:0/",
            "https://example.com:65536/",
            "https://example.com:/",
            "https://user:pass@example.com/",
            "https://[2001:db8::1]extra/",
        ],
    )
    def test_rejects_invalid_url_before_resolving(self, web_scraper, resolver, transport, url):
        with pytest.raises(ValueError, match="can't access URL"):
            web_scraper.fetch_url(url)

        resolver.assert_not_called()
        transport.assert_not_called()

    @pytest.mark.parametrize(
        "address",
        [
            "10.0.0.1",
            "127.0.0.1",
            "169.254.1.1",
            "169.254.169.254",
            "168.63.129.16",
            "100.100.100.200",
            "224.0.0.1",
            "192.0.0.8",
            "::1",
            "fc00::1",
            "fe80::1",
            "ff02::1",
            "64:ff9b::1",
            "2002::1",
            "3fff::1",
            "::ffff:127.0.0.1",
        ],
    )
    def test_rejects_blocked_dns_answer_before_connecting(self, web_scraper, resolver, transport, address):
        resolver.return_value = [dns_answer(address)]

        with pytest.raises(ValueError, match="public IP"):
            web_scraper.fetch_url("https://example.com/")

        transport.assert_not_called()

    def test_rejects_blocked_literal_before_connecting(self, web_scraper, resolver, transport):
        with pytest.raises(ValueError, match="public IP"):
            web_scraper.fetch_url("https://[::1]/")

        resolver.assert_not_called()
        transport.assert_not_called()

    @pytest.mark.parametrize("hostname", ["example.com", "my_service.example.com"])
    def test_rejects_mixed_dns_answers_before_connecting(self, web_scraper, resolver, https_pool, hostname):
        resolver.return_value = [dns_answer(PUBLIC_IPV4), dns_answer("::1")]

        with pytest.raises(ValueError, match="public IP"):
            web_scraper.fetch_url(f"https://{hostname}/")

        https_pool.assert_not_called()

    @pytest.mark.parametrize("answers", [[], socket.gaierror("name not found")])
    def test_rejects_dns_failure_before_connecting(self, web_scraper, resolver, transport, answers):
        if isinstance(answers, socket.gaierror):
            resolver.side_effect = answers
        else:
            resolver.return_value = answers

        with pytest.raises(ValueError, match="resolve"):
            web_scraper.fetch_url("https://example.com/")

        transport.assert_not_called()

    def test_http_uses_pinned_ip_and_original_host(self, web_scraper, resolver, http_pool):
        request = http_pool.return_value.__enter__.return_value.urlopen
        request.return_value = response()

        html = web_scraper.fetch_url("http://example.com:8080/page?q=1#fragment")

        assert html == HTML
        resolver.assert_called_once_with("example.com", 8080, type=socket.SOCK_STREAM)
        assert http_pool.call_args.args == (PUBLIC_IPV4, 8080)
        assert http_pool.call_args.kwargs["timeout"] == 30
        assert request.call_args.args == ("GET", "/page?q=1")
        assert request.call_args.kwargs["headers"]["Host"] == "example.com:8080"
        assert request.call_args.kwargs["headers"]["Accept-Encoding"] == "identity"
        assert request.call_args.kwargs["headers"]["User-Agent"] == USER_AGENT
        assert request.call_args.kwargs["redirect"] is False
        assert request.call_args.kwargs["retries"] is False
        assert request.call_args.kwargs["preload_content"] is False

    @pytest.mark.parametrize(
        ("url", "request_target"),
        [
            ("https://example.com/a/../b", "/b"),
            ("https://example.com/a?", "/a?"),
            ("https://example.com/a?q=1#section", "/a?q=1"),
        ],
    )
    def test_normalizes_request_target(self, web_scraper, transport, url, request_target):
        page = web_scraper.fetch_url(url)

        assert page == HTML
        assert transport.call_args.args == ("GET", request_target)

    @pytest.mark.parametrize("no_ssl", [False, True])
    def test_https_pins_ipv6_and_preserves_hostname_for_tls(self, resolver, https_pool, transport, no_ssl):
        resolver.return_value = [dns_answer(PUBLIC_IPV6)]
        driver = TrafilaturaWebScraperDriver(no_ssl=no_ssl)

        html = driver.fetch_url("https://example.com/")

        assert html == HTML
        assert https_pool.call_args.args == (PUBLIC_IPV6, 443)
        assert https_pool.call_args.kwargs["server_hostname"] == "example.com"
        assert https_pool.call_args.kwargs["assert_hostname"] == (False if no_ssl else "example.com")
        assert https_pool.call_args.kwargs["cert_reqs"] == (ssl.CERT_NONE if no_ssl else ssl.CERT_REQUIRED)
        if not no_ssl:
            assert https_pool.call_args.kwargs["ca_certs"] == ca_bundle_path()
        assert transport.call_args.kwargs["headers"]["Host"] == "example.com"

    def test_https_preserves_idna_hostname_and_dns_root_dot(self, web_scraper, resolver, https_pool, transport):
        page = web_scraper.fetch_url("https://stra\u00dfe.example./")

        assert page == HTML
        resolver.assert_called_once_with("xn--strae-oqa.example.", 443, type=socket.SOCK_STREAM)
        assert transport.call_args.kwargs["headers"]["Host"] == "xn--strae-oqa.example."
        assert https_pool.call_args.kwargs["server_hostname"] == "xn--strae-oqa.example"
        assert https_pool.call_args.kwargs["assert_hostname"] == "xn--strae-oqa.example"

    @pytest.mark.parametrize("hostname", ["my_service.example.com", "_service_.example.com"])
    def test_https_accepts_underscores_in_hostname(self, web_scraper, resolver, https_pool, transport, hostname):
        html = web_scraper.fetch_url(f"https://{hostname}/")

        assert html == HTML
        resolver.assert_called_once_with(hostname, 443, type=socket.SOCK_STREAM)
        assert https_pool.call_args.args == (PUBLIC_IPV4, 443)
        assert https_pool.call_args.kwargs["server_hostname"] == hostname
        assert https_pool.call_args.kwargs["assert_hostname"] == hostname
        assert transport.call_args.kwargs["headers"]["Host"] == hostname

    def test_missing_trafilatura_does_not_connect(self, web_scraper, https_pool, mocker):
        mocker.patch(
            "griptape.drivers.web_scraper.trafilatura_web_scraper_driver.import_optional_dependency",
            side_effect=ImportError("Missing Trafilatura"),
        )

        with pytest.raises(ImportError, match="Missing Trafilatura"):
            web_scraper.fetch_url("https://example.com/")

        https_pool.assert_not_called()

    def test_connect_failure_tries_next_approved_address(self, web_scraper, resolver, https_pool, transport):
        resolver.return_value = [dns_answer(PUBLIC_IPV6), dns_answer(PUBLIC_IPV4)]
        transport.side_effect = [NewConnectionError(None, "unreachable"), response()]

        page = web_scraper.fetch_url("https://example.com/")

        assert page == HTML
        resolver.assert_called_once()
        assert [call.args for call in https_pool.call_args_list] == [(PUBLIC_IPV6, 443), (PUBLIC_IPV4, 443)]
        for pool_call, request_call in zip(https_pool.call_args_list, transport.call_args_list, strict=True):
            assert pool_call.kwargs["server_hostname"] == "example.com"
            assert pool_call.kwargs["assert_hostname"] == "example.com"
            assert request_call.kwargs["headers"]["Host"] == "example.com"
        assert https_pool.return_value.__exit__.call_count == 2

    def test_tls_failure_does_not_retry_without_verification(self, web_scraper, resolver, https_pool, transport):
        resolver.return_value = [dns_answer(PUBLIC_IPV6), dns_answer(PUBLIC_IPV4)]
        transport.side_effect = SSLError("certificate verify failed")

        with pytest.raises(RuntimeError, match="can't access URL"):
            web_scraper.fetch_url("https://example.com/")

        https_pool.assert_called_once()
        transport.assert_called_once()

    def test_checks_and_pins_each_redirect_including_relative_redirect(
        self, web_scraper, resolver, https_pool, transport
    ):
        # Given an origin that redirects twice and changes its DNS answer before the second hop.
        second_ip = "1.1.1.1"
        resolver.side_effect = [[dns_answer(PUBLIC_IPV4)], [dns_answer(PUBLIC_IPV6)], [dns_answer(second_ip)]]
        transport.side_effect = [
            response(status=302, headers={"Location": "/next"}),
            response(status=307, headers={"Location": "https://other.example/final"}),
            response(),
        ]

        # When the driver fetches the original URL.
        html = web_scraper.fetch_url("https://example.com/")

        # Then each hop uses its approved address, path and authority and sends the User-Agent.
        assert html == HTML
        assert [call.args[0] for call in resolver.call_args_list] == ["example.com", "example.com", "other.example"]
        assert [call.args[0] for call in https_pool.call_args_list] == [PUBLIC_IPV4, PUBLIC_IPV6, second_ip]
        assert [call.args[1] for call in transport.call_args_list] == ["/", "/next", "/final"]
        assert [call.kwargs["headers"]["Host"] for call in transport.call_args_list] == [
            "example.com",
            "example.com",
            "other.example",
        ]
        for call in transport.call_args_list:
            assert call.kwargs["headers"]["User-Agent"] == USER_AGENT

    @pytest.mark.parametrize("query", ["?", "?q=?"])
    def test_redirect_preserves_query(self, web_scraper, resolver, transport, query):
        transport.side_effect = [response(status=302, headers={"Location": f"{query}#section"}), response()]

        html = web_scraper.fetch_url("https://example.com/page?old=1")

        assert html == HTML
        assert resolver.call_count == 2
        assert [call.args[1] for call in transport.call_args_list] == ["/page?old=1", f"/page{query}"]

    def test_stops_before_connecting_to_blocked_redirect(self, web_scraper, resolver, https_pool, transport):
        resolver.side_effect = [[dns_answer(PUBLIC_IPV4)], [dns_answer("10.0.0.1")]]
        redirect = response(status=302, headers={"Location": "https://other.example/"})
        transport.return_value = redirect

        with pytest.raises(ValueError, match="public IP"):
            web_scraper.fetch_url("https://example.com/")

        https_pool.assert_called_once()
        transport.assert_called_once()
        assert redirect.closed

    def test_rejects_non_http_redirect_before_connecting(self, web_scraper, resolver, transport):
        transport.return_value = response(status=302, headers={"Location": "file:///tmp/example.html"})

        with pytest.raises(ValueError, match="HTTP or HTTPS"):
            web_scraper.fetch_url("https://example.com/")

        resolver.assert_called_once()
        transport.assert_called_once()

    def test_caps_redirects(self, web_scraper, transport):
        transport.side_effect = [response(status=302, headers={"Location": "/next"}) for _ in range(3)]

        with pytest.raises(RuntimeError, match="redirect limit"):
            web_scraper.fetch_url("https://example.com/")

        assert transport.call_count == 3

    def test_rejects_oversized_response_and_closes_it(self, web_scraper, transport):
        large_response = response(b"x" * 20_000_001)
        transport.return_value = large_response

        with pytest.raises(RuntimeError, match="response too large"):
            web_scraper.fetch_url("https://example.com/")

        assert large_response.closed

    @pytest.mark.parametrize("extra_bytes", [0, 1])
    def test_reads_chunked_body_in_bounded_blocks(self, web_scraper, transport, mocker, extra_bytes):
        limit = 20_000_000
        length = limit + extra_bytes
        wire = BytesIO(
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
            + f"{length:x}\r\n".encode()
            + b"x" * length
            + b"\r\n0\r\n\r\n"
        )
        socket_io = mocker.Mock()
        socket_io.makefile.return_value = wire
        raw_response = HttpClientResponse(socket_io)
        raw_response.begin()
        chunked_response = HTTPResponse(
            body=raw_response,
            headers=dict(raw_response.headers.items()),
            status=raw_response.status,
            original_response=raw_response,
            preload_content=False,
        )
        read = mocker.spy(chunked_response, "read")
        transport.return_value = chunked_response

        if extra_bytes:
            with pytest.raises(RuntimeError, match="response too large"):
                web_scraper.fetch_url("https://example.com/")
        else:
            html = web_scraper.fetch_url("https://example.com/")
            assert len(html) == limit
            assert html.strip("x") == ""

        assert max(call.args[0] for call in read.call_args_list) <= 64 * 1024
        assert all(call.args[0] > 0 for call in read.call_args_list)
        assert sum(len(chunk) for chunk in read.spy_return_list if chunk) == length
        assert chunked_response.closed
        assert wire.closed

    def test_rejects_truncated_response_and_closes_it(self, web_scraper, transport):
        partial_response = response(headers={"Content-Length": str(len(HTML_BYTES) + 1)})
        partial_response.enforce_content_length = False
        transport.return_value = partial_response

        with pytest.raises(RuntimeError, match="incomplete response body"):
            web_scraper.fetch_url("https://example.com/")

        assert partial_response.closed

    def test_rejects_unexpected_content_encoding(self, web_scraper, transport):
        encoded_response = response(headers={"Content-Encoding": "gzip"})
        transport.return_value = encoded_response

        with pytest.raises(RuntimeError, match="unsupported content encoding"):
            web_scraper.fetch_url("https://example.com/")

        assert encoded_response.closed

    def test_decodes_html_to_unicode(self, web_scraper, transport):
        html = '<html><head><meta charset="windows-1252"></head><body>Cost: \u20ac12.</body></html>'
        transport.return_value = response(html.encode("windows-1252"))

        page = web_scraper.fetch_url("https://example.com/")

        assert page == html

    def test_scrape_url(self, web_scraper):
        artifact = web_scraper.scrape_url("https://example.com/")
        assert "[foobar](foobar.com)" in artifact.value

    def test_scrape_url_exclude_links(self):
        artifact = TrafilaturaWebScraperDriver(include_links=False).scrape_url("https://example.com/")
        assert "[foobar](foobar.com)" not in artifact.value
        assert "foobar" in artifact.value

    @pytest.mark.parametrize("extracted_page", ["", None])
    def test_scrape_url_raises_when_extraction_fails(self, web_scraper, mocker, extracted_page):
        mocker.patch("trafilatura.extract", return_value=extracted_page)

        with pytest.raises(Exception, match="can't extract page"):
            web_scraper.scrape_url("https://example.com/")


class TestTrafilaturaTransport:
    @pytest.fixture()
    def socket_io(self, mocker):
        wire = BytesIO(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(HTML_BYTES) + HTML_BYTES)
        sock = mocker.Mock(spec=ssl.SSLSocket)
        sock.makefile.return_value = wire
        sock.selected_alpn_protocol.return_value = None
        sock.version.return_value = "TLSv1.3"
        yield sock, wire
        wire.close()

    def test_real_http_pool_reaches_second_approved_ip(self, mocker, socket_io):
        # Given two approved answers and a socket dial that fails for the first one.
        sock, wire = socket_io
        resolve = mocker.patch("socket.getaddrinfo", return_value=[dns_answer(PUBLIC_IPV6), dns_answer(PUBLIC_IPV4)])
        dial = mocker.patch("urllib3.util.connection.create_connection", side_effect=[OSError("unreachable"), sock])

        # When the real pool sends the request over the second socket.
        page = TrafilaturaWebScraperDriver().fetch_url("http://example.com:8080/a/../b?#section")

        # Then neither address is looked up again and HTTP uses the original authority.
        assert page == HTML
        resolve.assert_called_once_with("example.com", 8080, type=socket.SOCK_STREAM)
        assert [call.args[0] for call in dial.call_args_list] == [(PUBLIC_IPV6, 8080), (PUBLIC_IPV4, 8080)]
        request = b"".join(call.args[0] for call in sock.sendall.call_args_list)
        assert request.startswith(b"GET /b? HTTP/1.1\r\n")
        assert b"\r\nHost: example.com:8080\r\n" in request
        sock.close.assert_called()
        assert wire.closed

    @pytest.mark.parametrize("certificate_hostname", ["example.com", "other.example"])
    def test_real_https_pool_verifies_origin_identity(self, mocker, socket_io, certificate_hostname):
        # Stub TLS I/O and let urllib3 build the SSL context and verify the peer name.
        sock, wire = socket_io
        sock.getpeercert.return_value = {"subjectAltName": [("DNS", certificate_hostname)]}
        resolve = mocker.patch("socket.getaddrinfo", return_value=[dns_answer(PUBLIC_IPV4), dns_answer(PUBLIC_IPV6)])
        dial = mocker.patch("urllib3.util.connection.create_connection", return_value=sock)
        wrap = mocker.patch.object(urllib3_connection, "ssl_wrap_socket", return_value=sock)
        driver = TrafilaturaWebScraperDriver()

        if certificate_hostname == "example.com":
            page = driver.fetch_url("https://example.com/")
            assert page == HTML
            request = b"".join(call.args[0] for call in sock.sendall.call_args_list)
            assert b"\r\nHost: example.com\r\n" in request
            assert wire.closed
        else:
            with pytest.raises(RuntimeError, match="HTTP request failed") as error:
                driver.fetch_url("https://example.com/")
            assert isinstance(error.value.__cause__, SSLError)
            sock.sendall.assert_not_called()

        resolve.assert_called_once_with("example.com", 443, type=socket.SOCK_STREAM)
        dial.assert_called_once()
        assert dial.call_args.args[0] == (PUBLIC_IPV4, 443)
        wrap.assert_called_once()
        assert wrap.call_args.kwargs["server_hostname"] == "example.com"
        assert wrap.call_args.kwargs["ssl_context"].verify_mode == ssl.CERT_REQUIRED
        assert wrap.call_args.kwargs["ca_certs"] == ca_bundle_path()
        sock.close.assert_called()
