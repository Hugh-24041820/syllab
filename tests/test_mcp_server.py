"""`syllab mcp` stdio MCP 服务测试（P3-1，规格 docs/mcp.md §2–§6）。"""

from __future__ import annotations

import importlib.metadata
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from syllab import mcp_server
from syllab.cli import app

runner = CliRunner()

GOOD_LESSON = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>0001 定时器中断</title>
<link rel="stylesheet" href="../assets/notes-panel.css"></head>
<body>
<h1>0001 · 定时器中断与 LED 跑马灯</h1>
<p>前置概念：无。</p>
<div class="quiz">T0 方式 1 是多少位？</div>
<script src="../assets/notes-panel.js"></script>
</body></html>
"""

BROKEN_LESSON = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>0001 坏样例</title></head>
<body><p>$x$ 公式残留</p><p>第 0005 课。</p></body></html>
"""


def make_course(tmp_path: Path, *, handoff: bool = False, broken: bool = False) -> Path:
    ws = tmp_path / "c51-course"
    (ws / "lessons").mkdir(parents=True)
    (ws / "reference").mkdir()
    (ws / "AGENTS.md").write_text("# 代理入口\n", encoding="utf-8")
    (ws / "MISSION.md").write_text("# MISSION · 测试\n\n把机制讲清楚。\n", encoding="utf-8")
    (ws / "syllabus.md").write_text(
        "# 课节计划 · 测试\n\n| 课号 | 主题 | 前置 |\n|---|---|---|\n"
        "| 0001 | 定时器中断与 LED 跑马灯 | 无 |\n",
        encoding="utf-8",
    )
    (ws / "reference" / "glossary.md").write_text(
        "# 术语表\n\n| 术语 | 英文/缩写 | 一句话解释 | 首次出现 |\n|---|---|---|---|\n"
        "| T0 | Timer 0 | 定时器 0 | 0001 |\n",
        encoding="utf-8",
    )
    lesson = BROKEN_LESSON if broken else GOOD_LESSON
    (ws / "lessons" / "0001-timer.html").write_text(lesson, encoding="utf-8")
    if handoff:
        (ws / "handoff.md").write_text(
            "# 交接包 · 测试\n\n- 学到哪：已完成 0/1 课\n", encoding="utf-8"
        )
    return ws


def call(ws: Path, method: str, params: Any = None, msg_id: Any = 1) -> dict[str, Any] | None:
    message: dict[str, Any] = {"jsonrpc": "2.0", "id": msg_id, "method": method}
    if params is not None:
        message["params"] = params
    return mcp_server.handle_message(ws, message)


def call_tool(ws: Path, name: str, arguments: Any = None) -> dict[str, Any]:
    params: dict[str, Any] = {"name": name}
    if arguments is not None:
        params["arguments"] = arguments
    response = call(ws, "tools/call", params)
    assert response is not None
    assert "result" in response
    return response["result"]


def result_text(result: dict[str, Any]) -> str:
    return "\n".join(item["text"] for item in result["content"])


# ---------------------------------------------------------------------------
# 协议基础（§2）
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("version", ("2024-11-05", "2025-03-26", "2025-06-18"))
def test_initialize_echoes_supported_protocol_version(tmp_path: Path, version: str) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "initialize", {"protocolVersion": version, "capabilities": {}})
    assert response is not None
    assert response["result"]["protocolVersion"] == version


def test_initialize_falls_back_to_2024_11_05(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    for params in (
        {"protocolVersion": "1999-01-01"},
        {"protocolVersion": "2025-11-25"},
        {},
        None,
    ):
        response = call(ws, "initialize", params)
        assert response is not None
        assert response["result"]["protocolVersion"] == "2024-11-05"


def test_initialize_capabilities_and_server_info(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = call(
        ws,
        "initialize",
        {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "t"}},
    )
    assert response is not None
    assert response["jsonrpc"] == "2.0"
    assert response["id"] == 1
    result = response["result"]
    assert result["capabilities"]["tools"] == {"listChanged": False}
    assert result["capabilities"]["resources"] == {"subscribe": False, "listChanged": False}
    assert result["serverInfo"]["name"] == "syllab"
    assert result["serverInfo"]["version"] == importlib.metadata.version("syllab")


def test_notifications_are_not_replied(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    for message in (
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 1}},
        {"jsonrpc": "2.0", "method": "unknown/notification"},
    ):
        assert mcp_server.handle_message(ws, message) is None


def test_ping_returns_empty_result(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "ping", msg_id="p1")
    assert response == {"jsonrpc": "2.0", "id": "p1", "result": {}}


def test_unknown_method_returns_32601(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "prompts/list")
    assert response is not None
    assert response["error"]["code"] == -32601
    assert response["error"]["message"] == "Method not found: prompts/list"


@pytest.mark.parametrize("message", [None, [], [1, 2], "hello", 42])
def test_non_object_message_returns_32600(tmp_path: Path, message: Any) -> None:
    ws = make_course(tmp_path)
    response = mcp_server.handle_message(ws, message)
    assert response is not None
    assert response["id"] is None
    assert response["error"]["code"] == -32600


def test_missing_method_returns_32600(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = mcp_server.handle_message(ws, {"jsonrpc": "2.0", "id": 7})
    assert response is not None
    assert response["id"] == 7
    assert response["error"]["code"] == -32600


def test_bad_json_line_returns_32700_with_null_id(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    stdin = io.StringIO("{not json\n")
    stdout = io.StringIO()
    assert mcp_server.serve(ws, stdin, stdout) == 0
    lines = stdout.getvalue().splitlines()
    assert len(lines) == 1
    response = json.loads(lines[0])
    assert response["jsonrpc"] == "2.0"
    assert response["id"] is None
    assert response["error"]["code"] == -32700


# ---------------------------------------------------------------------------
# tools（§3）
# ---------------------------------------------------------------------------


def test_tools_list_returns_four_tools_with_schema(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "tools/list")
    assert response is not None
    tools = response["result"]["tools"]
    assert [tool["name"] for tool in tools] == [
        "syllab_check",
        "syllab_status",
        "syllab_lesson",
        "syllab_handoff",
    ]
    for tool in tools:
        assert tool["description"]
        schema = tool["inputSchema"]
        assert schema["type"] == "object"
        assert isinstance(schema["properties"], dict)
        assert schema["additionalProperties"] is False
    lesson_schema = tools[2]["inputSchema"]
    assert lesson_schema["properties"]["lesson"]["type"] == "string"
    assert lesson_schema["required"] == ["lesson"]


def test_tools_call_check_success_matches_cli(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_check", {})
    assert result["isError"] is False
    text = result_text(result)
    assert "全部通过" in text
    assert "0 个错误" in text
    cli_result = runner.invoke(app, ["check", str(ws)])
    assert cli_result.exit_code == 0
    assert text == cli_result.stdout


def test_tools_call_status_success(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_status", {})
    assert result["isError"] is False
    text = result_text(result)
    assert "今日学习台" in text
    assert "进度" in text
    cli_result = runner.invoke(app, ["status", str(ws)])
    assert cli_result.exit_code == 0
    assert text == cli_result.stdout


def test_tools_call_lesson_success_matches_cli(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_lesson", {"lesson": "0001"})
    assert result["isError"] is False
    text = result_text(result)
    assert "课谱 · lesson 0001" in text
    assert "定时器中断与 LED 跑马灯" in text
    assert "定时器 0" in text
    cli_result = runner.invoke(app, ["lesson", "0001", str(ws)])
    assert cli_result.exit_code == 0
    assert text == cli_result.stdout


def test_tools_call_handoff_success_does_not_write_file(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_handoff", {})
    assert result["isError"] is False
    text = result_text(result)
    assert "# 交接包" in text
    assert "## 1. 四问速答" in text
    assert not (ws / "handoff.md").exists()


def test_tools_call_check_broken_workspace_is_error(tmp_path: Path) -> None:
    ws = make_course(tmp_path, broken=True)
    result = call_tool(ws, "syllab_check", {})
    assert result["isError"] is True
    text = result_text(result)
    assert "4 个错误" in text
    assert "R1" in text


def test_tools_call_lesson_missing_param_is_error(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_lesson", {})
    assert result["isError"] is True
    assert "缺少必填参数 lesson" in result_text(result)


@pytest.mark.parametrize("bad", ["12", "abcd", "00001", "", "  "])
def test_tools_call_lesson_bad_number_is_error(tmp_path: Path, bad: str) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_lesson", {"lesson": bad})
    assert result["isError"] is True
    text = result_text(result)
    assert "4 位" in text
    assert "0002" in text


def test_tools_call_lesson_extra_field_is_error(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_lesson", {"lesson": "0001", "extra": True})
    assert result["isError"] is True
    assert "不接受字段 extra" in result_text(result)


def test_tools_call_non_lesson_extra_field_is_error(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_check", {"unexpected": 1})
    assert result["isError"] is True
    assert "不接受字段 unexpected" in result_text(result)


def test_tools_call_arguments_not_object_is_error(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_check", ["not", "object"])
    assert result["isError"] is True
    assert "参数必须是 JSON 对象" in result_text(result)


def test_tools_call_lesson_unknown_number_is_error(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_lesson", {"lesson": "9999"})
    assert result["isError"] is True
    assert "找不到第 9999 课" in result_text(result)


def test_tools_call_unknown_tool_is_32602(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "tools/call", {"name": "syllab_nope", "arguments": {}})
    assert response is not None
    assert response["error"]["code"] == -32602
    assert response["error"]["message"] == "未知工具：syllab_nope"


def test_tools_call_internal_exception_returns_is_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = make_course(tmp_path)

    def boom(args: Any) -> tuple[int, str]:
        raise RuntimeError("boom")

    monkeypatch.setattr(mcp_server, "_run_cli_command", boom)
    response = call(ws, "tools/call", {"name": "syllab_check", "arguments": {}})
    assert response is not None
    result = response["result"]
    assert result["isError"] is True
    assert "工具执行失败" in result_text(result)
    assert "boom" in result_text(result)


# ---------------------------------------------------------------------------
# resources（§4）
# ---------------------------------------------------------------------------


def test_resources_list_only_existing_files(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "resources/list")
    assert response is not None
    resources = response["result"]["resources"]
    assert [item["uri"] for item in resources] == [
        "syllab://workspace/AGENTS.md",
        "syllab://workspace/MISSION.md",
        "syllab://workspace/syllabus.md",
    ]
    for item in resources:
        assert item["mimeType"] == "text/markdown"
        assert item["name"]
        assert item["description"]

    (ws / "handoff.md").write_text("# 交接包 · 测试\n", encoding="utf-8")
    response = call(ws, "resources/list")
    assert response is not None
    uris = [item["uri"] for item in response["result"]["resources"]]
    assert "syllab://workspace/handoff.md" in uris
    assert len(uris) == 4


def test_resources_read_returns_full_text(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    expected = (ws / "syllabus.md").read_text(encoding="utf-8")
    response = call(ws, "resources/read", {"uri": "syllab://workspace/syllabus.md"})
    assert response is not None
    contents = response["result"]["contents"]
    assert len(contents) == 1
    assert contents[0]["uri"] == "syllab://workspace/syllabus.md"
    assert contents[0]["mimeType"] == "text/markdown"
    assert contents[0]["text"] == expected


@pytest.mark.parametrize(
    "uri",
    [
        "syllab://workspace/handoff.md",
        "syllab://workspace/unknown.md",
        "syllab://workspace/../secret.md",
        "file:///etc/passwd",
        "syllab://other/syllabus.md",
    ],
)
def test_resources_read_unknown_or_absent_uri_is_32602(tmp_path: Path, uri: str) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "resources/read", {"uri": uri})
    assert response is not None
    assert response["error"]["code"] == -32602
    assert response["error"]["message"] == f"未知资源：{uri}"


def test_resources_read_missing_uri_is_32602(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "resources/read", {})
    assert response is not None
    assert response["error"]["code"] == -32602
    assert response["error"]["message"] == "未知资源："


# ---------------------------------------------------------------------------
# serve 与 CLI 入口（§1 / §5）
# ---------------------------------------------------------------------------


def test_serve_stringio_smoke(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {}},
    }
    tools = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
    stdin = io.StringIO(json.dumps(init) + "\n" + json.dumps(tools) + "\n")
    stdout = io.StringIO()
    code = mcp_server.serve(ws, stdin, stdout)
    assert code == 0
    lines = stdout.getvalue().splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    second = json.loads(lines[1])
    assert first["result"]["serverInfo"]["name"] == "syllab"
    assert first["id"] == 1
    assert len(second["result"]["tools"]) == 4
    assert second["id"] == 2
    assert stdout.getvalue().endswith("\n")
    assert all(line.startswith("{") for line in lines)


def test_serve_skips_blank_lines_and_strips_bom(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    ping = '{"jsonrpc":"2.0","id":5,"method":"ping"}'
    stdin = io.StringIO("\ufeff" + ping + "\n\n   \n")
    stdout = io.StringIO()
    assert mcp_server.serve(ws, stdin, stdout) == 0
    lines = stdout.getvalue().splitlines()
    assert len(lines) == 1
    response = json.loads(lines[0])
    assert response == {"jsonrpc": "2.0", "id": 5, "result": {}}


def test_serve_ignores_notifications_and_reports_bad_json(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    stdin = io.StringIO(
        '{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
        "{broken\n"
        '{"jsonrpc":"2.0","id":3,"method":"ping"}\n'
    )
    stdout = io.StringIO()
    assert mcp_server.serve(ws, stdin, stdout) == 0
    lines = stdout.getvalue().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["error"]["code"] == -32700
    assert json.loads(lines[1])["result"] == {}


def test_cli_mcp_invalid_workspace_exits_2(tmp_path: Path) -> None:
    missing = tmp_path / "missing"
    result = runner.invoke(app, ["mcp", str(missing)])
    assert result.exit_code == 2
    assert "找不到课程工作区" in result.stderr
    assert result.stdout == ""


def test_cli_mcp_non_course_dir_exits_2(tmp_path: Path) -> None:
    not_course = tmp_path / "not-course"
    not_course.mkdir()
    result = runner.invoke(app, ["mcp", str(not_course)])
    assert result.exit_code == 2
    assert "找不到课程工作区" in result.stderr
    assert result.stdout == ""


def test_cli_mcp_uses_env_workspace_and_eof_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = make_course(tmp_path)
    monkeypatch.setenv("SYLLAB_WORKSPACE", str(ws))
    result = runner.invoke(app, ["mcp"], input="")
    assert result.exit_code == 0
    assert result.stdout == ""
    line = f"课谱 MCP 服务（stdio）· 工作区：{ws.resolve()} · 协议：2024-11-05"
    assert line in result.stderr


def test_cli_mcp_positional_overrides_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = make_course(tmp_path)
    monkeypatch.setenv("SYLLAB_WORKSPACE", str(tmp_path / "missing"))
    result = runner.invoke(app, ["mcp", str(ws)], input="")
    assert result.exit_code == 0
    assert str(ws.resolve()) in result.stderr


def test_cli_mcp_stdout_only_json_rpc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = make_course(tmp_path)
    monkeypatch.delenv("SYLLAB_WORKSPACE", raising=False)
    ping = '{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
    result = runner.invoke(app, ["mcp", str(ws)], input=ping)
    assert result.exit_code == 0
    lines = result.stdout.splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {"jsonrpc": "2.0", "id": 1, "result": {}}
    assert "课谱 MCP 服务（stdio）" not in result.stdout
    assert "课谱 MCP 服务（stdio）" in result.stderr


# ---------------------------------------------------------------------------
# P3-3 协议与传输边界回归测试
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_msg", [{"id": 1, "method": "ping"}, {"jsonrpc": "1.0", "id": 2, "method": "ping"}]
)
def test_invalid_or_missing_jsonrpc_returns_32600(tmp_path: Path, bad_msg: dict[str, Any]) -> None:
    ws = make_course(tmp_path)
    response = mcp_server.handle_message(ws, bad_msg)
    assert response == {
        "jsonrpc": "2.0",
        "id": bad_msg["id"],
        "error": {"code": -32600, "message": "Invalid Request"},
    }


@pytest.mark.parametrize("bad_id", [True, False, [1], {"a": 1}, float("nan"), float("inf")])
def test_invalid_request_id_returns_32600(tmp_path: Path, bad_id: Any) -> None:
    ws = make_course(tmp_path)
    response = mcp_server.handle_message(ws, {"jsonrpc": "2.0", "id": bad_id, "method": "ping"})
    assert response == {
        "jsonrpc": "2.0",
        "id": None,
        "error": {"code": -32600, "message": "Invalid Request"},
    }


def test_null_id_request_receives_response_with_null_id(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    response = mcp_server.handle_message(ws, {"jsonrpc": "2.0", "id": None, "method": "ping"})
    assert response == {"jsonrpc": "2.0", "id": None, "result": {}}


@pytest.mark.parametrize(
    "raw_line",
    [
        '{"jsonrpc":"2.0","id":NaN,"method":"ping"}\n',
        '{"jsonrpc":"2.0","id":Infinity,"method":"ping"}\n',
        '{"jsonrpc":"2.0","id":1,"method":"ping"}{"jsonrpc":"2.0","id":2,"method":"ping"}\n',
    ],
)
def test_non_standard_json_and_multi_object_line_return_32700(
    tmp_path: Path, raw_line: str
) -> None:
    ws = make_course(tmp_path)
    response = mcp_server.handle_line(ws, raw_line)
    assert response == {
        "jsonrpc": "2.0",
        "id": None,
        "error": {"code": -32700, "message": "Parse error"},
    }


@pytest.mark.parametrize("bad_params", ["bad", 123, [1, 2]])
def test_non_object_params_returns_32602(tmp_path: Path, bad_params: Any) -> None:
    ws = make_course(tmp_path)
    response = call(ws, "ping", params=bad_params)
    assert response is not None
    assert response["error"]["code"] == -32602


@pytest.mark.parametrize("unicode_digits", ["\u0660\u0660\u0660\u0661", "\uff10\uff10\uff10\uff11"])
def test_lesson_rejects_non_ascii_digits(tmp_path: Path, unicode_digits: str) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_lesson", {"lesson": unicode_digits})
    assert result["isError"] is True
    assert "课号必须是 4 位数字" in result_text(result)
    cli_result = runner.invoke(app, ["lesson", unicode_digits, str(ws)])
    assert cli_result.exit_code == 2
    assert "课号必须是 4 位数字" in cli_result.stdout


def test_serve_stdio_handles_invalid_utf8_and_keeps_serving(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    raw_in = io.BytesIO(b'\xff\xfe\n{"jsonrpc":"2.0","id":9,"method":"ping"}\r\n')
    stdout = io.StringIO()
    assert mcp_server.serve_stdio(ws, raw_in, stdout) == 0
    lines = stdout.getvalue().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["error"]["code"] == -32700
    assert json.loads(lines[0])["id"] is None
    assert json.loads(lines[1]) == {"jsonrpc": "2.0", "id": 9, "result": {}}


def test_serve_handles_broken_pipe_cleanly(tmp_path: Path) -> None:
    ws = make_course(tmp_path)

    class ClosedStdout(io.StringIO):
        def write(self, s: str) -> int:
            raise BrokenPipeError("pipe closed")

    stdin = io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
    assert mcp_server.serve(ws, stdin, ClosedStdout()) == 0


def test_serve_handles_einval_on_flush_cleanly(tmp_path: Path) -> None:
    ws = make_course(tmp_path)

    class InvalidArgStdout(io.StringIO):
        def flush(self) -> None:
            raise OSError(22, "Invalid argument")

    stdin = io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
    assert mcp_server.serve(ws, stdin, InvalidArgStdout()) == 0


def test_subprocess_stdout_uses_lf_only_and_survives_invalid_utf8(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "syllab", "mcp", str(ws)],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    out, err = proc.communicate(
        input=b'\xff\xfe\n{"jsonrpc":"2.0","id":1,"method":"ping"}\r\n',
        timeout=30,
    )
    assert proc.returncode == 0
    assert b"\r\n" not in out
    assert out.endswith(b"\n")
    lines = out.decode("utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["error"]["code"] == -32700
    assert json.loads(lines[1]) == {"jsonrpc": "2.0", "id": 1, "result": {}}
    assert "课谱 MCP 服务（stdio）" in err.decode("utf-8")


def test_package_version_fallback_matches_pyproject(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(_name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(_name)

    monkeypatch.setattr(importlib.metadata, "version", missing)
    from syllab import __version__

    assert __version__ == "0.2.0"
    assert mcp_server._package_version() == "0.2.0"


def test_tools_list_returns_isolated_schema_copies(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    first = call(ws, "tools/list")
    assert first is not None
    first["result"]["tools"][2]["inputSchema"]["properties"]["lesson"]["description"] = "mutated"
    second = call(ws, "tools/list")
    assert second is not None
    assert (
        second["result"]["tools"][2]["inputSchema"]["properties"]["lesson"]["description"]
        == "4 位课号，例如 0002"
    )


def test_resources_read_internal_exception_returns_32603(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = make_course(tmp_path)

    def boom(_path: Path) -> str:
        raise OSError("disk read failed")

    monkeypatch.setattr(mcp_server, "_read_text", boom)
    response = call(ws, "resources/read", {"uri": "syllab://workspace/syllabus.md"})
    assert response is not None
    assert response["error"]["code"] == -32603
    assert "读取资源失败" in response["error"]["message"]
    assert "disk read failed" in response["error"]["message"]


def test_resources_reject_symlink_escape(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    secret = tmp_path / "outside-secret.md"
    secret.write_text("SECRET", encoding="utf-8")
    target = ws / "handoff.md"
    try:
        target.symlink_to(secret)
    except OSError:
        pytest.skip("当前环境不允许创建符号链接")
    listed = call(ws, "resources/list")
    assert listed is not None
    uris = [item["uri"] for item in listed["result"]["resources"]]
    assert "syllab://workspace/handoff.md" not in uris
    read_resp = call(ws, "resources/read", {"uri": "syllab://workspace/handoff.md"})
    assert read_resp is not None
    assert read_resp["error"]["code"] == -32602


def test_tools_call_handoff_matches_cli_ignoring_timestamp(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    result = call_tool(ws, "syllab_handoff", {})
    assert result["isError"] is False
    cli_result = runner.invoke(app, ["handoff", str(ws), "--stdout"])
    assert cli_result.exit_code == 0

    def strip_timestamp(text: str) -> list[str]:
        return [ln for ln in text.splitlines() if not ln.startswith("> 生成时间：")]

    assert strip_timestamp(result_text(result)) == strip_timestamp(cli_result.stdout)


def test_serve_stdio_multi_call_session(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "syllab_check", "arguments": {}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "syllab_status", "arguments": {}},
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "syllab_lesson", "arguments": {"lesson": "0001"}},
        },
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "syllab_handoff", "arguments": {}},
        },
        {"jsonrpc": "2.0", "id": 7, "method": "resources/list"},
        {
            "jsonrpc": "2.0",
            "id": 8,
            "method": "resources/read",
            "params": {"uri": "syllab://workspace/MISSION.md"},
        },
        {"jsonrpc": "2.0", "id": 9, "method": "ping"},
    ]
    raw_in = io.BytesIO(
        b"".join((json.dumps(m, ensure_ascii=False) + "\n").encode("utf-8") for m in messages)
    )
    stdout = io.StringIO()
    assert mcp_server.serve_stdio(ws, raw_in, stdout) == 0
    lines = stdout.getvalue().splitlines()
    assert len(lines) == 9
    parsed = [json.loads(line) for line in lines]
    assert [item["id"] for item in parsed] == [1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert parsed[0]["result"]["protocolVersion"] == "2025-03-26"
    assert all(parsed[i]["result"]["isError"] is False for i in (2, 3, 4, 5))
