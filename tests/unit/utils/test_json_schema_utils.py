from __future__ import annotations

import re
from contextlib import nullcontext

import pytest
from pydantic import BaseModel

from griptape.utils.json_schema_utils import build_strict_schema, resolve_refs


class TreeNode(BaseModel):
    name: str
    children: list[TreeNode]


class Tree(BaseModel):
    root: TreeNode


class Question(BaseModel):
    answer: Answer | None


class Answer(BaseModel):
    follow_up: Question | None


STRICT_TREE_NODE = {
    "additionalProperties": False,
    "properties": {
        "name": {"title": "Name", "type": "string"},
        "children": {"items": {"$ref": "#/$defs/TreeNode"}, "title": "Children", "type": "array"},
    },
    "required": ["name", "children"],
    "title": "TreeNode",
    "type": "object",
}


def find_refs(node) -> set[str]:
    if isinstance(node, dict):
        refs = {node["$ref"]} if "$ref" in node else set()
        return refs.union(*(find_refs(value) for value in node.values()))
    if isinstance(node, list):
        return set().union(*(find_refs(item) for item in node))
    return set()


class TestJsonSchemaUtils:
    @pytest.mark.parametrize(
        ("output_json_schema", "expected_json_schema", "expected_exception"),
        [
            (
                {
                    "$defs": {
                        "NestedOutputSchema": {"properties": {}, "title": "NestedOutputSchema", "type": "object"}
                    },
                    "properties": {"foo": {"$ref": "#/$defs/NestedOutputSchema"}},
                    "required": ["foo"],
                    "title": "OutputSchema",
                    "type": "object",
                },
                {
                    "$id": "OutputSchema",
                    "$schema": "http://json-schema.org/draft-07/schema#",
                    "additionalProperties": False,
                    "properties": {
                        "foo": {
                            "additionalProperties": False,
                            "properties": {},
                            "title": "NestedOutputSchema",
                            "type": "object",
                        },
                    },
                    "required": ["foo"],
                    "title": "OutputSchema",
                    "type": "object",
                },
                nullcontext(),
            ),
            (
                {
                    "properties": {
                        "foo": {
                            "additionalProperties": False,
                            "properties": {},
                            "title": "NestedOutputSchema",
                            "type": "object",
                        }
                    },
                    "required": ["foo"],
                    "title": "OutputSchema",
                    "type": "object",
                },
                {
                    "$id": "OutputSchema",
                    "$schema": "http://json-schema.org/draft-07/schema#",
                    "additionalProperties": False,
                    "properties": {
                        "foo": {
                            "additionalProperties": False,
                            "properties": {},
                            "title": "NestedOutputSchema",
                            "type": "object",
                        },
                    },
                    "required": ["foo"],
                    "title": "OutputSchema",
                    "type": "object",
                },
                nullcontext(),
            ),
        ],
    )
    def test_build_strict_schema(self, output_json_schema, expected_json_schema, expected_exception):
        with expected_exception:
            strict_json_schema = build_strict_schema(output_json_schema, "OutputSchema")
            assert strict_json_schema == expected_json_schema

    @pytest.mark.parametrize(
        ("output_json_schema", "expected_json_schema", "expected_exception"),
        [
            (
                {
                    "$defs": {
                        "NestedOutputSchema": {"properties": {}, "title": "NestedOutputSchema", "type": "object"}
                    },
                    "properties": {"foo": {"$ref": "#/$defs/NestedOutputSchema"}},
                    "required": ["foo"],
                    "title": "OutputSchema",
                    "type": "object",
                },
                {
                    "$defs": {
                        "NestedOutputSchema": {"properties": {}, "title": "NestedOutputSchema", "type": "object"}
                    },
                    "properties": {
                        "foo": {
                            "properties": {},
                            "title": "NestedOutputSchema",
                            "type": "object",
                        },
                    },
                    "required": ["foo"],
                    "title": "OutputSchema",
                    "type": "object",
                },
                nullcontext(),
            ),
            (
                {
                    "$defs": {},
                    "properties": {"foo": {"$ref": "#/$defs/NestedOutputSchema"}},
                    "required": ["foo"],
                    "title": "OutputSchema",
                    "type": "object",
                },
                None,
                pytest.raises(KeyError, match=re.escape("Definition 'NestedOutputSchema' not found in $defs.")),
            ),
        ],
    )
    def test_resolve_refs(self, output_json_schema, expected_json_schema, expected_exception):
        with expected_exception:
            strict_json_schema = resolve_refs(output_json_schema)
            assert strict_json_schema == expected_json_schema

    def test_build_strict_schema_with_recursive_field(self):
        strict_json_schema = build_strict_schema(Tree.model_json_schema(), "OutputSchema")

        assert strict_json_schema == {
            "$id": "OutputSchema",
            "$schema": "http://json-schema.org/draft-07/schema#",
            "$defs": {"TreeNode": STRICT_TREE_NODE},
            "additionalProperties": False,
            "properties": {"root": STRICT_TREE_NODE},
            "required": ["root"],
            "title": "Tree",
            "type": "object",
        }

    def test_build_strict_schema_with_recursive_model(self):
        strict_json_schema = build_strict_schema(TreeNode.model_json_schema(), "OutputSchema")

        assert strict_json_schema == {
            "$id": "OutputSchema",
            "$schema": "http://json-schema.org/draft-07/schema#",
            "$defs": {"TreeNode": STRICT_TREE_NODE},
            **STRICT_TREE_NODE,
        }

    def test_build_strict_schema_with_mutually_recursive_models(self):
        strict_json_schema = build_strict_schema(Question.model_json_schema(), "OutputSchema")

        assert strict_json_schema["$id"] == "OutputSchema"
        assert strict_json_schema["title"] == "Question"
        assert set(strict_json_schema["$defs"]) == {"Question"}
        assert find_refs(strict_json_schema) == {"#/$defs/Question"}
        answer = strict_json_schema["properties"]["answer"]["anyOf"][0]
        assert answer["title"] == "Answer"
        assert answer["properties"]["follow_up"]["anyOf"][0] == {"$ref": "#/$defs/Question"}
