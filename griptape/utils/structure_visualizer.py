from __future__ import annotations

import base64
import urllib.parse
from typing import TYPE_CHECKING

from attrs import define, field
from requests.models import PreparedRequest

if TYPE_CHECKING:
    from collections.abc import Callable

    from griptape.drivers.prompt import BasePromptDriver
    from griptape.structures import Structure
    from griptape.tasks import BaseTask


@define
class StructureVisualizer:
    """Utility class to visualize a Structure structure."""

    structure: Structure = field()
    header: str = field(default="graph TD;", kw_only=True)
    build_node_id: Callable[[BaseTask], str] = field(default=lambda task: task.id.title(), kw_only=True)
    query_params: dict[str, str] = field(factory=dict, kw_only=True)
    base_url: str = field(default="https://mermaid.ink", kw_only=True)
    show_prompt_drivers: bool = field(default=False, kw_only=True)

    def to_url(self) -> str:
        """Generates a url that renders the Workflow structure as a Mermaid flowchart.

        Reference: https://mermaid.js.org/ecosystem/tutorials#jupyter-integration-with-mermaid-js.

        Returns:
            str: URL to the rendered image
        """
        self.structure.resolve_relationships()

        tasks = self.__render_tasks(self.structure.tasks)
        graph = f"{self.header}{tasks}"

        graph_bytes = graph.encode("utf-8")
        base64_string = base64.b64encode(graph_bytes).decode("utf-8")

        url = urllib.parse.urljoin(self.base_url, f"svg/{base64_string}")
        req = PreparedRequest()
        req.prepare_url(url, self.query_params)

        if req.url is None:
            raise ValueError("Failed to generate the URL")

        return req.url

    def __render_tasks(self, tasks: list[BaseTask]) -> str:
        return "\n\t" + "\n\t".join([self.__render_task(task) for task in tasks])

    def __render_task(self, task: BaseTask) -> str:
        from griptape.drivers.prompt import BasePromptDriver
        from griptape.drivers.structure_run.local import LocalStructureRunDriver
        from griptape.tasks import BranchTask, PromptTask, StructureRunTask

        node_id = self.build_node_id(task)
        node = node_id
        tool_edges = []
        if self.show_prompt_drivers and isinstance(task, PromptTask):
            node = f'{node_id}["{self.__label(node_id, task.prompt_driver)}"]'
            for index, tool in enumerate(task.tools):
                driver = getattr(tool, "prompt_driver", None)
                label = self.__label(tool.name, driver if isinstance(driver, BasePromptDriver) else None)
                tool_edges.append(f'{node_id}-.-> {node_id}__tool_{index}["{label}"];')

        parts = []
        if task.children:
            children = " & ".join([f"{self.build_node_id(child)}" for child in task.children])
            if isinstance(task, BranchTask):
                parts.append(f"{node_id}{{ {node_id} }}-.-> {children};")
            else:
                parts.append(f"{node}--> {children};")
        else:
            parts.append(f"{node};")

        parts.extend(tool_edges)

        if isinstance(task, StructureRunTask) and isinstance(task.structure_run_driver, LocalStructureRunDriver):
            sub_structure = task.structure_run_driver.create_structure()
            sub_tasks = self.__render_tasks(sub_structure.tasks)
            parts.append(f"subgraph {node_id}{sub_tasks}\n\tend")

        return "\n\t".join(parts)

    @staticmethod
    def __label(name: str, driver: BasePromptDriver | None) -> str:
        lines = [name]
        if driver is not None:
            lines.append(type(driver).__name__)
            if driver.model:
                lines.append(driver.model)

        escapes = str.maketrans({char: f"#{ord(char)};" for char in '#"<>&`'})
        return "<br/>".join(" ".join(line.splitlines()).translate(escapes) for line in lines)
