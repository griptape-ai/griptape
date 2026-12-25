import pytest

from griptape.utils import anthropic_utils


class TestAnthropicUtils:
    @pytest.mark.parametrize(
        ("model", "expected"),
        [
            # Older families and versions predating the deprecation still accept sampling params.
            ("claude-3-haiku", True),
            ("claude-3-opus", True),
            ("claude-sonnet-4-5", True),
            ("claude-haiku-4-5", True),
            ("claude-opus-4-5", True),
            ("claude-opus-4-6", True),
            # A missing minor is treated as .0: dated pre-4.6 snapshots (family-major-date, e.g. Opus
            # 4.0) and the .0 alias must not have the date read as the minor.
            ("claude-opus-4-20250514", True),
            ("claude-opus-4-0", True),
            ("claude-opus-4-1-20250805", True),
            ("claude-sonnet-4-20250514", True),
            # Families with no deprecating version still accept the params at any version.
            ("claude-example-5", True),
            # Sonnet 5 and later have the params deprecated; earlier Sonnets do not.
            ("claude-sonnet-4-6", True),
            ("claude-sonnet-5", False),
            ("claude-sonnet-5-0", False),
            ("claude-sonnet-5-20260101", False),
            ("claude-sonnet-6", False),
            # Opus 4.7 and every later Opus release have the params deprecated.
            ("claude-opus-4-7", False),
            ("claude-opus-4-7-20251101", False),
            ("claude-opus-4-8", False),
            ("claude-opus-4-8-20260101", False),
            ("claude-opus-4-10", False),
            ("claude-opus-5-0", False),
            # A future major-only Opus id (no minor) is still covered without a code change.
            ("claude-opus-5", False),
            # Haiku 5.5 and later have the params deprecated; Haiku 4.5 does not.
            ("claude-haiku-5-5", False),
            ("us.anthropic.claude-haiku-5-5", False),
            ("claude-haiku-6", False),
            # Bedrock aliases, provider prefixes, inference-profile IDs, and ARNs embed the version.
            ("anthropic.claude-sonnet-4-5-20250929-v1:0", True),
            ("anthropic.claude-opus-4-20250514-v1:0", True),
            ("us.anthropic.claude-opus-4-20250514-v1:0", True),
            ("anthropic.claude-opus-4-7-20251101-v1:0", False),
            ("us.anthropic.claude-opus-4-8-20260101-v1:0", False),
            ("global.anthropic.claude-opus-4-8-20260101-v1:0", False),
            (
                "arn:aws:bedrock:us-east-1:123456789012:inference-profile/us.anthropic.claude-opus-4-8-20260101-v1:0",
                False,
            ),
            # Claude 5 on Bedrock is served from global inference profiles, so those ids must be
            # recognised too. The regional and dated Sonnet 4.x ids alongside them stay supported.
            ("global.anthropic.claude-sonnet-5-20260101-v1:0", False),
            ("global.anthropic.claude-opus-5-20260101-v1:0", False),
            ("us.anthropic.claude-sonnet-5-20260101-v1:0", False),
            ("us.anthropic.claude-sonnet-4-6", True),
            ("us.anthropic.claude-fable-5", False),
            ("us.anthropic.claude-fable-5-1", False),
            ("us.anthropic.claude-haiku-4-5-20251001-v1:0", True),
            # Identifiers without a parseable Claude version are treated as supporting the params.
            ("ai21.j2", True),
            ("anthropic.claude-3-haiku-20240307-v1:0", True),
            ("gpt-4.1", True),
            ("foo", True),
        ],
    )
    def test_supports_sampling_params(self, model, expected):
        assert anthropic_utils.supports_sampling_params(model) == expected

    @pytest.mark.parametrize(
        ("model", "expected"),
        [
            ("claude-opus-5-5", False),
            ("claude-sonnet-5-5", False),
            ("claude-fable-5-1", False),
            ("claude-mythos-5-1", False),
            ("us.anthropic.claude-opus-5-5", False),
            ("global.anthropic.claude-opus-5-5", False),
            ("claude-opus-5-6", False),
            ("claude-opus-6", False),
            ("us.anthropic.claude-sonnet-5-5", False),
            ("claude-opus-5", True),
            ("us.anthropic.claude-opus-5", True),
            ("claude-opus-4-8", True),
            ("claude-sonnet-5", True),
            ("claude-fable-5", True),
            ("claude-mythos-5", True),
            ("us.anthropic.claude-haiku-4-5-20251001-v1:0", True),
            ("ai21.j2", True),
            ("foo", True),
        ],
    )
    def test_supports_forced_tool_choice(self, model, expected):
        assert anthropic_utils.supports_forced_tool_choice(model) == expected

    @pytest.mark.parametrize(
        ("headers", "expected"),
        [
            ({"anthropic-version": "2023-06-01"}, True),
            ({"anthropic-version": "2026-10-21"}, False),
            ({"anthropic-version": "2027-01-01"}, False),
            ({}, True),
        ],
    )
    def test_api_version_accepts_sampling_params(self, mocker, headers, expected):
        client = mocker.Mock(default_headers=headers)

        assert anthropic_utils.api_version_accepts_sampling_params(client) == expected

    def test_api_version_accepts_sampling_params_with_real_client(self):
        anthropic = pytest.importorskip("anthropic")
        client = anthropic.Anthropic(api_key="api-key")

        # anthropic>=2.0 sends API version 2026-10-21 by default.
        expected = int(anthropic.__version__.split(".")[0]) < 2
        assert anthropic_utils.api_version_accepts_sampling_params(client) == expected
        overridden = anthropic.Anthropic(api_key="api-key", default_headers={"anthropic-version": "2023-06-01"})
        assert anthropic_utils.api_version_accepts_sampling_params(overridden)
