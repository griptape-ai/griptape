import os

from griptape.drivers.prompt.huggingface_hub import HuggingFaceHubPromptDriver
from griptape.structures import Agent
from griptape.tokenizers import HuggingFaceTokenizer

agent = Agent(
    prompt_driver=HuggingFaceHubPromptDriver(
        model="http://127.0.0.1:8080",
        api_token=os.environ["HUGGINGFACE_HUB_ACCESS_TOKEN"],
        tokenizer=HuggingFaceTokenizer(
            model="HuggingFaceH4/zephyr-7b-beta",
            revision=os.environ["HUGGINGFACE_MODEL_REVISION"],
        ),
    ),
)

agent.run("Write the code for a snake game.")
