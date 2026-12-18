"""`syllab init` 的 MCP 接入模板测试（P3-2）。"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from syllab import cli
from syllab.cli import app

runner = CliRunner()


def make_workspace(tmp_path: Path) -> Path:
    result = runner.invoke(app, ["init", "c51", "--path", str(tmp_path)])
    assert result.exit_code == 0, result.output
    return tmp_path / "c51-course"


def test_init_writes_mcp_json(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    template = ws / ".mcp.json"
    assert template.is_file()
    text = template.read_text(encoding="utf-8")
    assert "{{COURSE}}" not in text
    payload = json.loads(text)
    server = payload["mcpServers"]["syllab"]
    assert server["command"] == "syllab"
    assert server["args"] == ["mcp", "."]


def test_mcp_json_is_managed_root_file() -> None:
    assert ".mcp.json" in cli._MANAGED_ROOT_FILES


def test_import_skips_workspace_mcp_json(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    resources = ws / "RESOURCES.md"
    before = resources.read_text(encoding="utf-8")

    result = runner.invoke(app, ["import", str(ws / ".mcp.json"), "--workspace", str(ws)])

    assert result.exit_code == 2, result.output
    assert "没有可导入的文件" in result.output
    assert resources.read_text(encoding="utf-8") == before
    assert not (ws / "resources" / "raw" / ".mcp.json").exists()
