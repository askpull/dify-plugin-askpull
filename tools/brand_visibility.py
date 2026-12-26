from collections.abc import Generator
from typing import Any

from askpull import AskPullError
from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.common import connect, explain, split


class BrandVisibilityTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
        given = tool_parameters.get
        brand, task_ids = (given("brand") or "").strip(), split(given("task_ids"))
        if not brand or not task_ids:
            raise ValueError("Enter a brand and at least one task_id")
        options = {name: split(given(name)) for name in ("aliases", "domains", "competitors")}
        try:
            report = connect(self.runtime.credentials).visibility(
                task_ids, brand, **{name: value for name, value in options.items() if value}
            )
        except AskPullError as e:
            raise ValueError(explain(e)) from e
        rows = [
            {
                "platform": row["engine"],
                "answered": row["status_counts"]["answered"],
                "mention_rate": _rate(row["mention_rate"]),
                "citation_rate": _rate(row["citation_rate"]),
                "brands": [
                    {"brand": b["brand"], "mention_rate": _rate(b["mention_rate"])} for b in row["brands"] or []
                ],
            }
            for row in report["rows"]
        ]
        yield self.create_text_message("\n".join([f"Brand: {brand}", *(_text(row, brand) for row in rows)]))
        yield self.create_variable_message("platforms", rows)


def _rate(rate: dict | None) -> dict | None:
    return rate and {k: rate[k] for k in ("value", "low", "high", "count", "sample_size", "enough")}


def _text(row: dict, brand: str) -> str:
    line = f"- {row['platform']}: named in {_say(row['mention_rate'])}"
    if row["citation_rate"]:
        line += f"; sites cited in {_say(row['citation_rate'])}"
    # With competitors, the report lists the brand itself among them.
    for b in row["brands"]:
        if b["brand"] == brand:
            continue
        line += f"\n  - {b['brand']}: named in {_say(b['mention_rate'])}"
    return line


def _say(rate: dict | None) -> str:
    if not rate or rate["value"] is None:
        return "no answers to count"
    text = f"{rate['count']} of {rate['sample_size']} answers ({rate['value']:.0%}, 95% range {rate['low']:.0%} to {rate['high']:.0%})"
    return text if rate["enough"] else text + ", too few answers to conclude anything"
