"""`syllab doctor` 与 `syllab setup` 测试（P1-3，规格 docs/setup.md）。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from syllab import cli
from syllab.cli import app

runner = CliRunner()
CHECK_IDS = ["workspace", "notes-dir", "python", "pymupdf", "pptx", "docx", "mineru", "antiword"]
CORE_VERSIONS = {"pymupdf": "1.24.9", "python-pptx": "1.0.2", "python-docx": "1.1.2"}


def make_workspace(tmp_path: Path) -> Path:
    ws = tmp_path / "c51-course"
    (ws / "lessons").mkdir(parents=True)
    (ws / "MISSION.md").write_text("# 目标\n", encoding="utf-8")
    (ws / "syllabus.md").write_text("# 课表\n", encoding="utf-8")
    return ws


def patch_core(monkeypatch: pytest.MonkeyPatch, missing: tuple[str, ...] = ()) -> None:
    versions = {name: ver for name, ver in CORE_VERSIONS.items() if name not in missing}
    monkeypatch.setattr(cli, "_package_version", lambda dist: versions.get(dist))


def patch_tools(
    monkeypatch: pytest.MonkeyPatch,
    *,
    mineru: str | None = None,
    antiword: str | None = None,
    git_antiword: Path | None = None,
    version: str = "0.37",
) -> None:
    monkeypatch.setattr(cli, "find_mineru", lambda: mineru)
    monkeypatch.setattr(cli, "find_antiword", lambda: antiword)
    monkeypatch.setattr(cli, "_find_git_antiword", lambda: git_antiword)
    monkeypatch.setattr(cli, "antiword_version", lambda binary: version)


def doctor_payload(*args: str) -> dict[str, object]:
    result = runner.invoke(app, ["doctor", *args, "--json"])
    return json.loads(result.output)


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------


def test_doctor_all_ok(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = make_workspace(tmp_path)
    (ws / ".notes").mkdir()
    patch_core(monkeypatch)
    patch_tools(monkeypatch, mineru="/opt/mineru/bin/mineru", antiword="/usr/bin/antiword")

    result = runner.invoke(app, ["doctor", str(ws)])

    assert result.exit_code == 0, result.output
    assert "共 8 项" in result.output
    assert "0 缺失" in result.output
    assert "ok" in result.output


def test_doctor_json_structure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = make_workspace(tmp_path)
    (ws / ".notes").mkdir()
    patch_core(monkeypatch)
    patch_tools(monkeypatch, mineru="/opt/mineru/bin/mineru", antiword="/usr/bin/antiword")

    result = runner.invoke(app, ["doctor", str(ws), "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["ok"] is True
    assert payload["workspace"] == "c51-course"
    checks = payload["checks"]
    assert [check["id"] for check in checks] == CHECK_IDS
    assert {check["status"] for check in checks} <= {"ok", "missing", "warn"}
    assert set(checks[0]) == {"id", "status", "detail", "fix"}


def test_doctor_missing_core_package_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = make_workspace(tmp_path)
    (ws / ".notes").mkdir()
    patch_core(monkeypatch, missing=("pymupdf",))
    patch_tools(monkeypatch, mineru="/opt/mineru", antiword="/usr/bin/antiword")

    result = runner.invoke(app, ["doctor", str(ws), "--json"])

    assert result.exit_code == 1, result.output
    payload = json.loads(result.output)
    assert payload["ok"] is False
    row = next(check for check in payload["checks"] if check["id"] == "pymupdf")
    assert row["status"] == "missing"
    assert row["fix"] == "syllab setup --group core"


def test_doctor_workspace_missing_exits_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    patch_core(monkeypatch)
    patch_tools(monkeypatch)

    result = runner.invoke(app, ["doctor", str(tmp_path)])

    assert result.exit_code == 1, result.output
    assert "workspace" in result.output
    assert "缺失" in result.output


def test_doctor_unknown_workspace_exits_2(tmp_path: Path) -> None:
    result = runner.invoke(app, ["doctor", str(tmp_path / "missing")])

    assert result.exit_code == 2
    assert "工作区不存在" in result.output


def test_doctor_notes_dir_warn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = make_workspace(tmp_path)
    patch_core(monkeypatch)
    patch_tools(monkeypatch, mineru="/opt/mineru", antiword="/usr/bin/antiword")

    payload = doctor_payload(str(ws))

    row = next(check for check in payload["checks"] if check["id"] == "notes-dir")
    assert row["status"] == "warn"
    assert ".notes/" in row["detail"]


def test_doctor_git_antiword_warn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = make_workspace(tmp_path)
    git_binary = tmp_path / "Git" / "mingw64" / "bin" / "antiword.exe"
    git_binary.parent.mkdir(parents=True)
    git_binary.write_bytes(b"")
    patch_core(monkeypatch)
    patch_tools(monkeypatch, git_antiword=git_binary)

    result = runner.invoke(app, ["doctor", str(ws), "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    row = next(check for check in payload["checks"] if check["id"] == "antiword")
    assert row["status"] == "warn"
    assert "Git" in row["detail"]
    assert "legacy-doc" in row["fix"]

    human = runner.invoke(app, ["doctor", str(ws)])
    assert "Git for Windows 自带 antiword" in human.output
    assert "setx SYLLAB_ANTIWORD" in human.output
    assert git_binary.name in human.output


def test_doctor_does_not_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = make_workspace(tmp_path)
    patch_core(monkeypatch)
    patch_tools(monkeypatch, mineru="/opt/mineru", antiword="/usr/bin/antiword")
    before = sorted(path.name for path in ws.rglob("*"))

    runner.invoke(app, ["doctor", str(ws)])

    after = sorted(path.name for path in ws.rglob("*"))
    assert before == after


# ---------------------------------------------------------------------------
# setup
# ---------------------------------------------------------------------------


def test_setup_list_shows_three_groups(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_core(monkeypatch)
    patch_tools(monkeypatch)

    result = runner.invoke(app, ["setup", "--list"])

    assert result.exit_code == 0, result.output
    for group in ("core", "ocr", "legacy-doc"):
        assert group in result.output
    assert "已装" in result.output
    assert "缺" in result.output


def test_setup_dry_run_core_prints_pip(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_core(monkeypatch, missing=("pymupdf",))
    patch_tools(monkeypatch)
    monkeypatch.setattr(cli, "_pip_available", lambda: True)
    monkeypatch.setattr(
        cli, "_run_command", lambda argv: pytest.fail(f"--dry-run 不应执行命令：{argv}")
    )

    result = runner.invoke(app, ["setup", "--dry-run", "--group", "core"])

    assert result.exit_code == 0, result.output
    assert "pip install pymupdf" in result.output
    assert "--dry-run" in result.output


def test_setup_defaults_to_core(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_core(monkeypatch, missing=("python-pptx",))
    patch_tools(monkeypatch)
    monkeypatch.setattr(cli, "_pip_available", lambda: True)

    result = runner.invoke(app, ["setup", "--dry-run"])

    assert result.exit_code == 0, result.output
    assert "core（" in result.output
    assert "python-pptx" in result.output


def test_setup_unknown_group_exits_2(monkeypatch: pytest.MonkeyPatch) -> None:
    result = runner.invoke(app, ["setup", "--group", "nope"])

    assert result.exit_code == 2
    assert "未知工具组" in result.output


def test_setup_cancel_does_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_core(monkeypatch, missing=("pymupdf",))
    patch_tools(monkeypatch)
    monkeypatch.setattr(cli, "_pip_available", lambda: True)
    calls: list[list[str]] = []
    monkeypatch.setattr(cli, "_run_command", lambda argv: calls.append(argv) or 0)

    result = runner.invoke(app, ["setup", "--group", "core"], input="n\n")

    assert result.exit_code == 0, result.output
    assert "已取消" in result.output
    assert calls == []


def test_setup_confirm_yes_installs(monkeypatch: pytest.MonkeyPatch) -> None:
    state: dict[str, str] = {}
    monkeypatch.setattr(cli, "_package_version", lambda dist: state.get(dist))
    patch_tools(monkeypatch)
    monkeypatch.setattr(cli, "_pip_available", lambda: True)
    calls: list[list[str]] = []

    def fake_run(argv: list[str]) -> int:
        calls.append(argv)
        state.update(CORE_VERSIONS)
        return 0

    monkeypatch.setattr(cli, "_run_command", fake_run)

    result = runner.invoke(app, ["setup", "--group", "core"], input="y\n")

    assert result.exit_code == 0, result.output
    assert calls and calls[0][1:4] == ["-m", "pip", "install"]
    assert set(calls[0][4:]) == {"pymupdf", "python-pptx", "python-docx"}
    assert "core 已装" in result.output


def test_setup_yes_skips_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    state: dict[str, str] = {}
    monkeypatch.setattr(cli, "_package_version", lambda dist: state.get(dist))
    patch_tools(monkeypatch)
    monkeypatch.setattr(cli, "_pip_available", lambda: True)
    calls: list[list[str]] = []

    def fake_run(argv: list[str]) -> int:
        calls.append(argv)
        state.update(CORE_VERSIONS)
        return 0

    monkeypatch.setattr(cli, "_run_command", fake_run)

    result = runner.invoke(app, ["setup", "--group", "core", "--yes"], input="")

    assert result.exit_code == 0, result.output
    assert calls
    assert "执行以上命令" not in result.output


def test_setup_ocr_plan_warns_about_model(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_tools(monkeypatch, mineru=None)
    monkeypatch.setattr(cli, "_pip_available", lambda: True)

    result = runner.invoke(app, ["setup", "--dry-run", "--group", "ocr"])

    assert result.exit_code == 0, result.output
    assert "GB 级" in result.output
    assert "首次运行会下载模型" in result.output
    assert "SYLLAB_MINERU" in result.output


def test_setup_uv_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_core(monkeypatch, missing=("pymupdf",))
    patch_tools(monkeypatch)
    monkeypatch.setattr(cli, "_pip_available", lambda: False)
    monkeypatch.setattr(
        cli.shutil, "which", lambda name: "C:/tools/uv.exe" if name == "uv" else None
    )

    result = runner.invoke(app, ["setup", "--dry-run", "--group", "core"])

    assert result.exit_code == 0, result.output
    assert "uv.exe pip install" in result.output
    assert "--python" in result.output


def test_setup_without_pip_or_uv_exits_1(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_core(monkeypatch, missing=("pymupdf",))
    patch_tools(monkeypatch)
    monkeypatch.setattr(cli, "_pip_available", lambda: False)
    monkeypatch.setattr(cli.shutil, "which", lambda name: None)

    result = runner.invoke(app, ["setup", "--group", "core", "--yes"])

    assert result.exit_code == 1, result.output
    assert "没有找到 pip" in result.output
    assert "pip install pymupdf" in result.output


def test_setup_install_failure_exits_1(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_core(monkeypatch, missing=("pymupdf",))
    patch_tools(monkeypatch)
    monkeypatch.setattr(cli, "_pip_available", lambda: True)
    monkeypatch.setattr(cli, "_run_command", lambda argv: 1)

    result = runner.invoke(app, ["setup", "--group", "core", "--yes"])

    assert result.exit_code == 1, result.output
    assert "失败" in result.output


def test_setup_legacy_doc_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_tools(monkeypatch, antiword="/usr/bin/antiword")
    calls: list[list[str]] = []
    monkeypatch.setattr(cli, "_run_command", lambda argv: calls.append(argv) or 0)

    result = runner.invoke(app, ["setup", "--group", "legacy-doc", "--yes"])

    assert result.exit_code == 0, result.output
    assert "已就绪" in result.output
    assert calls == []


def test_setup_legacy_doc_sets_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    git_binary = tmp_path / "Git" / "mingw64" / "bin" / "antiword.exe"
    git_binary.parent.mkdir(parents=True)
    git_binary.write_bytes(b"")
    patch_tools(monkeypatch, git_antiword=git_binary)
    monkeypatch.setattr(cli, "_is_windows", lambda: True)
    calls: list[list[str]] = []
    monkeypatch.setattr(cli, "_run_command", lambda argv: calls.append(argv) or 0)

    result = runner.invoke(app, ["setup", "--group", "legacy-doc", "--yes"])

    assert result.exit_code == 0, result.output
    assert calls == [["setx", "SYLLAB_ANTIWORD", str(git_binary)]]
    assert "新开终端生效" in result.output


def test_setup_legacy_doc_setx_failure_prints_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    git_binary = tmp_path / "Git" / "mingw64" / "bin" / "antiword.exe"
    git_binary.parent.mkdir(parents=True)
    git_binary.write_bytes(b"")
    patch_tools(monkeypatch, git_antiword=git_binary)
    monkeypatch.setattr(cli, "_is_windows", lambda: True)
    monkeypatch.setattr(cli, "_run_command", lambda argv: 1)

    result = runner.invoke(app, ["setup", "--group", "legacy-doc", "--yes"])

    assert result.exit_code == 1, result.output
    assert "setx 失败" in result.output
    assert "setx SYLLAB_ANTIWORD" in result.output


def test_setup_legacy_doc_prints_platform_hints(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_tools(monkeypatch)

    result = runner.invoke(app, ["setup", "--group", "legacy-doc", "--yes"])

    assert result.exit_code == 0, result.output
    assert "apt-get install" in result.output
    assert "brew install" in result.output
    assert "pacman -S antiword" in result.output
