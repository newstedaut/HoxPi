"""Zugangsschutz des MCP-Servers, direkt als ASGI-Aufruf (ohne Netz, ohne Anlage)."""
import asyncio, json
import pytest

hoxpi_mcp = pytest.importorskip("hoxpi_mcp", reason="braucht das Paket mcp (1.x)")


def call(conf, body=None, client="192.0.2.50", method="POST", headers=None):
    seen = {}
    async def app(scope, receive, send):
        chunks = []
        while True:
            m = await receive()
            chunks.append(m.get("body", b""))
            if not m.get("more_body"):
                break
        seen["body"] = b"".join(chunks)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})
    h = {"host": "192.0.2.60:8808"}
    h.update(headers or {})
    raw = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    scope = {"type": "http", "method": method, "client": (client, 5555),
             "headers": [(k.encode(), v.encode()) for k, v in h.items()]}
    out = []
    async def receive():
        return {"type": "http.request", "body": raw or b"", "more_body": False}
    async def send(m):
        out.append(m)
    asyncio.run(hoxpi_mcp.AccessGuard(app, conf)(scope, receive, send))
    return out[0]["status"], seen.get("body")


def tool(name, **extra):
    d = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {}}}
    d.update(extra)
    return d


def test_read_tool_passes_and_body_is_replayed_unchanged():
    body = tool("get_status")
    status, got = call({}, body)
    assert status == 200 and json.loads(got) == body


@pytest.mark.parametrize("name", ["write_register", "set_whitelist"])
def test_write_tools_blocked_for_non_writers(name):
    assert call({}, tool(name))[0] == 403
    assert call({}, [tool("get_status"), tool(name)])[0] == 403         # auch im Stapel


def test_write_tool_allowed_for_writer_address():
    assert call({"write_clients": ["192.0.2.50"]}, tool("write_register"))[0] == 200
    assert call({}, tool("write_register"), client="127.0.0.1")[0] == 200


def test_duplicate_keys_are_rejected():
    raw = (b'{"jsonrpc":"2.0","id":1,"method":"tools/call",'
           b'"params":{"name":"write_register","name":"get_status","arguments":{}}}')
    assert call({}, raw)[0] == 400
    raw = b'{"method":"tools/call","method":"ping","params":{"name":"write_register"}}'
    assert call({}, raw)[0] == 400


def test_unreadable_body_fails_closed():
    assert call({}, b"\xff\xfe kein json")[0] == 400


def test_client_allow_list():
    conf = {"allowed_clients": ["192.0.2.0/24"]}
    assert call(conf, tool("get_status"))[0] == 200
    assert call(conf, tool("get_status"), client="203.0.113.5")[0] == 403


def test_foreign_host_and_origin_are_rejected():
    assert call({}, tool("get_status"), headers={"host": "evil.example:8808"})[0] == 403
    assert call({}, tool("get_status"), headers={"origin": "http://evil.example"})[0] == 403
    assert call({"allowed_hosts": ["hoxpi.local"]}, tool("get_status"), headers={"host": "hoxpi.local:8808"})[0] == 200
    assert call({}, tool("get_status"), headers={"host": "[fe80::1]:8808"})[0] == 200


def test_token():
    conf = {"token": "geheim"}
    assert call(conf, tool("get_status"))[0] == 401
    assert call(conf, tool("get_status"), headers={"authorization": "Bearer falsch"})[0] == 401
    assert call(conf, tool("get_status"), headers={"authorization": "Bearer geheim"})[0] == 200
    assert call(conf, tool("get_status"), headers={"x-hoxpi-token": "geheim"})[0] == 200


def test_get_requests_pass_without_body_inspection():
    assert call({}, None, method="GET")[0] == 200


def test_whitelist_tool_is_not_offered_by_default():
    names = [t.name for t in asyncio.run(hoxpi_mcp.mcp.list_tools())]
    assert "set_whitelist" not in names and "write_register" in names and "get_status" in names


# ---- diagnose: service hints ----
def test_service_hints_name_a_stopped_core_service_and_a_failed_optional_one():
    h = hoxpi_mcp.service_hints({"hoval-bridge": "active", "hoval-status": "active", "hoval-exporter": "inactive",
                                 "hoval-mqtt": "failed", "grafana-server": "inactive", "hoxpi-panel": "active"})
    assert any("hoval-exporter" in x for x in h)          # core service not running
    assert any("hoval-mqtt" in x for x in h)              # optional service crashed
    assert not any("grafana" in x for x in h)             # optional and simply not installed/used


def test_service_hints_quiet_when_everything_runs():
    assert hoxpi_mcp.service_hints({"hoval-bridge": "active", "hoval-status": "active", "hoval-exporter": "active",
                                    "prometheus": "inactive"}) == []


def test_bridge_down_is_the_critical_hint():
    h = hoxpi_mcp.service_hints({"hoval-bridge": "failed", "hoval-status": "active", "hoval-exporter": "active"})
    assert h and h[0].startswith("KRITISCH") and len(h) == 1
