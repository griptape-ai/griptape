from __future__ import annotations

from io import BytesIO

from attrs import define, field

from griptape.artifacts import ImageArtifact, ListArtifact, TextArtifact
from griptape.loaders.base_file_loader import BaseFileLoader
from griptape.loaders.image_loader import ImageLoader
from griptape.utils import import_optional_dependency


@define
class PdfLoader(BaseFileLoader[ListArtifact[TextArtifact | ImageArtifact]]):
    """Loads text and optionally embedded images in page order.

    Attributes:
        include_images: Append each page's embedded images after its text.
    """

    include_images: bool = field(default=False, kw_only=True)

    def try_parse(
        self,
        data: bytes,
        *,
        password: str | None = None,
    ) -> ListArtifact[TextArtifact | ImageArtifact]:
        pypdf = import_optional_dependency("pypdf")
        reader = pypdf.PdfReader(BytesIO(data), strict=True, password=password)
        image_loader = ImageLoader() if self.include_images else None
        artifacts: list[TextArtifact | ImageArtifact] = []
        for page in reader.pages:
            artifacts.append(TextArtifact(page.extract_text()))
            if image_loader is not None:
                artifacts.extend(image_loader.parse(image.data) for image in page.images)

        return ListArtifact(artifacts)
