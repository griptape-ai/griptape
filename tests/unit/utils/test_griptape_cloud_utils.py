from griptape.utils.griptape_cloud import griptape_cloud_url


class TestGriptapeCloudUtils:
    def test_griptape_cloud_url(self):
        assert (
            griptape_cloud_url("https://cloud.griptape.ai", "api/chat/messages")
            == "https://cloud.griptape.ai/api/chat/messages"
        )
        assert (
            griptape_cloud_url("https://cloud.griptape.ai/", "api/chat/messages")
            == "https://cloud.griptape.ai/api/chat/messages"
        )
        assert (
            griptape_cloud_url("https://cloud.griptape.ai/", "/api/chat/messages")
            == "https://cloud.griptape.ai/api/chat/messages"
        )
        assert (
            griptape_cloud_url("https://cloud.griptape.ai", "/api/chat/messages")
            == "https://cloud.griptape.ai/api/chat/messages"
        )
        assert (
            griptape_cloud_url("https://cloud.griptape.ai/foo/bar", "api/chat/messages")
            == "https://cloud.griptape.ai/foo/bar/api/chat/messages"
        )
        assert (
            griptape_cloud_url("https://cloud.griptape.ai/foo/bar/", "api/chat/messages")
            == "https://cloud.griptape.ai/foo/bar/api/chat/messages"
        )
        assert (
            griptape_cloud_url("https://cloud.griptape.ai/foo/bar/", "/api/chat/messages")
            == "https://cloud.griptape.ai/foo/bar/api/chat/messages"
        )
        assert (
            griptape_cloud_url("https://cloud.griptape.ai/foo/bar", "/api/chat/messages")
            == "https://cloud.griptape.ai/foo/bar/api/chat/messages"
        )
