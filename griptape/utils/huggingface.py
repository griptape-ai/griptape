from __future__ import annotations

import os
import re

_HUGGINGFACE_REVISION_PATTERN = re.compile(r"[0-9a-f]{40}")


def get_huggingface_revision(model: str, revision: str | None) -> dict[str, str]:
    """Return revision parameters for a local or Hugging Face model load.

    Remote model loads must use an immutable 40-character commit SHA. Local paths
    are already resolved by the caller and do not need a Hub revision.
    """
    if os.path.exists(model):
        return {}

    if revision is None:
        raise ValueError(
            "A 40-character Hugging Face commit SHA must be provided in `revision` "
            "when loading a remote model."
        )

    if _HUGGINGFACE_REVISION_PATTERN.fullmatch(revision) is None:
        raise ValueError("`revision` must be a 40-character lowercase hexadecimal Hugging Face commit SHA.")

    return {"revision": revision}
