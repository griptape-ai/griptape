import json
import logging
import ssl
from contextlib import closing
from io import BytesIO
from typing import TYPE_CHECKING
from urllib.parse import urljoin

import urllib3
from attrs import define, field
from requests.utils import DEFAULT_CA_BUNDLE_PATH

from griptape.artifacts import TextArtifact
from griptape.drivers.web_scraper import BaseWebScraperDriver
from griptape.drivers.web_scraper._url_policy import reject_invalid_url_characters, resolve_public_http_target
from griptape.utils import import_optional_dependency

if TYPE_CHECKING:
    from urllib3.response import BaseHTTPResponse

    from griptape.drivers.web_scraper._url_policy import PublicHttpTarget

_DOWNLOAD_TIMEOUT = 30
_MAX_REDIRECTS = 2
_MIN_FILE_SIZE = 10
_MAX_FILE_SIZE = 20_000_000
_READ_SIZE = 64 * 1024


@define
class TrafilaturaWebScraperDriver(BaseWebScraperDriver):
    include_links: bool = field(default=True, kw_only=True)
    no_ssl: bool = field(default=False, kw_only=True)

    def fetch_url(self, url: str) -> str:
        detect_encoding = import_optional_dependency("trafilatura.utils").detect_encoding
        for hop in range(_MAX_REDIRECTS + 1):
            target = resolve_public_http_target(url)
            location, body = self._fetch_hop(target)
            if location:
                if hop == _MAX_REDIRECTS:
                    break
                url = _join_redirect(url, location)
                continue

            page = _decode_html(body, detect_encoding(body))
            if len(page) < _MIN_FILE_SIZE:
                raise RuntimeError("can't access URL: response too short")
            return page

        raise RuntimeError("can't access URL: redirect limit exceeded")

    def _fetch_hop(self, target: "PublicHttpTarget") -> tuple[str, bytes]:
        last_connect_error = None
        for ip in target.ips:
            with self._connection_pool(target, ip) as pool:
                try:
                    try:
                        response = pool.urlopen(
                            "GET",
                            target.request_target,
                            headers={
                                "Host": target.authority,
                                "Accept-Encoding": "identity",
                                "User-Agent": "Griptape (+https://github.com/griptape-ai/griptape)",
                            },
                            redirect=False,
                            retries=False,
                            preload_content=False,
                            decode_content=False,
                        )
                    except urllib3.exceptions.ConnectTimeoutError as exc:
                        # NewConnectionError also inherits from ConnectTimeoutError.
                        last_connect_error = exc
                        continue
                    with closing(response):
                        location = response.get_redirect_location()
                        return (location, b"") if location else ("", _read_html_body(response))
                except urllib3.exceptions.HTTPError as exc:
                    raise RuntimeError("can't access URL: HTTP request failed") from exc

        raise RuntimeError("can't access URL: HTTP request failed") from last_connect_error

    def _connection_pool(self, target: "PublicHttpTarget", ip: str) -> urllib3.HTTPConnectionPool:
        if target.scheme == "http":
            return urllib3.HTTPConnectionPool(ip, target.port, timeout=_DOWNLOAD_TIMEOUT)

        tls_hostname = target.hostname.removesuffix(".")
        return urllib3.HTTPSConnectionPool(
            ip,
            target.port,
            timeout=_DOWNLOAD_TIMEOUT,
            server_hostname=tls_hostname,
            assert_hostname=False if self.no_ssl else tls_hostname,
            cert_reqs=ssl.CERT_NONE if self.no_ssl else ssl.CERT_REQUIRED,
            ca_certs=None if self.no_ssl else DEFAULT_CA_BUNDLE_PATH,
        )

    def extract_page(self, page: str) -> TextArtifact:
        trafilatura = import_optional_dependency("trafilatura")
        config = trafilatura.settings.use_config()
        logging.getLogger("trafilatura").setLevel(logging.FATAL)

        extracted_page = trafilatura.extract(
            page,
            include_links=self.include_links,
            output_format="json",
            config=config,
        )

        if not extracted_page:
            raise Exception("can't extract page")

        text = json.loads(extracted_page).get("text")

        return TextArtifact(text)


def _join_redirect(base: str, location: str) -> str:
    reject_invalid_url_characters(location)
    reference = location.partition("#")[0]
    if not reference:
        return base
    url = urljoin(base, reference)
    # urljoin on older Python versions drops a bare query delimiter.
    return url.partition("?")[0] + "?" if reference.partition("?")[1:] == ("?", "") else url


def _read_html_body(response: "BaseHTTPResponse") -> bytes:
    if response.status != 200:
        raise RuntimeError(f"can't access URL: HTTP status {response.status}")
    if response.headers.get("Content-Encoding", "identity").strip().lower() != "identity":
        raise RuntimeError("can't access URL: unsupported content encoding")
    with BytesIO() as body:
        size = 0
        while chunk := response.read(min(_READ_SIZE, _MAX_FILE_SIZE + 1 - size)):
            size += len(chunk)
            if size > _MAX_FILE_SIZE:
                raise RuntimeError("can't access URL: response too large")
            body.write(chunk)
        if response.length_remaining:
            raise RuntimeError("can't access URL: incomplete response body")
        return body.getvalue()


def _decode_html(body: bytes, encodings: list[str]) -> str:
    # Trafilatura's full decoder can decompress the body again and exceed the byte limit.
    for encoding in encodings:
        try:
            return body.decode(encoding)
        except (LookupError, UnicodeError):
            continue
    return body.decode("utf-8", errors="replace")
