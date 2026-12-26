from collections.abc import Generator
from typing import Any

from askpull import AskPullError, OverBudget
from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.common import connect, explain, show, split


class AskAiTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
        given = tool_parameters.get
        questions = [q for q in [(given("question") or "").strip(), *split(given("more_questions"), "\n")] if q]
        if not questions:
            raise ValueError("Enter a question")
        engines = list(dict.fromkeys([given("platform") or "doubao.web", *split(given("more_platforms"))]))
        request: dict[str, Any] = {
            "prompts": list(dict.fromkeys(questions)),
            "engines": engines,
            "samples": int(given("samples") or 1),
        }
        for name in ("country", "region"):
            if value := (given(name) or "").strip():
                request[name] = value
        if given("thinking"):
            request["thinking"] = True
        limit = given("max_price")

        client = connect(self.runtime.credentials)
        try:
            task_id = client.submit(0.1 if limit is None else float(limit), **request)["task_id"]
        except OverBudget as e:
            raise ValueError(
                f"This would cost up to ${e.quote}, over the limit of ${e.max_price}. Nothing was submitted. "
                "Raise Max price, or ask fewer questions, platforms or samples."
            ) from e
        except AskPullError as e:
            raise ValueError(explain(e)) from e
        wait = given("wait_seconds")
        try:
            client.wait(task_id, timeout=min(240, 180 if wait is None else float(wait)))
        except TimeoutError:
            pass  # What is ready is shown, with the task_id to read the rest.
        try:
            yield from show(self, client, task_id)
        except (AskPullError, OSError) as e:
            raise ValueError(f"Task {task_id} was submitted but could not be read: {e}. Use Get answers later.") from e
