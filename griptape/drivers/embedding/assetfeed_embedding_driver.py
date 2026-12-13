from __future__ import annotations

import os
from typing import TYPE_CHECKING

from attrs import Factory, define, field

from griptape.drivers.embedding.openai import OpenAiEmbeddingDriver

if TYPE_CHECKING:
    from griptape.drivers.embedding.base_embedding_driver import VectorOperation
    from griptape.tokenizers import BaseTokenizer


@define
class AssetFeedEmbeddingDriver(OpenAiEmbeddingDriver):
    """AssetFeed Embedding Driver. The API is OpenAI compatible and adds an `input_type` parameter.

    Attributes:
        model: AssetFeed embedding model name. Defaults to `assetfeed/assetfeed-embed-v1`.
        base_url: API URL. Defaults to the AssetFeed models API.
        api_key: API key to pass directly. Defaults to the `ASSETFEED_API_KEY` environment variable.
        dimensions: Optional output size. The model supports 1024, 512 and 256.
    """

    DEFAULT_MODEL = "assetfeed/assetfeed-embed-v1"
    DEFAULT_BASE_URL = "https://api.assetfeed.com/api/v1/models"

    model: str = field(default=DEFAULT_MODEL, kw_only=True, metadata={"serializable": True})
    base_url: str | None = field(default=DEFAULT_BASE_URL, kw_only=True, metadata={"serializable": True})
    api_key: str | None = field(
        default=Factory(lambda: os.environ.get("ASSETFEED_API_KEY")), kw_only=True, metadata={"serializable": False}
    )
    dimensions: int | None = field(default=None, kw_only=True, metadata={"serializable": True})
    # AssetFeed truncates long inputs on the server, and there is no OpenAI tokenizer for its model name.
    tokenizer: BaseTokenizer | None = field(default=None, kw_only=True)  # pyright: ignore[reportIncompatibleVariableOverride]

    def try_embed_chunk(self, chunk: str, *, vector_operation: VectorOperation | None = None, **kwargs) -> list[float]:
        extra_body = {}
        if vector_operation is not None:
            extra_body["input_type"] = "query" if vector_operation == "query" else "document"

        return self.client.embeddings.create(**self._params(chunk), extra_body=extra_body).data[0].embedding

    def _params(self, chunk: str) -> dict:
        params: dict = {"input": chunk, "model": self.model, "encoding_format": "float"}
        if self.dimensions is not None:
            params["dimensions"] = self.dimensions
        return params
