from __future__ import annotations

import os
from typing import TYPE_CHECKING

import requests
from attrs import Factory, define, field

from griptape.drivers.rerank.base_rerank_driver import BaseRerankDriver

if TYPE_CHECKING:
    from griptape.artifacts import TextArtifact


@define(kw_only=True)
class AssetFeedRerankDriver(BaseRerankDriver):
    """AssetFeed Rerank Driver.

    Attributes:
        model: AssetFeed rerank model name.
        base_url: API URL. Defaults to the AssetFeed models API.
        api_key: API key to pass directly. Defaults to the `ASSETFEED_API_KEY` environment variable.
        top_n: Optional maximum number of results to return.
    """

    model: str = field(default="assetfeed/assetfeed-rerank-v1", metadata={"serializable": True})
    base_url: str = field(default="https://api.assetfeed.com/api/v1/models", metadata={"serializable": True})
    api_key: str | None = field(
        default=Factory(lambda: os.environ.get("ASSETFEED_API_KEY")), metadata={"serializable": False}
    )
    top_n: int | None = field(default=None, metadata={"serializable": True})

    def run(self, query: str, artifacts: list[TextArtifact]) -> list[TextArtifact]:
        truthy_artifacts = [artifact for artifact in artifacts if artifact]

        if not truthy_artifacts:
            return []

        body: dict = {
            "model": self.model,
            "query": query,
            "documents": [artifact.to_text() for artifact in truthy_artifacts],
        }
        if self.top_n is not None:
            body["top_n"] = self.top_n

        response = requests.post(
            url=f"{self.base_url.rstrip('/')}/rerank",
            json=body,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=60,
        )
        response.raise_for_status()

        return [truthy_artifacts[result["index"]] for result in response.json()["results"]]
