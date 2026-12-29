import pytest

from griptape.utils.huggingface import get_huggingface_revision

REVISION = "a" * 40


class TestGetHuggingFaceRevision:
    def test_returns_revision_for_remote_model(self):
        assert get_huggingface_revision("org/model", REVISION) == {"revision": REVISION}

    @pytest.mark.parametrize("revision", [None, "a" * 39, "a" * 41, "A" * 40, "a" * 39 + "g"])
    def test_rejects_unpinned_or_invalid_revision(self, revision):
        with pytest.raises(ValueError, match="40-character"):
            get_huggingface_revision("org/model", revision)

    def test_local_model_does_not_require_revision(self, tmp_path):
        model_path = tmp_path / "model"
        model_path.mkdir()

        assert get_huggingface_revision(str(model_path), None) == {}
