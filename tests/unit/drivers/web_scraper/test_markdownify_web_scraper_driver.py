from textwrap import dedent

import pytest

from griptape.drivers.web_scraper.markdownify_web_scraper_driver import MarkdownifyWebScraperDriver

LINK_HTML = '<html><a href="foobar.com">foobar</a></html>'


class TestMarkdownifyWebScraperDriver:
    @pytest.mark.parametrize("url", ["https://example.com/", "file:///tmp/example.html"])
    def test_fetch_url_fails_before_importing_playwright(self, mocker, url):
        import_optional = mocker.patch(
            "griptape.drivers.web_scraper.markdownify_web_scraper_driver.import_optional_dependency"
        )
        driver = MarkdownifyWebScraperDriver()

        with pytest.raises(RuntimeError, match="browser fetching is disabled"):
            driver.fetch_url(url)

        import_optional.assert_not_called()

    def test_extract_page(self):
        artifact = MarkdownifyWebScraperDriver().extract_page(LINK_HTML)
        assert artifact.value == "[foobar](foobar.com)"

    def test_extract_page_whitespace(self):
        html = dedent(
            """\
            <html>
                \t<br><br>
                <br>
                <h2>foo</h2>
                <br>
                <br>
                <ul>
                    <li>
                        bar:
                        <ul>
                            <li>baz</li>
                            <li>baz</li><br>\t<br>
                            <li>baz</li>
                        </ul>
                    </li>
                </ul><br>\t
            </html>
            """
        )
        artifact = MarkdownifyWebScraperDriver().extract_page(html)
        assert artifact.value == "foo\n---\n\n* bar:\n  + baz\n  + baz\n\n  + baz"

    def test_extract_page_no_excludes(self):
        driver = MarkdownifyWebScraperDriver(exclude_tags=[], exclude_classes=[], exclude_ids=[])
        artifact = driver.extract_page(LINK_HTML)
        assert artifact.value == "[foobar](foobar.com)"

    def test_extract_page_exclude_links(self):
        artifact = MarkdownifyWebScraperDriver(include_links=False).extract_page(LINK_HTML)
        assert artifact.value == "foobar"

    def test_extract_page_exclude_tags(self):
        driver = MarkdownifyWebScraperDriver(exclude_tags=["wow"], exclude_classes=[], exclude_ids=[])
        artifact = driver.extract_page("<html><pow>pow</pow><wow>wow</wow></html>")
        assert artifact.value == "pow"

    def test_extract_page_exclude_classes(self):
        driver = MarkdownifyWebScraperDriver(exclude_tags=[], exclude_classes=["now"], exclude_ids=[])
        artifact = driver.extract_page('<html><pow>pow</pow><wow class="now">wow</wow></html>')
        assert artifact.value == "pow"

    def test_extract_page_exclude_ids(self):
        driver = MarkdownifyWebScraperDriver(exclude_tags=[], exclude_classes=[], exclude_ids=["cow"])
        artifact = driver.extract_page('<html><pow>pow</pow><wow id="cow">wow</wow></html>')
        assert artifact.value == "pow"
