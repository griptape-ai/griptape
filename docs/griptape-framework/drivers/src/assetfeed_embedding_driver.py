from griptape.drivers.embedding.assetfeed import AssetFeedEmbeddingDriver

embedding_driver = AssetFeedEmbeddingDriver(dimensions=512)

document_embedding = embedding_driver.embed("New York City is in New York State.", vector_operation="upsert")
query_embedding = embedding_driver.embed("Where is NYC located?", vector_operation="query")

print(len(query_embedding))
