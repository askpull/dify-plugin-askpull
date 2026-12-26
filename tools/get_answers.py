from collections.abc import Generator
from typing import Any

from askpull import AskPullError
from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.common import connect, explain, show


class GetAnswersTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
        task_id = (tool_parameters.get("task_id") or "").strip()
        if not task_id:
            raise ValueError("Enter a task_id")
        client = connect(self.runtime.credentials)
        try:
            wait = min(240, float(tool_parameters.get("wait_seconds") or 0))
            if wait > 0:
                try:
                    client.wait(task_id, timeout=wait)
                except TimeoutError:
                    pass
            yield from show(self, client, task_id)
        except AskPullError as e:
            raise ValueError(explain(e)) from e
