---
search:
  boost: 2
---

## Overview

Chunkers are used to split arbitrarily long text into chunks of certain token length.
Each chunker has a tokenizer, a max token count, and a list of default separators used to split up text into [TextArtifact](../../reference/griptape/artifacts/text_artifact.md)s.
Different types of chunkers provide lists of separators for specific text shapes:

- [TextChunker](../../reference/griptape/chunkers/text_chunker.md): works on most texts.
- [PdfChunker](../../reference/griptape/chunkers/pdf_chunker.md): works on text from PDF docs.
- [MarkdownChunker](../../reference/griptape/chunkers/markdown_chunker.md) works on markdown text.

Here is how to use a chunker:

```python
--8<-- "docs/griptape-framework/data/src/chunkers_1.py"
```

The most common use of a Chunker is to split up a long text into smaller chunks for inserting into a Vector Database when doing Retrieval Augmented Generation (RAG).

Set `overlap_tokens` to a positive integer smaller than `max_tokens` to include context from the end of one chunk at the start of the next.
For example, `TextChunker(max_tokens=256, overlap_tokens=32)` produces chunks of at most 256 tokens, including up to 32 tokens from the preceding chunk.
Overlapping chunks preserve the original whitespace. The overlap can be shorter to keep a separator together or make room for the next character.
Choose a budget large enough for a single character in your tokenizer. A character can take more than one token.
The default is zero, which uses the usual recursive splitting strategy.

See [RagEngine](../../griptape-framework/engines/rag-engines.md) for more information on how to use Chunkers in RAG pipelines.
