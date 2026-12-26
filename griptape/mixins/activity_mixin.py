from __future__ import annotations

import inspect
from collections.abc import Callable
from copy import deepcopy

from attrs import Attribute, define, field
from jinja2 import Template
from pydantic import BaseModel, ValidationError
from schema import Schema, SchemaError

from griptape.utils.json_schema_utils import build_strict_schema


def _fill_missing_values(params: object, validated: object) -> None:
    """Copy defaults from validation while preserving explicitly supplied values."""
    if isinstance(params, dict) and isinstance(validated, dict):
        for key, value in validated.items():
            if key in params:
                _fill_missing_values(params[key], value)
            else:
                params[key] = value
    elif isinstance(params, list) and isinstance(validated, list) and len(params) == len(validated):
        for item, validated_item in zip(params, validated, strict=True):
            _fill_missing_values(item, validated_item)


@define(slots=False)
class ActivityMixin:
    """Provides Tool Activity management functionality to Tools.

    Attributes:
        allowlist: List of Tool Activities to include in the Tool schema.
        denylist: List of Tool Activities to remove from the Tool schema.
        extra_schema_properties: Mapping of Activity name and extra properties to include in the activity's schema.
    """

    allowlist: list[str] | None = field(default=None, kw_only=True)
    denylist: list[str] | None = field(default=None, kw_only=True)
    extra_schema_properties: dict[str, dict] | None = field(default=None, kw_only=True)

    @allowlist.validator  # pyright: ignore[reportAttributeAccessIssue, reportOptionalMemberAccess]
    def validate_allowlist(self, _: Attribute, allowlist: list[str] | None) -> None:
        if allowlist is None:
            return

        for activity_name in allowlist:
            self._validate_tool_activity(activity_name)

    @denylist.validator  # pyright: ignore[reportAttributeAccessIssue, reportOptionalMemberAccess]
    def validate_denylist(self, _: Attribute, denylist: list[str] | None) -> None:
        if denylist is None:
            return

        for activity_name in denylist:
            self._validate_tool_activity(activity_name)

    def enable_activities(self) -> None:
        self.allowlist = None
        self.denylist = None

    def disable_activities(self) -> None:
        self.allowlist = []
        self.denylist = None

    # This method has to remain a method and can't be decorated with @property because
    # of the max depth recursion issue in `inspect.getmembers`.
    def activities(self) -> list[Callable]:
        methods = []

        for name, method in inspect.getmembers(self, predicate=inspect.ismethod):
            allowlist_condition = self.allowlist is None or name in self.allowlist
            denylist_condition = self.denylist is None or name not in self.denylist

            if getattr(method, "is_activity", False) and allowlist_condition and denylist_condition:
                methods.append(method)

        return methods

    def find_activity(self, name: str) -> Callable | None:
        for activity in self.activities():
            if getattr(activity, "is_activity", False) and getattr(activity, "name") == name:  # noqa: B009
                return activity

        return None

    def activity_name(self, activity: Callable) -> str:
        if activity is None or not getattr(activity, "is_activity", False):
            raise Exception("This method is not an activity.")
        return getattr(activity, "name")  # noqa: B009

    def activity_description(self, activity: Callable) -> str:
        if activity is None or not getattr(activity, "is_activity", False):
            raise Exception("This method is not an activity.")
        return Template(getattr(activity, "config")["description"]).render({"_self": self})  # noqa: B009

    def activity_schema(self, activity: Callable) -> Schema | type[BaseModel] | None:
        if activity is None or not getattr(activity, "is_activity", False):
            raise Exception("This method is not an activity.")
        if getattr(activity, "config")["schema"] is not None:  # noqa: B009
            config_schema = getattr(activity, "config")["schema"]  # noqa: B009
            if isinstance(config_schema, Schema):
                # Need to deepcopy to avoid modifying the original schema
                config_schema = deepcopy(getattr(activity, "config")["schema"])  # noqa: B009
            elif isinstance(config_schema, Callable) and not isinstance(config_schema, type):
                config_schema = config_schema(self)
            activity_name = self.activity_name(activity)

            if isinstance(config_schema, Schema) and (
                self.extra_schema_properties is not None and activity_name in self.extra_schema_properties
            ):
                config_schema.schema.update(self.extra_schema_properties[activity_name])

            return config_schema
        return None

    def to_activity_json_schema(self, activity: Callable, schema_id: str) -> dict:
        schema = self.activity_schema(activity)
        if schema is None:
            schema = Schema({})

        if isinstance(schema, Schema):
            json_schema = schema.json_schema(schema_id)
        else:
            json_schema = build_strict_schema(schema.model_json_schema(), schema_id)

        return json_schema

    def validate_activity_schema(self, activity_schema: Schema | type[BaseModel], params: dict) -> None:
        try:
            if isinstance(activity_schema, Schema):
                validated = activity_schema.validate(params)
                _fill_missing_values(params, validated)
            else:
                activity_schema.model_validate(params)
        except (SchemaError, ValidationError) as e:
            raise ValueError(e) from e

    def _validate_tool_activity(self, activity_name: str) -> None:
        tool = self.__class__

        activity = getattr(tool, activity_name, None)

        if not activity or not getattr(activity, "is_activity", False):
            raise ValueError(f"activity {activity_name} is not a valid activity for {tool}")
