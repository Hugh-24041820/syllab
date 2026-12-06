from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from syllab.cli import app

runner = CliRunner()


def make_course(tmp_path: Path, syllabus: str | None = None) -> Path:
    (tmp_path / "lessons").mkdir()
    if syllabus is not None:
        (tmp_path / "syllabus.md").write_text(syllabus, encoding="utf-8")
    return tmp_path


def test_plan_prints_rich_table(tmp_path: Path) -> None:
    course = make_course(
        tmp_path,
        "# 计划\n\n- 0001 课程导览\n- 0002 定时器（前置：0001）\n",
    )

    result = runner.invoke(app, ["plan", str(course)])

    assert result.exit_code == 0, result.output
    assert "课号" in result.output
    assert "0001" in result.output
    assert "课程导览" in result.output
    assert "0002" in result.output
    assert "定时器" in result.output


def test_plan_json_contains_lessons_and_prerequisites(tmp_path: Path) -> None:
    course = make_course(
        tmp_path,
        "- 0001 课程导览\n- 0002 定时器（前置：0001）\n",
    )

    result = runner.invoke(app, ["plan", str(course), "--json"])

    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["course"] == course.name
    assert data["lessons"] == [
        {"number": "0001", "title": "课程导览", "prerequisites": []},
        {"number": "0002", "title": "定时器", "prerequisites": ["0001"]},
    ]


def test_plan_reads_markdown_table(tmp_path: Path) -> None:
    course = make_course(
        tmp_path,
        "# 计划\n\n| 课号 | 主题 | 前置 | 学完证据 |\n|---|---|---|---|\n"
        "| 0001 | 定时器中断 | 无 | 能算初值 |\n"
        "| 0002 | 数码管扫描 | 0001 的节拍 | 能显示六位 |\n",
    )

    result = runner.invoke(app, ["plan", str(course), "--json"])

    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["lessons"] == [
        {"number": "0001", "title": "定时器中断", "prerequisites": []},
        {"number": "0002", "title": "数码管扫描", "prerequisites": ["0001"]},
    ]


def test_plan_missing_syllabus_fails_in_chinese(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["plan", str(course)])

    assert result.exit_code != 0
    assert "syllabus.md" in result.output
    assert "缺少" in result.output


def test_plan_rejects_empty_syllabus(tmp_path: Path) -> None:
    course = make_course(tmp_path, "# 计划\n\n还没有课节。\n")

    result = runner.invoke(app, ["plan", str(course)])

    assert result.exit_code != 0
    assert "没有找到课节" in result.output
