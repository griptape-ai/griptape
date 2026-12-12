import base64
from urllib.parse import unquote, urlsplit

from griptape.artifacts import InfoArtifact, ListArtifact
from griptape.drivers.prompt.dummy import DummyPromptDriver
from griptape.drivers.prompt.ollama import OllamaPromptDriver
from griptape.drivers.structure_run.local import LocalStructureRunDriver
from griptape.structures import Agent, Pipeline, Workflow
from griptape.tasks import PromptTask, StructureRunTask
from griptape.tasks.branch_task import BranchTask
from griptape.tools import DateTimeTool, QueryTool
from griptape.utils import StructureVisualizer


class TestStructureVisualizer:
    def test_agent(self):
        agent = Agent(tasks=[PromptTask("test1", id="task1")])

        visualizer = StructureVisualizer(agent)
        result = visualizer.to_url()

        assert result == "https://mermaid.ink/svg/Z3JhcGggVEQ7CglUYXNrMTs="

    def test_pipeline(self):
        pipeline = Pipeline(
            tasks=[
                PromptTask("test1", id="task1"),
                PromptTask("test2", id="task2"),
                PromptTask("test3", id="task3"),
                PromptTask("test4", id="task4"),
            ],
        )

        visualizer = StructureVisualizer(pipeline)
        result = visualizer.to_url()

        assert (
            result
            == "https://mermaid.ink/svg/Z3JhcGggVEQ7CglUYXNrMS0tPiBUYXNrMjsKCVRhc2syLS0+IFRhc2szOwoJVGFzazMtLT4gVGFzazQ7CglUYXNrNDs="
        )

    def test_workflow(self):
        workflow = Workflow(
            tasks=[
                PromptTask("test1", id="task1"),
                PromptTask("test2", id="task2", parent_ids=["task1"]),
                PromptTask("test3", id="task3", parent_ids=["task1"]),
                PromptTask("test4", id="task4", parent_ids=["task2", "task3"]),
            ],
        )

        visualizer = StructureVisualizer(workflow)
        result = visualizer.to_url()

        assert (
            result
            == "https://mermaid.ink/svg/Z3JhcGggVEQ7CglUYXNrMS0tPiBUYXNrMiAmIFRhc2szOwoJVGFzazItLT4gVGFzazQ7CglUYXNrMy0tPiBUYXNrNDsKCVRhc2s0Ow=="
        )

    def test_structure_run_task(self):
        pipeline = Pipeline(
            tasks=[
                PromptTask("test1", id="task1"),
                StructureRunTask(
                    "test2",
                    structure_run_driver=LocalStructureRunDriver(
                        create_structure=lambda: Pipeline(
                            tasks=[
                                PromptTask("test2a", id="task2a"),
                                PromptTask("test2b", id="task2b"),
                            ],
                        )
                    ),
                    id="task2",
                ),
                PromptTask("test3", id="task3"),
            ],
        )

        visualizer = StructureVisualizer(pipeline)
        result = visualizer.to_url()

        assert (
            result
            == "https://mermaid.ink/svg/Z3JhcGggVEQ7CglUYXNrMS0tPiBUYXNrMjsKCVRhc2syLS0+IFRhc2szOwoJc3ViZ3JhcGggVGFzazIKCVRhc2syQS0tPiBUYXNrMkI7CglUYXNrMkI7CgllbmQKCVRhc2szOw=="
        )

    def test_build_node_id(self):
        assert StructureVisualizer(Pipeline()).build_node_id(PromptTask("test1", id="test1")) == "Test1"

    def test_branch_task(self):
        def on_run(_: BranchTask) -> ListArtifact[InfoArtifact]:
            return ListArtifact([])

        workflow = Workflow(
            tasks=[
                PromptTask(id="1", child_ids=["branch"]),
                BranchTask(id="branch", on_run=on_run, child_ids=["2", "3"]),
                PromptTask(id="2", child_ids=["4"]),
                PromptTask(id="3", child_ids=["4"]),
                PromptTask(id="4"),
            ]
        )

        visualizer = StructureVisualizer(workflow)
        result = visualizer.to_url()

        assert (
            result
            == "https://mermaid.ink/svg/Z3JhcGggVEQ7CgkxLS0+IEJyYW5jaDsKCUJyYW5jaHsgQnJhbmNoIH0tLi0+IDIgJiAzOwoJMi0tPiA0OwoJMy0tPiA0OwoJNDs="
        )

    def test_query_params(self):
        visualizer = StructureVisualizer(
            Pipeline(
                tasks=[
                    PromptTask("test1", id="task1"),
                    PromptTask("test2", id="task2", parent_ids=["task1"]),
                    PromptTask("test3", id="task3", parent_ids=["task1"]),
                    PromptTask("test4", id="task4", parent_ids=["task2", "task3"]),
                ],
            ),
            query_params={"theme": "dark", "bgColor": "2b2b2b"},
        )
        result = visualizer.to_url()

        assert (
            result
            == "https://mermaid.ink/svg/Z3JhcGggVEQ7CglUYXNrMS0tPiBUYXNrMiAmIFRhc2szOwoJVGFzazItLT4gVGFzazMgJiBUYXNrNDsKCVRhc2szLS0+IFRhc2s0OwoJVGFzazQ7?theme=dark&bgColor=2b2b2b"
        )

    def test_agent_prompt_drivers(self):
        agent = Agent(
            prompt_driver=OllamaPromptDriver(model="llama3.1"),
            tools=[DateTimeTool(), QueryTool(prompt_driver=OllamaPromptDriver(model='local/"alpha" & beta'))],
        )
        visualizer = StructureVisualizer(agent, show_prompt_drivers=True, build_node_id=lambda _: "Agent")
        diagram = self.decode_graph(visualizer.to_url())

        assert 'Agent["Agent<br/>OllamaPromptDriver<br/>llama3.1"];' in diagram
        assert 'Agent-.-> Agent__tool_0["DateTimeTool"];' in diagram
        assert (
            'Agent-.-> Agent__tool_1["QueryTool<br/>OllamaPromptDriver<br/>local/#34;alpha#34; #38; beta"];' in diagram
        )

    def test_workflow_with_nested_prompt_drivers(self):
        workflow = Workflow(
            tasks=[
                PromptTask(
                    id="start",
                    prompt_driver=DummyPromptDriver(),
                    tools=[DateTimeTool()],
                    child_ids=["nested"],
                ),
                StructureRunTask(
                    id="nested",
                    structure_run_driver=LocalStructureRunDriver(
                        create_structure=lambda: Pipeline(
                            tasks=[
                                PromptTask(
                                    id="inner",
                                    prompt_driver=OllamaPromptDriver(model="inner-model"),
                                    tools=[DateTimeTool()],
                                ),
                            ]
                        ),
                    ),
                ),
            ]
        )
        diagram = self.decode_graph(StructureVisualizer(workflow, show_prompt_drivers=True).to_url())

        assert 'Start["Start<br/>DummyPromptDriver"]--> Nested;' in diagram
        assert diagram.count('Start__tool_0["DateTimeTool"]') == 1
        assert "subgraph Nested" in diagram
        assert diagram.count('Inner["Inner<br/>OllamaPromptDriver<br/>inner-model"]') == 1
        assert diagram.count('Inner__tool_0["DateTimeTool"]') == 1

    @staticmethod
    def decode_graph(url: str) -> str:
        return base64.b64decode(unquote(urlsplit(url).path.removeprefix("/svg/"))).decode()
