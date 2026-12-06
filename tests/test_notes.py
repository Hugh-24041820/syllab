from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from syllab.cli import app

runner = CliRunner()


def make_course(tmp_path: Path) -> Path:
    (tmp_path / "lessons").mkdir()
    return tmp_path


def write_notes(course: Path, name: str, rows: list[dict[str, object]]) -> None:
    notes_dir = course / ".notes"
    notes_dir.mkdir(exist_ok=True)
    content = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    (notes_dir / name).write_text(content + "\n", encoding="utf-8")


def test_notes_groups_by_lesson_number(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    write_notes(
        course,
        "0001-导览.jsonl",
        [
            {"lesson": "0001", "text": "问题一"},
            {"lesson": "0002", "text": "问题二"},
            {"lesson": "0001", "text": "问题三"},
        ],
    )

    result = runner.invoke(app, ["notes", str(course)])

    assert result.exit_code == 0, result.output
    assert "课号" in result.output
    assert "笔记条数" in result.output
    assert "0001" in result.output
    assert "0002" in result.output


def test_notes_json_reports_counts(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    write_notes(
        course,
        "0001-导览.jsonl",
        [
            {"lesson": "0002", "text": "问题一"},
            {"lesson": "0002", "text": "问题二"},
        ],
    )

    result = runner.invoke(app, ["notes", str(course), "--json"])

    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["total"] == 2
    assert data["lessons"] == [{"number": "0002", "count": 2}]


def test_notes_missing_directory_is_empty_success(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["notes", str(course), "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"course": course.name, "total": 0, "lessons": []}


def test_notes_invalid_json_fails_in_chinese(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    notes_dir = course / ".notes"
    notes_dir.mkdir()
    (notes_dir / "0001-导览.jsonl").write_text(
        '{"lesson": "0001", "text": "问题"}\nnot-json\n', encoding="utf-8"
    )

    result = runner.invoke(app, ["notes", str(course)])

    assert result.exit_code != 0
    assert "JSON" in result.output
    assert "0001-导览.jsonl" in result.output
