import pytest

from griptape.artifacts import ImageArtifact, TextArtifact
from griptape.drivers.embedding.assetfeed import AssetFeedEmbeddingDriver


class TestAssetFeedEmbeddingDriver:
    @pytest.fixture(autouse=True)
    def mock_openai(self, mocker):
        mock_openai_class = mocker.patch("openai.OpenAI")
        mock_create = mock_openai_class.return_value.embeddings.create

        mock_embedding = mocker.Mock()
        mock_embedding.embedding = [0, 1, 0]
        mock_response = mocker.Mock()
        mock_response.data = [mock_embedding]
        mock_create.return_value = mock_response

        mock_create.openai_class = mock_openai_class
        return mock_create

    def test_init(self):
        driver = AssetFeedEmbeddingDriver(api_key="key")

        assert driver.model == "assetfeed/assetfeed-embed-v1"
        assert driver.base_url == "https://api.assetfeed.com/api/v1/models"

    def test_api_key_from_env(self, monkeypatch, mock_openai):
        monkeypatch.setenv("ASSETFEED_API_KEY", "env-key")

        driver = AssetFeedEmbeddingDriver()
        driver.embed("foobar")

        assert mock_openai.openai_class.call_args.kwargs["api_key"] == "env-key"
        assert mock_openai.openai_class.call_args.kwargs["base_url"] == "https://api.assetfeed.com/api/v1/models"

    def test_embed_input_type(self, mock_openai):
        driver = AssetFeedEmbeddingDriver(api_key="key")

        assert driver.embed("foobar", vector_operation="query") == [0, 1, 0]
        assert mock_openai.call_args.kwargs["input"] == "foobar"
        assert mock_openai.call_args.kwargs["model"] == "assetfeed/assetfeed-embed-v1"
        assert mock_openai.call_args.kwargs["encoding_format"] == "float"
        assert mock_openai.call_args.kwargs["extra_body"] == {"input_type": "query"}

        driver.embed(TextArtifact("foobar"), vector_operation="upsert")
        assert mock_openai.call_args.kwargs["extra_body"] == {"input_type": "document"}

    def test_embed_without_vector_operation(self, mock_openai):
        AssetFeedEmbeddingDriver(api_key="key").embed("foobar")

        assert mock_openai.call_args.kwargs["extra_body"] == {}

    def test_embed_dimensions(self, mock_openai):
        AssetFeedEmbeddingDriver(api_key="key", dimensions=256).embed("foobar")

        assert mock_openai.call_args.kwargs["dimensions"] == 256

    def test_embed_image_error(self):
        driver = AssetFeedEmbeddingDriver(api_key="key")

        with pytest.raises(ValueError, match="AssetFeedEmbeddingDriver does not support embedding images."):
            driver.embed(ImageArtifact(b"foobar", format="jpeg", width=1, height=1))
