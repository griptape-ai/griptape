---
search:
  boost: 2
---

## Overview

Rerank Drivers can be used to rerank search results for a particular query. Every Rerank Driver implements the following methods that can be used directly:

- `run(query: str, artifacts: list[TextArtifact])` reranks a list of [TextArtifact](../../reference/griptape/artifacts/text_artifact.md) based on the original query.

Rerank Drivers can also be used with a [RagEngine's Rerank Module](../engines/rag-engines.md#retrieval-stage-modules).

## Rerank Drivers

### Local

The [LocalRerankDriver](../../reference/griptape/drivers/rerank/local_rerank_driver.md) uses a simple relatedness calculation.

=== "Code"

    ```python
    --8<-- "docs/griptape-framework/drivers/src/local_rerank_driver.py"
    ```

=== "Logs"

    ```text
    --8<-- "docs/griptape-framework/drivers/logs/local_rerank_driver.txt"
    ```

### Cohere

The [CohereRerankDriver](../../reference/griptape/drivers/rerank/cohere_rerank_driver.md) uses [Cohere's Rerank](https://cohere.com/rerank) model.

=== "Code"

    ```python
    --8<-- "docs/griptape-framework/drivers/src/cohere_rerank_driver.py"
    ```

=== "Logs"

    ```text
    --8<-- "docs/griptape-framework/drivers/logs/cohere_rerank_driver.txt"
    ```

### Amazon Bedrock

!!! info

    This driver requires the `drivers-rerank-amazon-bedrock` [extra](../index.md#extras).

The [AmazonBedrockRerankDriver](../../reference/griptape/drivers/rerank/amazon_bedrock_rerank_driver.md) uses [Amazon Bedrock](https://aws.amazon.com/bedrock/)'s Rerank API.

=== "Code"

    ```python
    --8<-- "docs/griptape-framework/drivers/src/amazon_bedrock_rerank_driver.py"
    ```

### Nvidia NIM

The [NvidiaNimRerankDriver](../../reference/griptape/drivers/rerank/nvidia_nim_rerank_driver.md) uses the [Nvidia NIM Reranking API](https://docs.nvidia.com/nim/nemo-retriever/text-reranking/latest/index.html).

=== "Code"

    ```python
    --8<-- "docs/griptape-framework/drivers/src/nvidia_nim_rerank_driver.py"
    ```

### AssetFeed

The [AssetFeedRerankDriver](../../reference/griptape/drivers/rerank/assetfeed_rerank_driver.md) uses the [AssetFeed reranker](https://assetfeed.com/models/reranker?utm_source=griptape-ai-griptape&utm_medium=integration). It reads the API key from the `ASSETFEED_API_KEY` environment variable. A request takes up to 100 documents.

=== "Code"

    ```python
    --8<-- "docs/griptape-framework/drivers/src/assetfeed_rerank_driver.py"
    ```

### Voyage AI

!!! info

    This driver requires the `drivers-rerank-voyageai` [extra](../index.md#extras).

The [VoyageAiRerankDriver](../../reference/griptape/drivers/rerank/voyageai_rerank_driver.md) uses [Voyage AI's Rerank](https://docs.voyageai.com/docs/reranker) API.

=== "Code"

    ```python
    --8<-- "docs/griptape-framework/drivers/src/voyageai_rerank_driver.py"
    ```
