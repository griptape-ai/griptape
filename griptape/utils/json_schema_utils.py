from __future__ import annotations

from copy import deepcopy
from typing import Any


def build_strict_schema(json_schema: dict, schema_id: str) -> dict:
    """Performs a series of post-processing steps to ensure a JSON schema is compatible with LLMs.

    1. Adds the `$id` and `$schema` keys.
    2. Sets `additionalProperties` to `False` for objects without this key.
    3. Resolves `$ref`s and removes `$defs`.

    Args:
        json_schema: The JSON schema to ensure is strict.
        schema_id: The ID of the schema.

    Returns: The strict JSON schema.
    """
    from griptape.utils.dict_utils import add_key_in_dict_recursively

    json_schema.setdefault("$id", schema_id)
    json_schema.setdefault("$schema", "http://json-schema.org/draft-07/schema#")
    json_schema = add_key_in_dict_recursively(
        json_schema,
        key="additionalProperties",
        value=False,
        criteria=lambda d: d.get("type") == "object" and "additionalProperties" not in d,
    )
    json_schema = resolve_refs(json_schema)
    defs = json_schema.pop("$defs", {})
    # A recursive model keeps its `$ref`s, so keep the definitions they point to.
    referenced_defs = _find_referenced_defs(json_schema, defs)
    if referenced_defs:
        json_schema["$defs"] = {name: definition for name, definition in defs.items() if name in referenced_defs}

    return json_schema


def resolve_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Recursively resolve all local $refs in the given JSON Schema using $defs as the source.

    Required since pydantic does not support nested schemas without $refs. https://github.com/pydantic/pydantic/issues/889

    A definition that refers to itself, directly or through other definitions, can't be inlined into itself.
    Those references are kept, and each definition in `$defs` is resolved the same way.

    Args:
         schema: A JSON Schema as a dictionary, which may contain "$refs" and "$defs".
    Returns:  A new dictionary with all local $refs resolved against $defs.
    """
    defs = schema.get("$defs", {})
    # Work on a deep copy so we don't mutate the original schema.
    schema_copy = deepcopy(schema)

    def _resolve(node: Any, resolving: frozenset[str]) -> Any:
        """Recursively walk through the node, resolving any local $refs to the corresponding definitions in 'defs'.

        `resolving` holds the definitions being inlined around this node.
        """
        if isinstance(node, dict):
            # If this node is a reference to something in #/$defs/...
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                def_name = ref.replace("#/$defs/", "")
                if def_name in defs:
                    # Inlining a definition inside itself would never end, so keep the reference.
                    if def_name in resolving:
                        return node
                    # Replace the entire node with the referenced definition.
                    return _resolve(deepcopy(defs[def_name]), resolving | {def_name})
                raise KeyError(f"Definition '{def_name}' not found in $defs.")

            # If not a ref, or doesn't start with #/$defs/, just walk deeper.
            return {key: _resolve(value, resolving) for key, value in node.items()}

        if isinstance(node, list):
            # Recurse into each item of the list
            return [_resolve(item, resolving) for item in node]

        # For scalars (str, int, bool, None, etc.), return them as-is.
        return node

    resolving: frozenset[str] = frozenset()
    root_ref = schema_copy.get("$ref")
    if isinstance(root_ref, str) and root_ref.startswith("#/$defs/") and root_ref.replace("#/$defs/", "") in defs:
        # pydantic makes the schema of a recursive model a $ref to its own definition.
        # Merge that definition into the root so the root keeps its other keys, such as $defs.
        def_name = schema_copy.pop("$ref").replace("#/$defs/", "")
        schema_copy = {**deepcopy(defs[def_name]), **schema_copy}
        resolving = frozenset({def_name})

    resolved = _resolve(schema_copy, resolving)
    if "$defs" in resolved:
        resolved["$defs"] = {
            name: _resolve(deepcopy(definition), frozenset({name})) for name, definition in defs.items()
        }

    return resolved


def _find_referenced_defs(schema: Any, defs: dict[str, Any]) -> set[str]:
    """Return the names of the definitions in `defs` that `schema` refers to, directly or through other definitions."""
    referenced: set[str] = set()
    pending = [schema]
    while pending:
        node = pending.pop()
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                def_name = ref.replace("#/$defs/", "")
                if def_name in defs and def_name not in referenced:
                    referenced.add(def_name)
                    pending.append(defs[def_name])
            pending.extend(node.values())
        elif isinstance(node, list):
            pending.extend(node)

    return referenced
