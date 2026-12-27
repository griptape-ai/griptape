from __future__ import annotations

import re
from abc import ABC
from bisect import bisect_left
from typing import TYPE_CHECKING

from attrs import Attribute, Factory, define, field

from griptape.artifacts import ListArtifact, TextArtifact
from griptape.chunkers import ChunkSeparator
from griptape.tokenizers import BaseTokenizer, OpenAiTokenizer

if TYPE_CHECKING:
    from collections.abc import Callable


@define
class BaseChunker(ABC):
    DEFAULT_SEPARATORS = [ChunkSeparator(" ")]

    separators: list[ChunkSeparator] = field(
        default=Factory(lambda self: self.DEFAULT_SEPARATORS, takes_self=True),
        kw_only=True,
    )
    tokenizer: BaseTokenizer = field(
        default=Factory(lambda: OpenAiTokenizer(model=OpenAiTokenizer.DEFAULT_OPENAI_GPT_3_CHAT_MODEL)),
        kw_only=True,
    )
    max_tokens: int = field(
        default=Factory(lambda self: self.tokenizer.max_input_tokens, takes_self=True),
        kw_only=True,
    )
    overlap_tokens: int = field(default=0, kw_only=True)

    @max_tokens.validator  # pyright: ignore[reportAttributeAccessIssue]
    def validate_max_tokens(self, _: Attribute, max_tokens: int) -> None:
        if max_tokens < 0:
            raise ValueError("max_tokens must be 0 or greater.")
        if self.overlap_tokens > 0 and self.overlap_tokens >= max_tokens:
            raise ValueError("overlap_tokens must be smaller than max_tokens.")

    @overlap_tokens.validator  # pyright: ignore[reportAttributeAccessIssue]
    def validate_overlap_tokens(self, _: Attribute, overlap_tokens: int) -> None:
        if overlap_tokens < 0 or (overlap_tokens > 0 and overlap_tokens >= self.max_tokens):
            raise ValueError("overlap_tokens must be nonnegative and, when enabled, smaller than max_tokens.")

    def chunk(self, text: TextArtifact | ListArtifact | str) -> list[TextArtifact]:
        text_to_chunk = text if isinstance(text, str) else text.to_text()
        reference = None if isinstance(text, str) else text.reference

        chunks = (
            self._chunk_with_overlap(text_to_chunk) if self.overlap_tokens else self._chunk_recursively(text_to_chunk)
        )
        return [TextArtifact(c, reference=reference) for c in chunks]

    def _chunk_with_overlap(self, text: str) -> list[str]:
        count = self.tokenizer.count_tokens
        if count(text) <= self.max_tokens:
            return [text]

        align = self._separator_alignment(text)
        chunks = []
        start = end = 0

        def extension_fits(length: int) -> bool:
            return count(text[start : align(end + length)]) <= self.max_tokens

        def overlap_fits(length: int) -> bool:
            left = align(end - length)
            # The next window must fit both the retained suffix and one new character or whole separator.
            return (
                count(text[left:end]) <= self.overlap_tokens and count(text[left : align(end + 1)]) <= self.max_tokens
            )

        while end < len(text):
            extension = self._fitting_length(len(text) - end, self.max_tokens, extension_fits)
            if not extension:
                raise ValueError(f"Text at character {end} cannot fit within max_tokens.")
            limit = align(end + extension)
            if limit < len(text):
                limit = self._separator_end(text, start, end, limit, align)
            end = limit
            chunks.append(text[start:end])
            if end < len(text):
                overlap = self._fitting_length(end - start, self.overlap_tokens, overlap_fits)
                start = align(end - overlap)
        return chunks

    def _separator_alignment(self, text: str) -> Callable[[int], int]:
        # Only separators that fit on their own can be kept intact. Match longer literals first (e.g. Markdown headings).
        values = {s.value for s in self.separators if len(s.value) > 1}
        protected = [value for value in values if self.tokenizer.count_tokens(value) <= self.max_tokens]
        pattern = "|".join(map(re.escape, sorted(protected, key=len, reverse=True)))
        spans = [match.span() for match in re.finditer(pattern, text)] if protected else []

        def align(offset: int) -> int:
            # Starting exactly at a separator is valid; only advance offsets strictly inside it.
            previous = bisect_left(spans, (offset, offset)) - 1
            return max(offset, spans[previous][1]) if previous >= 0 else offset

        return align

    def _separator_end(self, text: str, start: int, end: int, limit: int, align: Callable[[int], int]) -> int:
        for separator in self.separators:
            value = separator.value
            if not value:
                continue
            stop = limit + len(value) if separator.is_prefix else limit
            position = text.rfind(value, end, stop)
            if position == -1:
                continue
            boundary = position if separator.is_prefix else position + len(value)
            if boundary <= end or boundary != align(boundary):
                continue
            if self.tokenizer.count_tokens(text[start:boundary]) <= self.max_tokens:
                return boundary
        return limit

    @staticmethod
    def _fitting_length(available: int, estimate: int, fits: Callable[[int], bool]) -> int:
        # Only return a tested length. Token counts need not increase at every character.
        low, high = 0, min(available, estimate)
        while fits(high):
            low = high
            if high == available:
                return high
            high = min(available, high * 2)
        while high - low > 1:
            middle = (low + high) // 2
            if fits(middle):
                low = middle
            else:
                high = middle
        return low

    def _chunk_recursively(self, chunk: str, current_separator: ChunkSeparator | None = None) -> list[str]:
        token_count = self.tokenizer.count_tokens(chunk)
        half_token_count = token_count // 2

        if token_count <= self.max_tokens:
            return [chunk]
        # If a separator is provided, only use separators after it.
        separators = (
            self.separators[self.separators.index(current_separator) :] if current_separator else self.separators
        )

        # Loop through available separators to find the best split.
        for separator in separators:
            # Split the chunk into subchunks using the current separator.
            subchunks = chunk.strip().split(separator.value)

            # We should not operate on the filtered, non-empty subchunks because the joins will be incorrect.
            # However, we only want to process chunks that have multiple non-empty subchunks.
            # Therefore, we use the non-empty subchunks to decide if we should proceed, but we operate on the original subchunks.
            non_empty_subchunks = list(filter(None, subchunks))

            if len(non_empty_subchunks) > 1:
                # Find what combination of subchunks results in the most balanced split of the chunk.
                midpoint_index = self.__find_midpoint_index(separator, subchunks, half_token_count)

                # Create the two subchunks based on the best separator.
                first_subchunk, second_subchunk = self.__get_subchunks(separator, subchunks, midpoint_index)

                # Continue recursively chunking the subchunks.
                first_subchunk_rec = self._chunk_recursively(first_subchunk.strip(), separator)
                second_subchunk_rec = self._chunk_recursively(second_subchunk.strip(), separator)

                # Return the concatenated results of the subchunks if both are non-empty.
                if first_subchunk_rec and second_subchunk_rec:
                    return first_subchunk_rec + second_subchunk_rec
                # If only one subchunk is non-empty, return it.
                if first_subchunk_rec:
                    return first_subchunk_rec
                if second_subchunk_rec:
                    return second_subchunk_rec
                return []
        # If none of the separators result in a balanced split, split the chunk in half.
        midpoint = len(chunk) // 2
        return self._chunk_recursively(chunk[:midpoint]) + self._chunk_recursively(chunk[midpoint:])

    def __get_subchunks(self, separator: ChunkSeparator, subchunks: list[str], balance_index: int) -> tuple[str, str]:
        # Create the two subchunks based on the best separator
        if separator.is_prefix:
            first_subchunk = separator.value.join(subchunks[: balance_index + 1])
            # We need to manually prepend the separator since join doesn't add it to the first element.
            second_subchunk = separator.value + separator.value.join(subchunks[balance_index + 1 :])
        else:
            # We need to manually append the separator since join doesn't add it to the last element.
            first_subchunk = separator.value.join(subchunks[: balance_index + 1]) + separator.value
            second_subchunk = separator.value.join(subchunks[balance_index + 1 :])

        return first_subchunk, second_subchunk

    def __find_midpoint_index(self, separator: ChunkSeparator, subchunks: list[str], half_token_count: int) -> int:
        midpoint_index = -1
        best_midpoint_distance = float("inf")

        for index, _ in enumerate(subchunks):
            subchunk_tokens_count = self.tokenizer.count_tokens(separator.value.join(subchunks[: index + 1]))

            midpoint_distance = abs(subchunk_tokens_count - half_token_count)
            if midpoint_distance < best_midpoint_distance:
                midpoint_index = index
                best_midpoint_distance = midpoint_distance

        return midpoint_index
