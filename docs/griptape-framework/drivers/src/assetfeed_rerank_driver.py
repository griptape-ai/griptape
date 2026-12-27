from griptape.artifacts import TextArtifact
from griptape.drivers.rerank.assetfeed import AssetFeedRerankDriver

rerank_driver = AssetFeedRerankDriver(top_n=2)

artifacts = rerank_driver.run(
    "Where is NYC located?",
    [
        TextArtifact("NYC Media"),
        TextArtifact("New York City Police Department"),
        TextArtifact("New York City"),
        TextArtifact("New York City Subway"),
    ],
)
for artifact in artifacts:
    print(artifact.value)
