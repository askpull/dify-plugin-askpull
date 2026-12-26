"""What the three tools share."""

from collections.abc import Generator
from typing import Any

from askpull import AskPull, AskPullError
from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage


def connect(credentials: dict[str, Any]) -> AskPull:
    key = (credentials.get("api_key") or "").strip()
    if not key:
        raise ValueError("Add your AskPull API key first")
    return AskPull(key)


def explain(error: AskPullError) -> str:
    return f"AskPull rejected the request: {error}. See https://askpull.app/en/docs/errors"


def split(text: str | None, separator: str = ",") -> list[str]:
    """A list typed into one field, without blanks or repeats. Chinese commas count too."""
    text = text or ""
    if separator == ",":
        text = text.replace("，", ",").replace("、", ",")
    return list(dict.fromkeys(v.strip() for v in text.split(separator) if v.strip()))


def row(answer: dict) -> dict:
    result = answer.get("result") or {}
    sources = result.get("sources") or []
    return {
        "platform": answer["engine"],
        "question": answer.get("prompt"),
        "sample": answer.get("sample"),
        "outcome": answer["outcome"],
        "error": answer.get("error"),
        "answer": result.get("text"),
        "cited": [s["url"] for s in sources if s.get("cited")],
        "found_not_cited": [s["url"] for s in sources if s.get("cited") is False],
        # Some platforms list sources without saying which ones they used.
        "sources_unclear": [s["url"] for s in sources if s.get("cited") is None],
        "search_queries": result.get("search_queries") or [],
        "captured_at": result.get("captured_at"),
        "answer_id": answer.get("answer_id"),
    }


def show(tool: Tool, client: AskPull, task_id: str) -> Generator[ToolInvokeMessage]:
    """The answers of a task as text for an agent, and as variables for a workflow."""
    task = client.task(task_id)
    every = list(client.answers(task_id))
    answers = [row(a) for a in every if a["outcome"] != "pending"]
    pending = len(every) - len(answers)
    charged = task["charged_micros"] / 1e6
    head = f"task_id: {task_id}\nstatus: {task['status']}, {pending} pending, charged ${charged:g}"
    if pending:
        head += "\nRead the pending answers later with Get answers and this task_id."
    yield tool.create_text_message("\n\n".join([head, *map(_text, answers)]))
    for name, value in {
        "task_id": task_id,
        "status": task["status"],
        "pending": pending,
        "charged_usd": charged,
        "answers": answers,
    }.items():
        yield tool.create_variable_message(name, value)


def _text(answer: dict) -> str:
    parts = [
        f"## {answer['platform']}, sample {answer['sample']}\nQuestion: {answer['question']}",
        answer["answer"] or f"No answer: {answer['error'] or answer['outcome']}",
    ]
    for title, key in (
        ("Cited", "cited"),
        ("Found but not cited", "found_not_cited"),
        ("Sources, not said whether cited", "sources_unclear"),
    ):
        if answer[key]:
            parts.append(title + ":\n" + "\n".join("- " + url for url in answer[key]))
    return "\n\n".join(parts)
