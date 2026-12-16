import pytest

from griptape.artifacts import ErrorArtifact, ListArtifact


class TestWebScraper:
    @pytest.fixture()
    def mock_fetch_url(self, mocker):
        return mocker.patch(
            "griptape.drivers.web_scraper.trafilatura_web_scraper_driver.TrafilaturaWebScraperDriver.fetch_url",
            return_value="<html>foobar</html>",
        )

    @pytest.fixture()
    def scraper(self):
        from griptape.tools import WebScraperTool

        return WebScraperTool()

    @pytest.mark.usefixtures("mock_fetch_url")
    def test_get_content(self, scraper):
        result = scraper.get_content({"values": {"url": "https://github.com/griptape-ai/griptape"}})

        assert isinstance(result, ListArtifact)

    def test_get_content_returns_error_for_blocked_address(self, scraper, mocker):
        transport = mocker.patch("urllib3.HTTPConnectionPool")
        mocker.patch("trafilatura.fetch_url", side_effect=AssertionError("unexpected Trafilatura download"))

        result = scraper.get_content({"values": {"url": "http://127.0.0.1/"}})

        assert isinstance(result, ErrorArtifact)
        assert "public IP" in result.value
        transport.assert_not_called()
