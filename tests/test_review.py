from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from syllab.cli import app

runner = CliRunner()


def make_course(tmp_path: Path) -> Path:
    (tmp_path / "lessons").mkdir()
    return tmp_path


def write_record(course: Path, name: str, content: str) -> None:
    records_dir = course / "records"
    records_dir.mkdir(exist_ok=True)
    (records_dir / name).write_text(content, encoding="utf-8")


def test_review_groups_records_into_three_sections(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    write_record(
        course,
        "0001-开课.md",
        "# 开课记录\n\n- 学会了：目录结构\n- 卡点：课号顺序\n- 下一步：补前置\n",
    )
    write_record(
        course,
        "0002-定时器.md",
        "# 定时器记录\n\n- 学会了：定时器初值\n- 卡点：重装中断\n- 下一步：做跑马灯\n",
    )

    result = runner.invoke(app, ["review", str(course)])

    assert result.exit_code == 0, result.output
    review = (course / "review.md").read_text(encoding="utf-8")
    assert "## 学会了" in review
    assert "## 卡点" in review
    assert "## 下一步" in review
    assert "目录结构" in review
    assert "定时器初值" in review
    assert "重装中断" in review
    assert "做跑马灯" in review


def test_review_without_records_still_generates_file(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["review", str(course)])

    assert result.exit_code == 0, result.output
    review = (course / "review.md").read_text(encoding="utf-8")
    assert "还没有学习记录" in review
    assert "## 学会了" in review
    assert "## 卡点" in review
    assert "## 下一步" in review


def test_review_ignores_headings_and_unrecognized_lines(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    write_record(
        course,
        "0001-开课.md",
        "# 标题\n\n自由发挥的备注\n- 学会了：有效内容\n",
    )

    result = runner.invoke(app, ["review", str(course)])

    assert result.exit_code == 0, result.output
    review = (course / "review.md").read_text(encoding="utf-8")
    assert "有效内容" in review
    assert "自由发挥的备注" not in review
    assert "# 标题" not in review


def test_review_rejects_missing_workspace(tmp_path: Path) -> None:
    result = runner.invoke(app, ["review", str(tmp_path / "missing")])

    assert result.exit_code != 0
    assert "找不到课程工作区" in result.output
