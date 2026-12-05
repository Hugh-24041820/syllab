from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from syllab.cli import app

runner = CliRunner()

GOOD = """<!doctype html>
<html><head><link rel="stylesheet" href="../assets/notes-panel.css"></head>
<body>
<h2>前置概念</h2>
<div class="quiz"><button data-answer="a">A</button></div>
<script src="../assets/notes-panel.js"></script>
</body></html>
"""


def make_course(tmp_path: Path, lessons: dict[str, str]) -> Path:
    (tmp_path / "lessons").mkdir()
    for name, html in lessons.items():
        (tmp_path / "lessons" / name).write_text(html, encoding="utf-8")
    return tmp_path


def invoke(path: Path):
    return runner.invoke(app, ["check", str(path)])


def test_good_course_passes(tmp_path: Path) -> None:
    course = make_course(tmp_path, {"0001-导览.html": GOOD})
    result = invoke(course)
    assert result.exit_code == 0, result.output
    assert "全部通过" in result.output


def test_latex_leftover_fails(tmp_path: Path) -> None:
    course = make_course(tmp_path, {"0001-导览.html": GOOD.replace("前置概念", "前置概念 $x^2$")})
    result = invoke(course)
    assert result.exit_code == 1
    assert "R1" in result.output


def test_missing_notes_panel_fails(tmp_path: Path) -> None:
    html = GOOD.replace('<link rel="stylesheet" href="../assets/notes-panel.css">', "")
    course = make_course(tmp_path, {"0001-导览.html": html})
    result = invoke(course)
    assert result.exit_code == 1
    assert "R2" in result.output


def test_missing_quiz_fails(tmp_path: Path) -> None:
    html = GOOD.replace('<div class="quiz"><button data-answer="a">A</button></div>', "")
    course = make_course(tmp_path, {"0001-导览.html": html})
    result = invoke(course)
    assert result.exit_code == 1
    assert "R3" in result.output


def test_numbering_gap_fails(tmp_path: Path) -> None:
    course = make_course(tmp_path, {"0001-导览.html": GOOD, "0003-跳跃.html": GOOD})
    result = invoke(course)
    assert result.exit_code == 1
    assert "R4" in result.output


def test_forward_reference_fails(tmp_path: Path) -> None:
    html = GOOD.replace("前置概念", "前置概念，详见第 0002 课")
    course = make_course(tmp_path, {"0001-导览.html": html})
    result = invoke(course)
    assert result.exit_code == 1
    assert "R5" in result.output
