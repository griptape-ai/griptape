import pytest
import requests

from griptape.artifacts import TextArtifact
from griptape.drivers.rerank.assetfeed import AssetFeedRerankDriver


class TestAssetFeedRerankDriver:
    @pytest.fixture()
    def mock_post(self, mocker):
        return mocker.patch(
            "griptape.drivers.rerank.assetfeed_rerank_driver.requests.post",
            return_value=mocker.Mock(
                status_code=200,
                json=lambda: {
                    "results": [{"index": 2, "relevance_score": 0.9}, {"index": 0, "relevance_score": 0.2}],
                },
            ),
        )

    def test_run(self, mock_post):
        driver = AssetFeedRerankDriver(api_key="key")
        artifacts = [TextArtifact("foo"), TextArtifact("bar"), TextArtifact("baz")]

        result = driver.run("hello", artifacts=artifacts)

        assert result == [artifacts[2], artifacts[0]]
        assert mock_post.call_args.kwargs["url"] == "https://api.assetfeed.com/api/v1/models/rerank"
        assert mock_post.call_args.kwargs["headers"] == {"Authorization": "Bearer key"}
        assert mock_post.call_args.kwargs["json"] == {
            "model": "assetfeed/assetfeed-rerank-v1",
            "query": "hello",
            "documents": ["foo", "bar", "baz"],
        }

    def test_run_top_n(self, mock_post):
        AssetFeedRerankDriver(api_key="key", top_n=2).run("hello", artifacts=[TextArtifact(s) for s in "abc"])

        assert mock_post.call_args.kwargs["json"]["top_n"] == 2

    def test_api_key_from_env(self, monkeypatch, mock_post):
        monkeypatch.setenv("ASSETFEED_API_KEY", "env-key")

        AssetFeedRerankDriver().run("hello", artifacts=[TextArtifact(s) for s in "abc"])

        assert mock_post.call_args.kwargs["headers"] == {"Authorization": "Bearer env-key"}

    def test_run_maps_indexes_after_filtering_empty_artifacts(self, mock_post):
        artifacts = [TextArtifact(""), TextArtifact("foo"), TextArtifact("bar"), TextArtifact("baz")]

        result = AssetFeedRerankDriver(api_key="key").run("hello", artifacts=artifacts)

        assert result == [artifacts[3], artifacts[1]]
        assert mock_post.call_args.kwargs["json"]["documents"] == ["foo", "bar", "baz"]

    def test_run_empty_artifacts(self, mock_post):
        driver = AssetFeedRerankDriver(api_key="key")

        assert driver.run("hello", artifacts=[]) == []
        assert driver.run("hello", artifacts=[TextArtifact("")]) == []
        mock_post.assert_not_called()

    def test_run_error(self, mocker):
        mocker.patch(
            "griptape.drivers.rerank.assetfeed_rerank_driver.requests.post",
            return_value=mocker.Mock(raise_for_status=mocker.Mock(side_effect=requests.exceptions.HTTPError())),
        )

        with pytest.raises(requests.exceptions.HTTPError):
            AssetFeedRerankDriver(api_key="key").run("hello", artifacts=[TextArtifact("foo")])
