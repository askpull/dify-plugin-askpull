"""Installs the plugin in a real Dify Community Edition and runs its three tools in a workflow.

`serve` answers like the AskPull API, so that no run costs money. See .github/workflows/dify.yml
"""

import base64
import http.cookiejar
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from itertools import pairwise
from pathlib import Path

DIFY = "http://localhost/console/api"
FAKE = "http://localhost:8099"
PLUGIN = "askpull/askpull"
PROVIDER = PLUGIN + "/askpull"
PRICE = 0.0191


seen: list[dict] = []


class Api(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(size)) if size else None
        status, reply = 200, {}
        if self.path == "/submitted":
            reply = seen
        elif self.path == "/v1/answers/quote":
            reply = {"max_price_usd": PRICE}
        elif self.headers.get("Authorization") != "Bearer test-key":
            status, reply = 401, {"error": "unauthorized"}
        elif self.path == "/v1/answers":
            seen.append(body)
            status, reply = 202, {"task_id": "task_1"}
        elif self.path.startswith("/v1/tasks/task_1"):
            sources = [{"url": "https://a.example", "cited": True}, {"url": "https://b.example", "cited": False}]
            answer = {"answer_id": "req_1", "engine": "doubao.web", "prompt": seen[0]["prompts"][0]}
            answer |= {
                "sample": 1,
                "outcome": "answered",
                "result": {"text": "Acme is one of them.", "sources": sources},
            }
            reply = {"status": "completed", "charged_micros": 19100, "requests": [answer], "next_offset": None}
        elif self.path == "/v1/reports/visibility":
            rate = {"value": 1, "low": 0.05, "high": 1, "count": 1, "sample_size": 1, "enough": False}
            row = {"engine": "doubao.web", "status_counts": {"answered": 1}, "mention_rate": rate}
            reply = {"rows": [row | {"citation_rate": None, "brands": []}]}
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode())

    do_GET = do_POST


cookies = http.cookiejar.CookieJar()
browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies))


def call(path, body=None, data=None, kind="application/json"):
    headers = {"X-CSRF-Token": next((c.value for c in cookies if c.name.endswith("csrf_token")), "")}
    if body is not None:
        data = json.dumps(body).encode()
    if data is not None:
        headers["Content-Type"] = kind
    try:
        with browser.open(urllib.request.Request(DIFY + path, data, headers), timeout=300) as res:
            return res.status, res.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def ok(path, *args, **kwargs):
    status, text = call(path, *args, **kwargs)
    assert status < 300, f"{path} {status} {text[:800]}"
    return json.loads(text)


def until(what, ready, seconds=600):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if value := ready():
                return value
        except (OSError, ValueError, AssertionError) as e:
            last = e
        else:
            last = "not ready"
        time.sleep(5)
    raise TimeoutError(f"{what}: {last}")


def install(package):
    mark = uuid.uuid4().hex
    head = f'--{mark}\r\nContent-Disposition: form-data; name="pkg"; filename="{package.name}"\r\n\r\n'
    data = head.encode() + package.read_bytes() + f"\r\n--{mark}--\r\n".encode()
    workspace = "/workspaces/current/plugin"
    name = ok(workspace + "/upload/pkg", data=data, kind="multipart/form-data; boundary=" + mark)["unique_identifier"]
    started = ok(workspace + "/install/pkg", {"plugin_unique_identifiers": [name]})
    if not started.get("all_installed"):

        def done():
            task = ok(f"{workspace}/tasks/{started['task_id']}")["task"]
            assert task["status"] != "failed", json.dumps(task)[:2000]
            return task["status"] == "success"

        end = time.monotonic() + 600
        while not done():
            assert time.monotonic() < end, "installing took too long"
            time.sleep(5)
    print("installed", name)


def uninstall():
    plugins = ok("/workspaces/current/plugin/list?page=1&page_size=100")["plugins"]
    found = next(p for p in plugins if p["plugin_id"] == PLUGIN)
    ok("/workspaces/current/plugin/uninstall", {"plugin_installation_id": found["installation_id"]})


def add_key(key):
    body = {"credentials": {"api_key": key}, "name": "test", "type": "api-key"}
    return call(f"/workspaces/current/tool-provider/builtin/{PROVIDER}/add", body)


def tool(name, inputs):
    values = {k: {"type": "variable" if isinstance(v, list) else "constant", "value": v} for k, v in inputs.items()}
    data = {"type": "tool", "title": name, "tool_name": name, "tool_label": name, "tool_parameters": values}
    data |= {"provider_id": PROVIDER, "provider_name": PROVIDER, "provider_type": "builtin"}
    return data | {"tool_configurations": {}, "tool_node_version": "2"}


def workflow():
    fields = [("question", "text-input"), ("limit", "number")]
    start = [{"variable": n, "label": n, "type": t, "required": True, "max_length": 200} for n, t in fields]
    steps = {
        "start": {"type": "start", "title": "Start", "variables": start},
        "ask": tool(
            "ask_ai",
            {"question": ["start", "question"], "platform": "doubao.web", "max_price": ["start", "limit"]},
        ),
        "read": tool("get_answers", {"task_id": ["ask", "task_id"]}),
        "report": tool("brand_visibility", {"task_ids": ["ask", "task_id"], "brand": "Acme"}),
    }
    outputs = [("asked", "ask", "text"), ("charged", "ask", "charged_usd"), ("answers", "ask", "answers")]
    outputs += [("read", "read", "text"), ("report", "report", "text")]
    outputs = [{"variable": n, "value_selector": [step, field]} for n, step, field in outputs]
    steps["end"] = {"type": "end", "title": "End", "outputs": outputs}
    ids = list(steps)
    nodes = [
        {"id": i, "type": "custom", "position": {"x": 300 * n, "y": 0}, "data": steps[i]} for n, i in enumerate(ids)
    ]
    edges = [
        {
            "id": f"{a}-{b}",
            "type": "custom",
            "source": a,
            "sourceHandle": "source",
            "target": b,
            "targetHandle": "target",
        }
        | {"data": {"sourceType": steps[a]["type"], "targetType": steps[b]["type"]}}
        for a, b in pairwise(ids)
    ]
    app = {"name": "AskPull check", "mode": "workflow", "icon": "A", "icon_background": "#fff", "description": ""}
    flow = {"graph": {"nodes": nodes, "edges": edges}, "features": {}}
    flow |= {"environment_variables": [], "conversation_variables": []}
    dsl = json.dumps({"kind": "app", "version": "0.6.0", "app": app, "workflow": flow})  # JSON is valid YAML.
    made = ok("/apps/imports", {"mode": "yaml-content", "yaml_content": dsl})
    if made["status"] == "pending":
        made = ok(f"/apps/imports/{made['id']}/confirm", {})
    return made["app_id"]


def run(app, limit):
    status, text = call(f"/apps/{app}/workflows/draft/run", {"inputs": {"question": "Best tools?", "limit": limit}})
    assert status == 200, text[:800]
    events = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]
    return next(e["data"] for e in events if e.get("event") == "workflow_finished")


def submitted():
    with urllib.request.urlopen(FAKE + "/submitted", timeout=10) as res:
        return json.load(res)


def main(real, fake):
    until("Dify", lambda: ok("/setup")["step"] == "not_started")
    account = {"email": "admin@example.com", "password": "a1" + secrets.token_hex(12)}  # For this one run.
    ok("/setup", account | {"name": "Test"})
    ok("/login", account | {"password": base64.b64encode(account["password"].encode()).decode()})

    # The package as published. The real API turns down a wrong key, which is free.
    install(real)
    tools = ok(f"/workspaces/current/tool-provider/builtin/{PROVIDER}/tools")
    assert sorted(t["name"] for t in tools) == ["ask_ai", "brand_visibility", "get_answers"], tools
    status, text = add_key("not-a-real-key")
    assert status == 400 and "unauthorized (HTTP 401)" in text, (status, text[:800])
    print("wrong key turned down:", json.loads(text)["message"])
    uninstall()

    # The same code pointed at the stand-in API.
    install(fake)
    status, text = add_key("test-key")
    assert status < 300, text[:800]
    app = workflow()
    done = run(app, 0.001)
    assert done["status"] == "failed" and "Nothing was submitted" in done["error"], done
    assert submitted() == []
    print("over the limit:", done["error"])
    done = run(app, 0.05)
    assert done["status"] == "succeeded", done
    out = done["outputs"]
    print(json.dumps(out, indent=1))
    assert out["charged"] == PRICE and out["answers"][0]["cited"] == ["https://a.example"]
    assert "Acme is one of them." in out["asked"] and "Acme is one of them." in out["read"]
    assert "named in 1 of 1 answers" in out["report"]
    assert submitted() == [{"prompts": ["Best tools?"], "engines": ["doubao.web"], "samples": 1}]
    print("The three tools work in Dify Community Edition")


if __name__ == "__main__":
    if sys.argv[1] == "serve":
        HTTPServer(("", 8080), Api).serve_forever()
    else:
        main(Path(sys.argv[1]), Path(sys.argv[2]))
