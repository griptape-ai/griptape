from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlparse

from attrs import define, field
from typing_extensions import override

from griptape.common import PromptStack
from griptape.drivers.prompt.openai import OpenAiChatPromptDriver
from griptape.utils import import_optional_dependency
from griptape.utils.decorators import lazy_property

if TYPE_CHECKING:
    import openai
    from openai.types.chat.chat_completion import ChatCompletion

    from griptape.common import PromptStack
    from griptape.common.prompt_stack.messages.message import Message


@define
class PerplexityPromptDriver(OpenAiChatPromptDriver):
    base_url: str = field(default="https://api.perplexity.ai", kw_only=True, metadata={"serializable": True})
    structured_output_strategy: str = field(default="native", kw_only=True, metadata={"serializable": True})

    @lazy_property()
    @override
    def client(self) -> openai.OpenAI:
        openai = import_optional_dependency("openai")
        default_headers = (
            {"X-Pplx-Integration": "griptape"}
            if (urlparse(self.base_url).hostname or "").lower() == "api.perplexity.ai"
            else None
        )
        return openai.OpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            organization=self.organization,
            default_headers=default_headers,
        )

    @override
    def _to_message(self, result: ChatCompletion) -> Message:
        message = super()._to_message(result)

        message.content[0].artifact.meta["citations"] = getattr(result, "citations", [])

        return message

    def _base_params(self, prompt_stack: PromptStack) -> dict:
        params = super()._base_params(prompt_stack)

        if "stop" in params:
            del params["stop"]

        return params
