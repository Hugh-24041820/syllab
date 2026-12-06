from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from syllab.cli import app

runner = CliRunner()


def make_course(tmp_path: Path, *, glossary: bool = True) -> Path:
    (tmp_path / "lessons").mkdir()
    (tmp_path / "syllabus.md").write_text(
        "# 计划\n\n- 0001 课程导览\n- 0002 定时器（前置：0001）\n",
        encoding="utf-8",
    )
    if glossary:
        reference = tmp_path / "reference"
        reference.mkdir()
        (reference / "glossary.md").write_text(
            "# 术语表\n\n"
            "| 术语 | 英文/缩写 | 中文 | 一句话解释 | 首次出现 |\n"
            "|---|---|---|---|---|\n"
            "| 定时器 | timer | 定时器 | 按时间计数 | 0002 |\n",
            encoding="utf-8",
        )
    return tmp_path


def test_lesson_prompt_contains_required_sections(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["lesson", "0002", str(course)])

    assert result.exit_code == 0, result.output
    for expected in (
        "0002",
        "定时器",
        "前置",
        "0001",
        "术语",
        "quiz",
        "验收标准",
        "notes-panel.css",
        "notes-panel.js",
    ):
        assert expected in result.output
    assert not list(course.glob("*.html"))
    assert not (course / "review.md").exists()


def test_lesson_rejects_unknown_lesson(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["lesson", "0009", str(course)])

    assert result.exit_code != 0
    assert "找不到第 0009 课" in result.output


def test_lesson_missing_glossary_fails_in_chinese(tmp_path: Path) -> None:
    course = make_course(tmp_path, glossary=False)

    result = runner.invoke(app, ["lesson", "0002", str(course)])

    assert result.exit_code != 0
    assert "glossary.md" in result.output
    assert "缺少" in result.output


def test_lesson_rejects_invalid_number(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["lesson", "2", str(course)])

    assert result.exit_code != 0
    assert "课号必须是 4 位数字" in result.output
