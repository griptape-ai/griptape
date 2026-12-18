from io import BytesIO

import pytest
from PIL import Image

from griptape.artifacts import ImageArtifact, TextArtifact
from griptape.loaders import PdfLoader


class TestPdfLoader:
    @pytest.fixture()
    def loader(self):
        return PdfLoader()

    @pytest.fixture(params=["path_from_resource_path"])
    def create_source(self, request):
        return request.getfixturevalue(request.param)

    def test_load(self, loader, create_source):
        source = create_source("bitcoin.pdf")

        artifact = loader.load(source)

        assert len(artifact) == 9
        assert artifact[0].value.startswith("Bitcoin: A Peer-to-Peer")
        assert artifact[-1].value.endswith('its applications," 1957.\n9')

    def test_load_collection(self, loader, create_source):
        resource_paths = ["bitcoin.pdf", "bitcoin-2.pdf"]
        sources = [create_source(resource_path) for resource_path in resource_paths]

        collection = loader.load_collection(sources)

        keys = {loader.to_key(source) for source in sources}

        assert collection.keys() == keys

        for key in keys:
            artifact = collection[key]
            assert len(artifact) == 9
            assert artifact[0].value.startswith("Bitcoin: A Peer-to-Peer")
            assert artifact[-1].value.endswith('its applications," 1957.\n9')

    def test_include_images(self):
        pdf = BytesIO()
        first = Image.new("L", (3, 2), 32)
        second = Image.new("L", (2, 4), 96)
        first.save(pdf, format="PDF", save_all=True, append_images=[second])
        data = pdf.getvalue()

        text_only = PdfLoader().parse(data)
        assert [artifact.value for artifact in text_only] == ["", ""]

        artifacts = PdfLoader(include_images=True).parse(data)
        assert [type(artifact) for artifact in artifacts] == [TextArtifact, ImageArtifact, TextArtifact, ImageArtifact]
        for artifact, expected in ((artifacts[1], first), (artifacts[3], second)):
            assert isinstance(artifact, ImageArtifact)
            assert artifact.format == "jpeg"
            assert (artifact.width, artifact.height) == expected.size
            with Image.open(BytesIO(artifact.value)) as image:
                assert image.tobytes() == expected.tobytes()
