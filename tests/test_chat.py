"""`syllab chat` 直连模式测试（P2-3，规格 docs/direct.md §1–§2）。

全部用例都不真联网：普通请求用 monkeypatch 替换 `cli._chat_post`，
HTTP 细节用假的 `urllib.request.urlopen`。
"""

from __future__ import annotations

import http.client
import json
import urllib.error
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from syllab import cli
from syllab.cli import app

runner = CliRunner()
ENV_NAMES = ("SYLLAB_API_BASE", "SYLLAB_API_KEY", "SYLLAB_MODEL", "SYLLAB_TIMEOUT")
KEY = "sk-test-secret-123456"


class FakeResponse:
    """最小 urlopen 响应：支持 with 与 read()。"""

    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._payload = payload
        self.status = status

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *exc_info: object) -> bool:
        return False


def make_course(tmp_path: Path) -> Path:
    ws = tmp_path / "c51-course"
    (ws / "lessons").mkdir(parents=True)
    (ws / "MISSION.md").write_text("# MISSION · 测试\n\n把机制讲清楚。\n", encoding="utf-8")
    (ws / "syllabus.md").write_text(
        "# 课节计划 · 测试\n\n| 课号 | 主题 | 前置 |\n|---|---|---|\n| 0001 | 定时器中断 | 无 |\n",
        encoding="utf-8",
    )
    return ws


def set_env(monkeypatch: pytest.MonkeyPatch, model: str = "deepseek-chat") -> None:
    monkeypatch.setenv("SYLLAB_API_BASE", "https://api.example.com/v1/")
    monkeypatch.setenv("SYLLAB_API_KEY", KEY)
    monkeypatch.setenv("SYLLAB_MODEL", model)
    monkeypatch.delenv("SYLLAB_TIMEOUT", raising=False)


def clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def recorder(
    calls: list[tuple[str, list[dict[str, str]]]], answer: str = "回答：先读交接包。"
) -> Any:
    def fake_post(config: cli._ChatConfig, model: str, messages: list[dict[str, str]]) -> str:
        calls.append((model, messages))
        return answer

    return fake_post


def test_chat_without_env_exits_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(app, ["chat", str(ws)], input="/exit\n")
    assert result.exit_code == 2
    assert "未配置" in result.output
    for name in ("SYLLAB_API_BASE", "SYLLAB_API_KEY", "SYLLAB_MODEL"):
        assert name in result.output
    assert "handoff" in result.output
    assert KEY not in result.output


def test_chat_help_lists_commands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(app, ["chat", str(ws)], input="/help\n/exit\n")
    assert result.exit_code == 0
    for needle in ("/help", "/model", "/handoff", "/exit"):
        assert needle in result.output


def test_chat_prints_three_startup_lines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(app, ["chat", str(ws)], input="/exit\n")
    assert result.exit_code == 0
    assert "课谱 · 直连模式：deepseek-chat @ api.example.com" in result.output
    assert "系统提示词：handoff.md（" in result.output
    assert "输入 /help 看命令" in result.output
    assert KEY not in result.output


def test_chat_generates_handoff_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(app, ["chat", str(ws)], input="/exit\n")
    assert result.exit_code == 0
    assert "已生成 handoff.md" in result.output
    assert (ws / "handoff.md").is_file()


def test_chat_reads_existing_handoff_as_system_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    (ws / "handoff.md").write_text("# 交接包 · 已有\n\n- 学到哪：已完成 1/1 课\n", encoding="utf-8")
    calls: list[tuple[str, list[dict[str, str]]]] = []
    monkeypatch.setattr(cli, "_chat_post", recorder(calls))
    result = runner.invoke(app, ["chat", str(ws)], input="下一课学什么？\n/exit\n")
    assert result.exit_code == 0
    system = calls[0][1][0]
    assert system["role"] == "system"
    assert "- 学到哪：已完成 1/1 课" in system["content"]
    assert system["content"].rstrip().endswith("不编造来源与数据。")
    assert calls[0][1][-1] == {"role": "user", "content": "下一课学什么？"}
    assert calls[0][0] == "deepseek-chat"
    assert "回答：先读交接包。" in result.output


def test_chat_handoff_shows_absolute_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(app, ["chat", str(ws)], input="/handoff\n/exit\n")
    assert result.exit_code == 0
    assert str((ws / "handoff.md").resolve()) in result.output


def test_chat_model_reports_current_previous_and_alert(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(app, ["chat", str(ws)], input="/model\n/exit\n")
    assert result.exit_code == 0
    assert "当前模型：deepseek-chat；上一个模型：—；告警：无" in result.output


def test_chat_model_switch_warns_then_clears(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(
        app, ["chat", str(ws)], input="/model other\n/model deepseek-chat\n/model\n/exit\n"
    )
    assert result.exit_code == 0
    assert "⚠ 已切换模型：deepseek-chat → other" in result.output
    assert "已切回原模型 deepseek-chat，告警解除（期间没有新输入）。" in result.output
    assert "当前模型：deepseek-chat；上一个模型：—；告警：无" in result.output


def test_chat_model_same_name_reports_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(app, ["chat", str(ws)], input="/model deepseek-chat\n/exit\n")
    assert result.exit_code == 0
    assert "当前已是 deepseek-chat。" in result.output


def test_chat_model_switch_after_input_keeps_alert(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    calls: list[tuple[str, list[dict[str, str]]]] = []
    monkeypatch.setattr(cli, "_chat_post", recorder(calls, "在，先读交接包。"))
    result = runner.invoke(
        app,
        ["chat", str(ws)],
        input="/model other\nTMOD 怎么分高低 4 位？\n/model deepseek-chat\n/model\n/exit\n",
    )
    assert result.exit_code == 0
    assert "告警解除" not in result.output
    assert "⚠ 已切换模型：other → deepseek-chat" in result.output
    assert "告警：有" in result.output


def test_chat_keeps_history_and_prints_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    calls: list[tuple[str, list[dict[str, str]]]] = []
    monkeypatch.setattr(cli, "_chat_post", recorder(calls, "第二条回答"))
    result = runner.invoke(app, ["chat", str(ws)], input="第一问\n第二问\n/exit\n")
    assert result.exit_code == 0
    assert "第二条回答" in result.output
    assert calls[1][1] == [
        {"role": "system", "content": calls[1][1][0]["content"]},
        {"role": "user", "content": "第一问"},
        {"role": "assistant", "content": "第二条回答"},
        {"role": "user", "content": "第二问"},
    ]


def test_chat_failure_prints_chinese_and_keeps_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    calls: list[tuple[str, list[dict[str, str]]]] = []

    def flaky(config: cli._ChatConfig, model: str, messages: list[dict[str, str]]) -> str:
        calls.append((model, messages))
        if len(calls) == 1:
            raise cli._ChatError("接口返回 401（Unauthorized）")
        return "恢复后的回答"

    monkeypatch.setattr(cli, "_chat_post", flaky)
    result = runner.invoke(app, ["chat", str(ws)], input="第一问\n第二问\n/exit\n")
    assert result.exit_code == 0
    assert "接口返回 401" in result.output
    assert "恢复后的回答" in result.output
    # 失败的一轮不进历史：第二次请求只有 system + 当轮 user
    assert [row["role"] for row in calls[1][1]] == ["system", "user"]


def test_chat_exit_and_quit_and_eof_exit_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    for text in ("/exit\n", "/quit\n", ""):
        result = runner.invoke(app, ["chat", str(ws)], input=text)
        assert result.exit_code == 0


def test_chat_model_option_overrides_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    calls: list[tuple[str, list[dict[str, str]]]] = []
    monkeypatch.setattr(cli, "_chat_post", recorder(calls))
    result = runner.invoke(
        app, ["chat", str(ws), "--model", "替代模型"], input="你好\n/model\n/exit\n"
    )
    assert result.exit_code == 0
    assert "课谱 · 直连模式：替代模型 @ api.example.com" in result.output
    assert "当前模型：替代模型" in result.output
    assert calls[0][0] == "替代模型"


def test_chat_invalid_workspace_exits_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    result = runner.invoke(app, ["chat", str(tmp_path / "missing")], input="/exit\n")
    assert result.exit_code == 2


def test_chat_post_builds_openai_compatible_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    seen: dict[str, Any] = {}

    def fake_urlopen(request: Any, timeout: float | None = None) -> FakeResponse:
        seen["method"] = request.get_method()
        seen["url"] = request.full_url
        seen["headers"] = dict(request.header_items())
        seen["body"] = json.loads(request.data.decode("utf-8"))
        seen["timeout"] = timeout
        return FakeResponse(
            json.dumps({"choices": [{"message": {"content": "好"}}]}).encode("utf-8")
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    answer = cli._chat_post(
        cli._ChatConfig(
            api_base="https://api.example.com/v1/", api_key=KEY, model="m", timeout=60.0
        ),
        "m",
        [{"role": "user", "content": "你好"}],
    )
    assert answer == "好"
    assert seen["method"] == "POST"
    assert seen["url"] == "https://api.example.com/v1/chat/completions"
    assert seen["headers"]["Authorization"] == f"Bearer {KEY}"
    assert seen["headers"]["Content-type"] == "application/json"
    assert seen["body"] == {"model": "m", "messages": [{"role": "user", "content": "你好"}]}
    assert "stream" not in seen["body"]
    assert seen["timeout"] == 60.0


def test_chat_post_http_error_masks_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)

    def fake_urlopen(request: Any, timeout: float | None = None) -> FakeResponse:
        raise urllib.error.HTTPError(request.full_url, 401, f"bad key {KEY}", None, None)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    result = runner.invoke(app, ["chat", str(ws)], input="你好\n/exit\n")
    assert result.exit_code == 0
    assert "401" in result.output
    assert KEY not in result.output


def test_chat_post_rejects_non_json_and_bad_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)

    def html_response(request: Any, timeout: float | None = None) -> FakeResponse:
        return FakeResponse(b"<html>gateway</html>")

    monkeypatch.setattr("urllib.request.urlopen", html_response)
    result = runner.invoke(app, ["chat", str(ws)], input="你好\n/exit\n")
    assert result.exit_code == 0
    assert "不是 JSON" in result.output

    def error_response(request: Any, timeout: float | None = None) -> FakeResponse:
        return FakeResponse(b"{}", status=500)

    monkeypatch.setattr("urllib.request.urlopen", error_response)
    result = runner.invoke(app, ["chat", str(ws)], input="你好\n/exit\n")
    assert result.exit_code == 0
    assert "500" in result.output


def test_chat_post_reports_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)

    def slow(request: Any, timeout: float | None = None) -> FakeResponse:
        raise TimeoutError("timed out")

    monkeypatch.setattr("urllib.request.urlopen", slow)
    result = runner.invoke(app, ["chat", str(ws)], input="你好\n/exit\n")
    assert result.exit_code == 0
    assert "超时" in result.output


def test_chat_empty_line_is_skipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    calls: list[tuple[str, list[dict[str, str]]]] = []
    monkeypatch.setattr(cli, "_chat_post", recorder(calls))
    result = runner.invoke(app, ["chat", str(ws)], input="\n   \n/exit\n")
    assert result.exit_code == 0
    assert calls == []


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("15", 15.0), ("abc", 60.0), ("0", 60.0), ("-5", 60.0), ("nan", 60.0), ("inf", 60.0)],
)
def test_chat_timeout_env_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raw: str, expected: float
) -> None:
    set_env(monkeypatch)
    monkeypatch.setenv("SYLLAB_TIMEOUT", raw)
    ws = make_course(tmp_path)
    seen: list[float | None] = []

    def fake_urlopen(request: Any, timeout: float | None = None) -> FakeResponse:
        seen.append(timeout)
        return FakeResponse(json.dumps({"choices": [{"message": {"content": "好"}}]}).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    result = runner.invoke(app, ["chat", str(ws)], input="你好\n/exit\n")
    assert result.exit_code == 0
    assert seen == [expected]


def test_chat_model_rejects_spaces_and_blank_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    result = runner.invoke(
        app, ["chat", str(ws), "--model", "   "], input="/model a b\n/model\n/exit\n"
    )
    assert result.exit_code == 0
    assert "不能包含空格" in result.output
    assert "当前模型：deepseek-chat；上一个模型：—；告警：无" in result.output


def test_chat_post_handles_urlerror_bad_url_http_exc_and_bad_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_env(monkeypatch)
    ws = make_course(tmp_path)
    errors: list[Exception] = [
        urllib.error.URLError(f"auth failed {KEY}"),
        http.client.BadStatusLine("BAD"),
        http.client.IncompleteRead(b"part"),
    ]
    for exc in errors:

        def boom(request: Any, timeout: float | None = None, _exc: Exception = exc) -> FakeResponse:
            raise _exc

        monkeypatch.setattr("urllib.request.urlopen", boom)
        result = runner.invoke(app, ["chat", str(ws)], input="你好\n/exit\n")
        assert result.exit_code == 0
        assert "网络错误" in result.output
        assert KEY not in result.output

    monkeypatch.setenv("SYLLAB_API_BASE", "not-a-url")
    result = runner.invoke(app, ["chat", str(ws)], input="你好\n/exit\n")
    assert result.exit_code == 0
    assert "网络错误" in result.output

    monkeypatch.setenv("SYLLAB_API_BASE", "https://api.example.com/v1")
    for raw in (b'{"choices":[]}', b'{"choices":[{"message":{"content":"   "}}]}'):
        monkeypatch.setattr(
            "urllib.request.urlopen", lambda req, timeout=None, _r=raw: FakeResponse(_r)
        )
        result = runner.invoke(app, ["chat", str(ws)], input="你好\n/exit\n")
        assert result.exit_code == 0
        assert "响应" in result.output
