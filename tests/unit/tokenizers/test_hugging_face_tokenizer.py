from os import environ

environ["TRANSFORMERS_VERBOSITY"] = "error"

import pytest

from griptape.tokenizers import HuggingFaceTokenizer

REVISION = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"


class TestHuggingFaceTokenizer:
    @pytest.fixture(autouse=True)
    def mock_tokenizer(self, mocker):
        from_pretrained = tokenizer = mocker.patch("transformers.AutoTokenizer").from_pretrained
        from_pretrained.return_value.apply_chat_template.return_value = [1, 2, 3]
        from_pretrained.return_value.decode.return_value = "foo\n\nUser: bar"
        from_pretrained.return_value.encode.return_value = [1, 2, 3]

        return tokenizer

    @pytest.fixture()
    def tokenizer(self):
        return HuggingFaceTokenizer(
            model="foo", revision=REVISION, max_input_tokens=1024, max_output_tokens=1024
        )

    def test_revision_is_forwarded(self, mock_tokenizer):
        HuggingFaceTokenizer(model="foo", revision=REVISION)
        mock_tokenizer.assert_called_once_with("foo", revision=REVISION)

    def test_requires_revision_for_remote_models(self, mocker):
        mocker.patch("os.path.exists", return_value=False)
        with pytest.raises(ValueError, match="40-character"):
            HuggingFaceTokenizer(model="foo")

    def test_local_model_does_not_require_revision(self, mock_tokenizer, tmp_path):
        model_path = tmp_path / "model"
        model_path.mkdir()

        HuggingFaceTokenizer(model=str(model_path))

        mock_tokenizer.assert_called_once_with(str(model_path))

    def test_rejects_invalid_revision(self, mocker):
        mocker.patch("os.path.exists", return_value=False)
        with pytest.raises(ValueError, match="40-character"):
            HuggingFaceTokenizer(model="foo", revision="not-a-sha")

    def test_token_count(self, tokenizer):
        assert tokenizer.count_tokens("foo bar huzzah") == 3

    def test_input_tokens_left(self, tokenizer):
        assert tokenizer.count_input_tokens_left("foo bar huzzah") == 1021

    def test_output_tokens_left(self, tokenizer):
        assert tokenizer.count_output_tokens_left("foo bar huzzah") == 1021
