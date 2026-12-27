import re
from contextlib import nullcontext

import pytest
import schema
from pydantic import BaseModel, create_model

from griptape.artifacts.image_artifact import ImageArtifact
from griptape.artifacts.list_artifact import ListArtifact
from griptape.artifacts.text_artifact import TextArtifact
from griptape.memory.structure import ConversationMemory
from griptape.memory.structure.run import Run
from griptape.rules import Rule
from griptape.rules.json_schema_rule import JsonSchemaRule
from griptape.rules.ruleset import Ruleset
from griptape.structures import Agent, Pipeline
from griptape.tasks import PromptTask
from tests.mocks.mock_prompt_driver import MockPromptDriver
from tests.mocks.mock_tool.tool import MockTool


class TestPromptTask:
    def test_run(self):
        task = PromptTask("test")
        pipeline = Pipeline()

        pipeline.add_task(task)

        assert task.run().to_text() == "mock output"

    def test_to_text(self):
        task = PromptTask("{{ test }}", context={"test": "test value"})

        Pipeline().add_task(task)

        assert task.input.to_text() == "test value"

    def test_config_prompt_driver(self):
        task = PromptTask("test")
        Pipeline().add_task(task)

        assert isinstance(task.prompt_driver, MockPromptDriver)

    def test_input(self):
        # Structure context
        pipeline = Pipeline()
        task = PromptTask()
        pipeline.add_task(task)
        pipeline._execution_args = ("foo", "bar")
        assert task.input.value == "foo"
        pipeline._execution_args = ("fizz", "buzz")
        assert task.input.value == "fizz"

        # Str
        task = PromptTask("test")

        assert task.input.value == "test"

        # List of strs
        task = PromptTask(["test1", "test2"])

        assert task.input.value[0].value == "test1"
        assert task.input.value[1].value == "test2"

        # Tuple of strs
        task = PromptTask(("test1", "test2"))

        assert task.input.value[0].value == "test1"
        assert task.input.value[1].value == "test2"

        # Image artifact
        task = PromptTask(ImageArtifact(b"image-data", format="png", width=100, height=100))

        assert isinstance(task.input, ImageArtifact)
        assert task.input.value == b"image-data"
        assert task.input.format == "png"
        assert task.input.width == 100
        assert task.input.height == 100

        # List of str and image artifact
        task = PromptTask(["foo", ImageArtifact(b"image-data", format="png", width=100, height=100)])

        assert isinstance(task.input, ListArtifact)
        assert task.input.value[0].value == "foo"
        assert isinstance(task.input.value[1], ImageArtifact)
        assert task.input.value[1].value == b"image-data"
        assert task.input.value[1].format == "png"
        assert task.input.value[1].width == 100

        # List of str and nested image artifact
        task = PromptTask(["foo", [ImageArtifact(b"image-data", format="png", width=100, height=100)]])
        assert isinstance(task.input, ListArtifact)
        assert task.input.value[0].value == "foo"
        assert isinstance(task.input.value[1], ListArtifact)
        assert isinstance(task.input.value[1].value[0], ImageArtifact)
        assert task.input.value[1].value[0].value == b"image-data"
        assert task.input.value[1].value[0].format == "png"
        assert task.input.value[1].value[0].width == 100

        # Tuple of str and image artifact
        task = PromptTask(("foo", ImageArtifact(b"image-data", format="png", width=100, height=100)))

        assert isinstance(task.input, ListArtifact)
        assert task.input.value[0].value == "foo"
        assert isinstance(task.input.value[1], ImageArtifact)
        assert task.input.value[1].value == b"image-data"
        assert task.input.value[1].format == "png"
        assert task.input.value[1].width == 100

        # Lambda returning list of str and image artifact
        task = PromptTask(
            ListArtifact([TextArtifact("foo"), ImageArtifact(b"image-data", format="png", width=100, height=100)])
        )

        assert isinstance(task.input, ListArtifact)
        assert task.input.value[0].value == "foo"
        assert isinstance(task.input.value[1], ImageArtifact)
        assert task.input.value[1].value == b"image-data"
        assert task.input.value[1].format == "png"
        assert task.input.value[1].width == 100

        # Lambda returning list of str and image artifact
        task = PromptTask(
            lambda _: ListArtifact(
                [TextArtifact("foo"), ImageArtifact(b"image-data", format="png", width=100, height=100)]
            )
        )
        assert isinstance(task.input, ListArtifact)
        assert task.input.value[0].value == "foo"
        assert isinstance(task.input.value[1], ImageArtifact)
        assert task.input.value[1].value == b"image-data"
        assert task.input.value[1].format == "png"
        assert task.input.value[1].width == 100

        # default case
        task = PromptTask({"default": "test"})

        assert task.input.value == str({"default": "test"})

    def test_input_run(self):
        agent = Agent(tasks=[PromptTask(TextArtifact("{{ args[0] }}", meta={"foo": "bar"}))])

        agent.run("1")

        assert agent.task.input.value == "1"
        assert agent.task.input.meta["foo"] == "bar"

        agent.run("2")

        assert agent.task.input.value == "2"
        assert agent.task.input.meta["foo"] == "bar"

    def test_input_context(self):
        pipeline = Pipeline(
            tasks=[
                PromptTask(
                    "foo",
                    prompt_driver=MockPromptDriver(),
                    on_before_run=lambda task: task.children[0].input,
                ),
                PromptTask("{{ parent_output }}", prompt_driver=MockPromptDriver()),
            ]
        )

        pipeline.run()

        assert pipeline.tasks[1].input.value == "mock output"

    def test_prompt_stack(self):
        task = PromptTask("{{ test }}", context={"test": "test value"}, rules=[Rule("test rule")])

        Pipeline().add_task(task)

        assert len(task.prompt_stack.messages) == 2
        assert task.prompt_stack.messages[0].is_system()
        assert task.prompt_stack.messages[1].is_user()

    def test_prompt_stack_empty_system_content(self):
        task = PromptTask("{{ test }}", context={"test": "test value"})

        pipeline = Pipeline(
            conversation_memory=ConversationMemory(
                runs=[Run(input=TextArtifact("input"), output=TextArtifact("output"))]
            )
        )
        pipeline.add_task(task)

        assert len(task.prompt_stack.messages) == 3
        assert task.prompt_stack.messages[0].is_user()
        assert task.prompt_stack.messages[0].to_text() == "input"
        assert task.prompt_stack.messages[1].is_assistant()
        assert task.prompt_stack.messages[1].to_text() == "output"
        assert task.prompt_stack.messages[2].is_user()
        assert task.prompt_stack.messages[2].to_text() == "test value"

    def test_system_prompt_with_structure_and_task_rules(self):
        task = PromptTask("What's on the menu?", rules=[Rule("List the desserts.")])
        Pipeline(rulesets=[Ruleset("Service", rules=[Rule("Answer in French.")])]).add_task(task)
        task.system_prompt = "Use the literal placeholder {{ menu }}."

        system, user = task.prompt_stack.messages

        assert system.is_system()
        assert system.to_text().count("Use the literal placeholder {{ menu }}.") == 1
        assert system.to_text().count("Answer in French.") == 1
        assert system.to_text().count("List the desserts.") == 1
        assert user.is_user()
        assert user.to_text() == "What's on the menu?"

    def test_replacing_and_clearing_system_prompt_with_tools_and_memory(self):
        from griptape.memory.meta import ActionSubtaskMetaEntry

        tool = MockTool()
        task = PromptTask("Summarize.", tools=[tool], prompt_driver=MockPromptDriver(use_native_tools=False))
        pipeline = Pipeline()
        pipeline.add_task(task)
        pipeline.meta_memory.add_entry(ActionSubtaskMetaEntry(actions="[]", answer="Previous tool result"))
        default_prompt = task.prompt_stack.messages[0].to_text()
        assert tool.name in default_prompt
        assert "Previous tool result" in default_prompt

        task.system_prompt = "Write one paragraph."
        assert task.prompt_stack.messages[0].to_text() == "Write one paragraph."

        task.system_prompt = "Write three bullets."
        assert task.prompt_stack.messages[0].to_text() == "Write three bullets."

        task.system_prompt = None
        assert task.prompt_stack.messages[0].to_text() == default_prompt

    def test_custom_system_template_keeps_full_control(self):
        task = PromptTask("Summarize.", rules=[Rule("Be brief.")], generate_system_template=lambda _: "Custom template")

        assert task.prompt_stack.messages[0].to_text() == "Custom template"

    def test_empty_system_prompt_with_conversation_memory(self):
        def unexpected_template(_):
            pytest.fail("The task should use the supplied system prompt")

        task = PromptTask(
            "Next question",
            system_prompt="",
            generate_system_template=unexpected_template,
            conversation_memory=ConversationMemory(
                runs=[Run(input=TextArtifact("First question"), output=TextArtifact("First answer"))]
            ),
        )
        assert [message.to_text() for message in task.prompt_stack.messages] == [
            "First question",
            "First answer",
            "Next question",
        ]

        task.rules.append(Rule("Be brief."))
        system, first, answer, current = task.prompt_stack.messages
        assert system.is_system()
        assert system.to_text().count("Be brief.") == 1
        assert [message.to_text() for message in (first, answer, current)] == [
            "First question",
            "First answer",
            "Next question",
        ]

    def test_system_prompt_round_trip(self):
        task = PromptTask(system_prompt="Report distances in km.")
        config = task.to_dict()
        config["prompt_driver"]["module_name"] = "tests.mocks.mock_prompt_driver"

        assert PromptTask.from_dict(config).system_prompt == "Report distances in km."
        del config["system_prompt"]
        assert PromptTask.from_dict(config).system_prompt is None

    def test_prompt_stack_empty_native_schema(self):
        task = PromptTask(
            input="foo",
            prompt_driver=MockPromptDriver(),
            rules=[JsonSchemaRule({"foo": {}})],
        )

        assert task.prompt_stack.output_schema is None

    def test_rulesets(self):
        pipeline = Pipeline(
            rulesets=[Ruleset("Pipeline Ruleset")],
            rules=[Rule("Pipeline Rule")],
        )
        task = PromptTask(rulesets=[Ruleset("Task Ruleset")], rules=[Rule("Task Rule")])

        pipeline.add_task(task)

        assert len(task.rulesets) == 3
        assert task.rulesets[0].name == "Pipeline Ruleset"
        assert task.rulesets[1].name == "Task Ruleset"
        assert task.rulesets[2].name == "Default Ruleset"

        assert len(task.rulesets[0].rules) == 0
        assert len(task.rulesets[1].rules) == 0
        assert task.rulesets[2].rules[0].value == "Pipeline Rule"
        assert task.rulesets[2].rules[1].value == "Task Rule"

    def test_conversation_memory(self):
        conversation_memory = ConversationMemory()
        task = PromptTask("{{ test }}", context={"test": "test value"})

        task.run()
        task.run()

        assert len(conversation_memory.runs) == 0
        assert len(task.prompt_stack.messages) == 2

        task.conversation_memory = conversation_memory

        task.run()
        task.run()

        assert len(conversation_memory.runs) == 2
        assert len(task.prompt_stack.messages) == 6

        task.conversation_memory = None

        task.run()
        task.run()

        assert len(conversation_memory.runs) == 2
        assert len(task.prompt_stack.messages) == 2

    def test_subtasks(self):
        task = PromptTask(
            input="foo",
            prompt_driver=MockPromptDriver(),
        )

        task.run()
        assert len(task.subtasks) == 0

        task = PromptTask(input="foo", prompt_driver=MockPromptDriver(use_native_tools=True), tools=[MockTool()])

        task.run()
        assert len(task.subtasks) == 2

    @pytest.mark.parametrize("structured_output_strategy", ["native"])
    @pytest.mark.parametrize(
        ("output_schema", "expected_output", "expected_context"),
        [
            (schema.Schema({"foo": str}), {"foo": "bar"}, nullcontext()),
            (create_model("Test", foo=(str, ...)), create_model("Test", foo=(str, ...))(foo="bar"), nullcontext()),
            (None, "mock output", nullcontext()),
            ("foo", None, pytest.raises(ValueError, match="Unsupported output schema type: <class 'str'>")),
        ],
    )
    def test_parse_output_schema(self, structured_output_strategy, output_schema, expected_output, expected_context):
        with expected_context:
            task = PromptTask(
                input="foo",
                prompt_driver=MockPromptDriver(
                    structured_output_strategy=structured_output_strategy,
                    mock_structured_output={"foo": "bar"},
                    max_attempts=0,
                ),
                output_schema=output_schema,
            )

            output = task.run()

            if isinstance(output.value, BaseModel) and isinstance(expected_output, BaseModel):
                assert output.value.model_dump_json() == expected_output.model_dump_json()
            else:
                assert output.value == expected_output

    @pytest.mark.parametrize(
        ("reflect_on_tool_use", "expected"),
        [(True, "mock output"), (False, "ack test-value")],
    )
    def test_reflect_on_tool_use(self, reflect_on_tool_use, expected):
        task = PromptTask(
            tools=[MockTool()],
            prompt_driver=MockPromptDriver(use_native_tools=True),
            reflect_on_tool_use=reflect_on_tool_use,
        )

        result = task.run()

        assert result.to_text() == expected

    @pytest.mark.parametrize(
        ("output_schema", "should_raise"),
        [
            (None, False),
            (schema.Schema({"foo": str}), False),
            (schema.Schema(schema.Or({"foo": str}, {"bar": int})), False),
            (create_model("TestModel", foo=(str, ...)), False),
            ("invalid_string", True),
            (123, True),
            ([{"foo": "bar"}], True),
            ({"foo": "bar"}, True),
        ],
    )
    def test_validate_output_schema(self, output_schema, should_raise):
        """Test that output_schema validator properly accepts valid schemas and rejects invalid ones."""
        if should_raise:
            with pytest.raises(ValueError, match="Unsupported output schema type"):
                PromptTask(input="test", output_schema=output_schema)
        else:
            # Should not raise
            task = PromptTask(input="test", output_schema=output_schema)
            assert task.output_schema == output_schema

    @pytest.mark.parametrize(
        ("initial_schema", "new_schema"),
        [
            (None, "invalid_string"),
            (None, 123),
            (None, [{"foo": "bar"}]),
            (schema.Schema({"foo": str}), {"not": "a_schema"}),
            (create_model("ValidModel", foo=(str, ...)), 42),
        ],
    )
    def test_validate_output_schema_error_reports_new_value(self, initial_schema, new_schema):
        """Test that the error message reports the type of the rejected value, not the current one.

        Regression test for https://github.com/griptape-ai/griptape/issues/2038:
        The validator was using `self.output_schema` (old value) in the error message
        instead of the `output_schema` parameter (the new invalid value).
        """
        task = PromptTask(input="test", output_schema=initial_schema)

        with pytest.raises(ValueError, match=re.escape(str(type(new_schema)))):
            task.output_schema = new_schema

    def test_validate_output_schema_reassignment_valid(self):
        """Test that reassigning output_schema with a valid schema works."""
        task = PromptTask(input="test", output_schema=None)

        # Assign a valid Schema
        task.output_schema = schema.Schema({"foo": str})
        assert isinstance(task.output_schema, schema.Schema)

        # Reassign to a valid BaseModel subclass
        model = create_model("NewModel", bar=(int, ...))
        task.output_schema = model
        assert task.output_schema is model

        # Reassign back to None
        task.output_schema = None
        assert task.output_schema is None
