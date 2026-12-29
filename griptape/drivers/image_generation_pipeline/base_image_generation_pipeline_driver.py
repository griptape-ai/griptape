from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

from attrs import define, field

from griptape.utils.huggingface import get_huggingface_revision

if TYPE_CHECKING:
    from PIL.Image import Image


@define
class BaseDiffusionImageGenerationPipelineDriver(ABC):
    """Base class for diffusion pipeline drivers.

    Remote Hugging Face models must provide an immutable 40-character commit SHA
    through ``revision``. Local model paths do not require a revision.
    """

    revision: str | None = field(default=None, kw_only=True, metadata={"serializable": True})

    def _get_huggingface_revision(self, model: str) -> dict[str, str]:
        return get_huggingface_revision(model, self.revision)

    @abstractmethod
    def prepare_pipeline(self, model: str, device: str | None) -> Any:
        pass

    @abstractmethod
    def make_image_param(self, image: Image | None) -> dict[str, Image] | None:
        pass

    @abstractmethod
    def make_additional_params(self, negative_prompts: list[str] | None, device: str | None) -> dict:
        pass

    @property
    @abstractmethod
    def output_image_dimensions(self) -> tuple[int, int]:
        pass
