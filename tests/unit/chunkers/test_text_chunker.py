from itertools import pairwise

import pytest

from griptape.artifacts import TextArtifact
from griptape.chunkers import TextChunker
from griptape.chunkers.chunk_separator import ChunkSeparator
from griptape.common.reference import Reference
from griptape.tokenizers import BaseTokenizer, SimpleTokenizer
from tests.unit.chunkers.utils import gen_paragraph

MAX_TOKENS = 50


class ByteTokenizer(BaseTokenizer):
    def count_tokens(self, text: str) -> int:
        return len(text.encode("utf-8"))


class TestTextChunker:
    @pytest.fixture()
    def chunker(self):
        return TextChunker(max_tokens=MAX_TOKENS)

    def test_chunk_with_string(self, chunker):
        chunks = chunker.chunk(gen_paragraph(MAX_TOKENS * 2, chunker.tokenizer, " "))

        assert len(chunks) == 3

    def test_chunk_with_text_artifact(self, chunker):
        chunks = chunker.chunk(TextArtifact(gen_paragraph(MAX_TOKENS * 2, chunker.tokenizer, " ")))

        assert len(chunks) == 3

    def test_small_chunks(self, chunker):
        text = [
            gen_paragraph(MAX_TOKENS, chunker.tokenizer, "? "),
            "\n\n",
            gen_paragraph(MAX_TOKENS, chunker.tokenizer, ". "),
        ]
        chunks = chunker.chunk("".join(text))

        assert len(chunks) == 2

        for chunk in chunks:
            assert chunker.tokenizer.count_tokens(chunk.value) <= MAX_TOKENS

        assert chunks[0].value.startswith("foo-0?")
        assert chunks[1].value.startswith("foo-0.")

        assert chunks[0].value.endswith("? foo-11?")
        assert chunks[1].value.endswith(". foo-11.")

    def test_large_chunks(self, chunker):
        text = [
            gen_paragraph(MAX_TOKENS * 2, chunker.tokenizer, "! "),
            "\n\n",
            gen_paragraph(MAX_TOKENS, chunker.tokenizer, ". "),
        ]
        chunks = chunker.chunk("".join(text))

        assert len(chunks) == 4

        for chunk in chunks:
            assert chunker.tokenizer.count_tokens(chunk.value) <= MAX_TOKENS

        assert chunks[0].value.startswith("foo-0!")
        assert chunks[1].value.startswith("foo-7!")
        assert chunks[2].value.startswith("foo-13!")
        assert chunks[3].value.startswith("foo-0.")

        assert chunks[0].value.endswith("! foo-6!")
        assert chunks[1].value.endswith("! foo-12!")
        assert chunks[2].value.endswith("! foo-24!")
        assert chunks[3].value.endswith(". foo-11.")

    def test_contiguous_chunks(self, chunker):
        text = [gen_paragraph(MAX_TOKENS, chunker.tokenizer, ""), gen_paragraph(MAX_TOKENS, chunker.tokenizer, "")]
        chunks = chunker.chunk("".join(text))

        assert len(chunks) == 2

        for chunk in chunks:
            assert chunker.tokenizer.count_tokens(chunk.value) <= MAX_TOKENS

    def test_separators(self, chunker):
        text = [
            gen_paragraph(MAX_TOKENS * 2, chunker.tokenizer, "! "),
            "\n\n",
            gen_paragraph(MAX_TOKENS, chunker.tokenizer, ". "),
            "\n",
            gen_paragraph(MAX_TOKENS + 1, chunker.tokenizer, "? "),
            "\n\n",
            gen_paragraph(MAX_TOKENS + 1, chunker.tokenizer, " "),
        ]
        chunks = chunker.chunk("".join(text))

        assert len(chunks) == 8

        for chunk in chunks:
            assert chunker.tokenizer.count_tokens(chunk.value) <= MAX_TOKENS

        assert chunks[0].value.startswith("foo-0!")
        assert chunks[1].value.startswith("foo-7!")
        assert chunks[2].value.startswith("foo-13!")
        assert chunks[3].value.startswith("foo-0.")
        assert chunks[4].value.startswith("foo-0?")
        assert chunks[5].value.startswith("foo-7?")
        assert chunks[6].value.startswith("foo-0")
        assert chunks[7].value.startswith("foo-8")

        assert chunks[0].value.endswith("! foo-6!")
        assert chunks[1].value.endswith("! foo-12!")
        assert chunks[2].value.endswith("! foo-24!")
        assert chunks[3].value.endswith(". foo-11.")
        assert chunks[4].value.endswith("? foo-6?")
        assert chunks[5].value.endswith("? foo-12?")
        assert chunks[6].value.endswith(" foo-7")
        assert chunks[7].value.endswith(" foo-16")

    def test_chunk_with_max_tokens(self, chunker):
        with pytest.raises(ValueError):
            TextChunker(max_tokens=-1)

    def test_tiny_max_tokens(self, chunker):
        max_tokens = 11
        chunker.separators = [ChunkSeparator(".")]
        chunker.max_tokens = max_tokens
        text = "This is a paragraph of text. I'll count to three: one, two three."
        chunks = chunker.chunk(text)

        assert len(chunks) == 2
        for chunk in chunks:
            assert chunker.tokenizer.count_tokens(chunk.value) <= max_tokens
        assert chunks[-1].value.endswith("one, two three.")

    def test_artifact_reference(self, chunker):
        reference = Reference(authors=["jason"], title="pies I like")
        chunks = chunker.chunk(TextArtifact(gen_paragraph(MAX_TOKENS * 2, chunker.tokenizer, " "), reference=reference))

        for chunk in chunks:
            assert chunk.reference == reference

        chunks = chunker.chunk(gen_paragraph(MAX_TOKENS * 2, chunker.tokenizer, " "))

        for chunk in chunks:
            assert chunk.reference is None

    def test_midpoint_index_empty_subchunks(self, chunker):
        # This tests that a midpoint index is correctly found when there are some empty subchunks
        # Previously ["foo", '', "bar", 'baz'] would be token counted as 'foobarbaz' rather than 'foo  bar baz'
        #  when calculating the midpoint index.
        # https://github.com/griptape-ai/griptape/issues/1796
        chunker.max_tokens = 3

        assert len(chunker.chunk("foo bar baz")) == 1
        assert len(chunker.chunk("foo bar baz ")) == 2

        assert len(chunker.chunk("foo  bar baz")) == 2

    def test_overlapping_chunks(self):
        tokenizer = SimpleTokenizer(characters_per_token=1)
        chunker = TextChunker(max_tokens=4, tokenizer=tokenizer)
        chunker.overlap_tokens = 1
        reference = Reference(authors=["jason"], title="pies I like")
        text = TextArtifact("abcdefgh", reference=reference)

        chunks = chunker.chunk(text)

        assert [chunk.value for chunk in chunks] == ["abcd", "defg", "gh"]
        assert all(chunk.reference == reference for chunk in chunks)
        assert all(tokenizer.count_tokens(chunk.value) <= chunker.max_tokens for chunk in chunks)

    @pytest.mark.parametrize("text", ["", " a "])
    def test_overlap_returns_single_chunk_when_text_fits(self, text):
        chunker = TextChunker(max_tokens=4, overlap_tokens=1, tokenizer=SimpleTokenizer(characters_per_token=1))

        assert [chunk.value for chunk in chunker.chunk(text)] == [text]

    def test_overlap_preserves_whitespace(self):
        chunker = TextChunker(
            max_tokens=4, overlap_tokens=1, tokenizer=SimpleTokenizer(characters_per_token=1), separators=[]
        )
        text = " a  b\n\n c "

        chunks = [chunk.value for chunk in chunker.chunk(text)]

        assert all(previous[-1] == current[0] for previous, current in pairwise(chunks))
        assert chunks[0] + "".join(chunk[1:] for chunk in chunks[1:]) == text
        assert all(len(chunk) <= chunker.max_tokens for chunk in chunks)

    def test_overlap_yields_to_a_character_that_fills_the_chunk(self):
        chunker = TextChunker(max_tokens=3, overlap_tokens=1, tokenizer=ByteTokenizer(model="utf-8"))

        assert [chunk.value for chunk in chunker.chunk("a界b")] == ["a", "界", "b"]

    def test_overlap_raises_when_a_character_exceeds_the_chunk_budget(self):
        chunker = TextChunker(max_tokens=2, overlap_tokens=1, tokenizer=ByteTokenizer(model="utf-8"))

        with pytest.raises(ValueError, match="Text at character 1 cannot fit within max_tokens"):
            chunker.chunk("a界b")

        assert [chunk.value for chunk in chunker.chunk("abcd")] == ["ab", "bc", "cd"]

    def test_zero_overlap_matches_default(self):
        tokenizer = SimpleTokenizer(characters_per_token=1)
        default = TextChunker(max_tokens=4, tokenizer=tokenizer)
        explicit = TextChunker(max_tokens=4, overlap_tokens=0, tokenizer=tokenizer)
        text = "ab  cd ef"

        assert [chunk.value for chunk in explicit.chunk(text)] == [chunk.value for chunk in default.chunk(text)]

    @pytest.mark.parametrize("overlap", [-1, 4, 5])
    def test_invalid_overlap(self, overlap):
        with pytest.raises(ValueError, match="overlap_tokens"):
            TextChunker(max_tokens=4, overlap_tokens=overlap, tokenizer=SimpleTokenizer(characters_per_token=1))

    @pytest.mark.parametrize(("is_prefix", "first", "second"), [(True, "abc", "c::def"), (False, "abc::", "defgh")])
    def test_overlap_at_separator(self, is_prefix, first, second):
        chunker = TextChunker(
            tokenizer=SimpleTokenizer(characters_per_token=1),
            max_tokens=6,
            overlap_tokens=1,
            separators=[ChunkSeparator("::", is_prefix=is_prefix)],
        )

        chunks = [chunk.value for chunk in chunker.chunk("abc::defgh")]

        assert chunks[0] == first
        assert chunks[1] == second

    def test_overlap_skips_a_separator_that_would_exceed_the_chunk_budget(self):
        class MergingTokenizer(BaseTokenizer):
            def count_tokens(self, text: str) -> int:
                # Treat the four-character sequence as one token.
                return len(text.replace("abcx", "!"))

        tokenizer = MergingTokenizer(model="test")
        chunker = TextChunker(
            tokenizer=tokenizer, max_tokens=2, overlap_tokens=1, separators=[ChunkSeparator("x", is_prefix=True)]
        )

        chunks = [chunk.value for chunk in chunker.chunk("abcxyz")]

        assert chunks == ["abcxy", "yz"]
        assert all(tokenizer.count_tokens(chunk) <= chunker.max_tokens for chunk in chunks)

    @pytest.mark.parametrize("is_prefix", [False, True])
    def test_overlap_keeps_a_multicharacter_separator_together(self, is_prefix):
        chunker = TextChunker(
            tokenizer=SimpleTokenizer(characters_per_token=1),
            max_tokens=5,
            overlap_tokens=4,
            separators=[ChunkSeparator("###", is_prefix=is_prefix)],
        )

        chunks = [chunk.value for chunk in chunker.chunk("abcde###xyz")]

        assert any("###" in chunk for chunk in chunks)
        assert all("#" not in chunk or "###" in chunk for chunk in chunks)
