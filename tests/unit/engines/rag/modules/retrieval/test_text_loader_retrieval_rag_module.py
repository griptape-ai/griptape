import pytest

from griptape.drivers.vector.local import LocalVectorStoreDriver
from griptape.engines.rag import RagContext
from griptape.engines.rag.modules import TextLoaderRetrievalRagModule
from griptape.loaders import WebLoader
from tests.mocks.mock_embedding_driver import MockEmbeddingDriver

MAX_TOKENS = 50


class TestTextLoaderRetrievalRagModule:
    @pytest.fixture(autouse=True)
    def _mock_fetch_url(self, mocker):
        mocker.patch(
            "griptape.drivers.web_scraper.trafilatura_web_scraper_driver.TrafilaturaWebScraperDriver.fetch_url",
            return_value="<html>foobar</html>",
        )

    def test_run(self):
        embedding_driver = MockEmbeddingDriver()

        module = TextLoaderRetrievalRagModule(
            loader=WebLoader(),
            vector_store_driver=LocalVectorStoreDriver(embedding_driver=embedding_driver),
            source="https://www.griptape.ai",
        )

        artifacts = module.run(RagContext(query="foo"))

        assert artifacts[0].value == "foobar"
