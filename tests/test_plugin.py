import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

import askpull
import pytest
from dify_plugin.config.config import DifyPluginEnv
from dify_plugin.core.plugin_registration import PluginRegistration
from dify_plugin.errors.tool import ToolProviderCredentialValidationError


def answer(number, outcome="answered", error=None):
    sources = [("https://a.example", True), ("https://b.example", False), ("https://c.example", None)]
    result = {"text": f"Answer {number}", "sources": [{"url": u, "cited": c} for u, c in sources]}
    return {
        "answer_id": f"req_{number}",
        "engine": "doubao.web",
        "prompt": "Q",
        "sample": number,
        "outcome": outcome,
        "error": error,
        "result": result if outcome == "answered" else None,
    }


RATE = {"value": 0.5, "low": 0.2, "high": 0.8, "count": 1, "sample_size": 2, "enough": False, "method": "x"}


class Api(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(size)) if size else None
        state = self.server.state
        state["seen"].append((self.path, dict(self.headers), body))
        status, reply = 200, {}
        if self.path in state["errors"]:
            status, reply = state["errors"][self.path]
        elif self.path == "/v1/answers/quote":
            reply = {"max_price_usd": state["price"]}
        elif self.path == "/v1/answers":
            status, reply = 202, {"task_id": "task_1"}
        elif self.path == "/v1/reports/visibility":
            brands = [{"brand": b, "mention_rate": {**RATE, "enough": True}} for b in ("Acme", "Rival")]
            reply = {
                "rows": [
                    {
                        "engine": "doubao.web",
                        "status_counts": {"answered": 2},
                        "mention_rate": RATE,
                        "citation_rate": None,
                        "brands": brands,
                    }
                ]
            }
        elif self.path.startswith("/v1/tasks/"):
            answers = state["answers"]
            offset = int(self.path.split("offset=")[1])
            pending = any(a["outcome"] == "pending" for a in answers)
            reply = {
                "status": "processing" if pending else "completed",
                "charged_micros": 19100,
                "requests": answers[offset : offset + 10],
                "next_offset": offset + 10 if offset + 10 < len(answers) else None,
            }
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode())

    do_GET = do_POST

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def plugin():
    # Reads every YAML file and loads every class, as Dify does when it installs the plugin.
    return PluginRegistration(DifyPluginEnv())


@pytest.fixture
def api():
    server = HTTPServer(("127.0.0.1", 0), Api)
    server.state = {"seen": [], "price": 0.0191, "answers": [answer(1)], "errors": {}}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    with (
        mock.patch.object(askpull.AskPull.__init__, "__defaults__", (None, address, 60, 0)),
        mock.patch.object(askpull.time, "sleep"),
    ):
        yield server.state
    server.shutdown()
    server.server_close()


def call(plugin, name, **parameters):
    """The text an agent reads and the variables a workflow gets."""
    tool = plugin.get_tool_cls("askpull", name).from_credentials({"api_key": "ap_test"})
    text, variables = "", {}
    for message in tool.invoke(parameters):
        if message.type.value == "text":
            text += message.message.text
        else:
            variables[message.message.variable_name] = message.message.variable_value
    return text, variables


def test_asks_every_platform_and_question_in_one_task(plugin, api):
    api["answers"] = [answer(n) for n in range(1, 13)]
    text, out = call(
        plugin,
        "ask_ai",
        question=" Q ",
        more_questions="R\n\nQ\n",
        platform="doubao.web",
        more_platforms="deepseek.web，chatgpt.web, doubao.web",
        samples=2,
        region="北京",
        country="",
        thinking=True,
        max_price=0.05,
    )
    submit = next(s for s in api["seen"] if s[0] == "/v1/answers")
    assert submit[2] == {
        "prompts": ["Q", "R"],
        "engines": ["doubao.web", "deepseek.web", "chatgpt.web"],
        "samples": 2,
        "region": "北京",
        "thinking": True,
    }
    assert submit[1]["X-Max-Price"] == "0.019100"
    assert (out["task_id"], out["status"], out["pending"], out["charged_usd"]) == ("task_1", "completed", 0, 0.0191)
    assert len(out["answers"]) == 12
    first = out["answers"][0]
    assert (first["cited"], first["found_not_cited"]) == (["https://a.example"], ["https://b.example"])
    assert first["sources_unclear"] == ["https://c.example"]
    assert "Answer 12" in text
    assert "Cited:\n- https://a.example" in text


@pytest.mark.parametrize("limit", [0, 0.01])
def test_nothing_is_submitted_over_the_limit(plugin, api, limit):
    with pytest.raises(ValueError, match=r"over the limit of \$0"):
        call(plugin, "ask_ai", question="Q", platform="doubao.web", max_price=limit)
    assert [s[0] for s in api["seen"]] == ["/v1/answers/quote"]


def test_a_slow_task_can_be_read_later(plugin, api):
    api["answers"] = [answer(1), answer(2, "pending")]
    text, out = call(plugin, "ask_ai", question="Q", platform="doubao.web", wait_seconds=0)
    assert (out["status"], out["pending"], len(out["answers"])) == ("processing", 1, 1)
    assert "Read the pending answers later" in text
    api["answers"][1] = answer(2, "failed", "timeout")
    text, out = call(plugin, "get_answers", task_id=out["task_id"])
    assert [a["outcome"] for a in out["answers"]] == ["answered", "failed"]
    assert "No answer: timeout" in text


def test_a_rejection_names_the_code_and_not_the_key(plugin, api):
    api["errors"]["/v1/answers"] = (402, {"error": "insufficient_balance"})
    with pytest.raises(ValueError, match="insufficient_balance") as caught:
        call(plugin, "ask_ai", question="Q", platform="doubao.web")
    assert "ap_test" not in str(caught.value)


def test_brand_visibility(plugin, api):
    text, out = call(
        plugin, "brand_visibility", task_ids="task_1、task_2", brand="Acme", domains="acme.com", aliases=""
    )
    assert api["seen"][-1][2] == {"task_ids": ["task_1", "task_2"], "brand": "Acme", "domains": ["acme.com"]}
    assert out["platforms"][0]["mention_rate"]["value"] == 0.5
    assert "1 of 2 answers (50%, 95% range 20% to 80%), too few answers" in text
    assert "Acme: named" not in text
    assert "Rival: named in 1 of 2 answers (50%, 95% range 20% to 80%)" in text


def test_the_key_is_checked_for_free(plugin, api):
    provider = plugin.get_tool_provider_cls("askpull")()
    provider.validate_credentials({"api_key": " ap_test "})
    assert [(s[0], s[1]["Authorization"]) for s in api["seen"]] == [("/v1/me", "Bearer ap_test")]
    api["errors"]["/v1/me"] = (401, {"error": "unauthorized"})
    for key in ("ap_wrong", ""):
        with pytest.raises(ToolProviderCredentialValidationError):
            provider.validate_credentials({"api_key": key})


def test_outputs_match_the_declared_schema(plugin, api):
    tools = {t.identity.name: t for t in plugin.tools_configuration[0].tools}
    assert set(tools) == {"ask_ai", "get_answers", "brand_visibility"}
    _, out = call(plugin, "get_answers", task_id="task_1")
    for name in ("ask_ai", "get_answers"):
        schema = tools[name].output_schema["properties"]
        assert set(schema) == set(out)
        assert set(schema["answers"]["items"]["properties"]) == set(out["answers"][0])
    _, out = call(plugin, "brand_visibility", task_ids="task_1", brand="Acme")
    schema = tools["brand_visibility"].output_schema["properties"]
    assert set(schema["platforms"]["items"]["properties"]) == set(out["platforms"][0])
    options = [o.value for o in next(p for p in tools["ask_ai"].parameters if p.name == "platform").options]
    assert "doubao.web" in options
