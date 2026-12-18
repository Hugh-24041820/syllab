from __future__ import annotations

import json
import re
import socket
from pathlib import Path

from typer.testing import CliRunner

from syllab.cli import app

runner = CliRunner()
UUID4_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


def make_course(tmp_path: Path) -> Path:
    (tmp_path / "lessons").mkdir()
    return tmp_path


def write_lines(path: Path, lines: list[object]) -> Path:
    rows = [row if isinstance(row, str) else json.dumps(row, ensure_ascii=False) for row in lines]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def read_rows(course: Path, name: str = "0001.jsonl") -> list[dict[str, object]]:
    path = course / ".notes" / name
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def make_queue_note(**overrides: object) -> dict[str, object]:
    note: dict[str, object] = {
        "ts": "2026-12-18T13:40:00.000Z",
        "lesson": "0001",
        "page": "0001-课程导览.html",
        "anchor": "离线",
        "quote": "",
        "note": "离线暂存的一条",
        "synced": False,
    }
    note.update(overrides)
    return note


def test_notes_import_saves_normalized_rows(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    queue = write_lines(
        tmp_path / "0001-queue.jsonl",
        [
            make_queue_note(),
            {
                "v": 2,
                "id": "7c1b0a9e-4d2f-4e0b-9a3c-1f2e3d4c5b6a",
                "lesson": "0001",
                "page": "0001-课程导览.html",
                "anchor": "定时器",
                "quote": "TMOD 的高 4 位",
                "note": "排布为什么是反的？",
                "ts": "2026-12-18T13:41:00.000Z",
                "source": "page",
                "synced": False,
            },
        ],
    )

    result = runner.invoke(
        app, ["notes", "import", str(queue), "--workspace", str(course), "--json"]
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload == {"saved": 2, "skipped": 0, "duplicate": 0, "errors": []}
    rows = read_rows(course)
    assert len(rows) == 2
    assert all(row["v"] == 2 and row["synced"] is True for row in rows)
    assert all(row["id"] for row in rows)
    assert rows[0]["source"] == "page"


def test_notes_import_missing_id_gets_uuid4(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    queue = write_lines(tmp_path / "0001-queue.jsonl", [make_queue_note()])

    result = runner.invoke(app, ["notes", "import", str(queue), "--workspace", str(course)])

    assert result.exit_code == 0, result.output
    rows = read_rows(course)
    assert UUID4_RE.match(str(rows[0]["id"]))


def test_notes_import_lesson_falls_back_to_filename(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    queue = write_lines(tmp_path / "0007-queue.jsonl", [{"note": "文件名补课号", "synced": False}])

    result = runner.invoke(app, ["notes", "import", str(queue), "--workspace", str(course)])

    assert result.exit_code == 0, result.output
    rows = read_rows(course, "0007.jsonl")
    assert rows[0]["lesson"] == "0007"
    assert rows[0]["v"] == 2


def test_notes_import_accepts_utf8_bom(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    queue = tmp_path / "0001-bom.jsonl"
    row = json.dumps(make_queue_note(note="PowerShell BOM"), ensure_ascii=False) + "\n"
    queue.write_bytes(b"\xef\xbb\xbf" + row.encode("utf-8"))

    result = runner.invoke(
        app, ["notes", "import", str(queue), "--workspace", str(course), "--json"]
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"saved": 1, "skipped": 0, "duplicate": 0, "errors": []}
    assert read_rows(course)[0]["note"] == "PowerShell BOM"


def test_notes_import_is_idempotent(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    fixed_id = "7c1b0a9e-4d2f-4e0b-9a3c-1f2e3d4c5b6a"
    queue = write_lines(
        tmp_path / "queue.jsonl",
        [
            make_queue_note(**{"id": fixed_id}),
            make_queue_note(note="第二条", ts="2026-12-18T13:41:00.000Z"),
        ],
    )

    first = runner.invoke(app, ["notes", "import", str(queue), "--workspace", str(course)])
    second = runner.invoke(
        app, ["notes", "import", str(queue), "--workspace", str(course), "--json"]
    )

    assert first.exit_code == 0, first.output
    assert second.exit_code == 0, second.output
    payload = json.loads(second.output)
    assert payload["saved"] == 0
    assert payload["duplicate"] == 2
    assert payload["skipped"] == 2
    assert len(read_rows(course)) == 2


def test_notes_import_skips_invalid_lines_and_exits_1(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    queue = write_lines(
        tmp_path / "0001-queue.jsonl",
        [
            make_queue_note(note="合法的一条"),
            "",
            make_queue_note(note="   "),
            [1, 2, 3],
            "not-json",
        ],
    )

    result = runner.invoke(
        app, ["notes", "import", str(queue), "--workspace", str(course), "--json"]
    )

    assert result.exit_code == 1, result.output
    payload = json.loads(result.output)
    assert payload["saved"] == 1
    assert payload["duplicate"] == 0
    assert payload["skipped"] == 3
    assert len(payload["errors"]) == 3
    assert payload["errors"][0].startswith("第 3 行：")
    assert payload["errors"][1].startswith("第 4 行：")
    assert payload["errors"][2].startswith("第 5 行：")
    assert len(read_rows(course)) == 1


def test_notes_import_human_output_counts(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    queue = write_lines(tmp_path / "0001-queue.jsonl", [make_queue_note(), "not-json"])

    result = runner.invoke(app, ["notes", "import", str(queue), "--workspace", str(course)])

    assert result.exit_code == 1, result.output
    assert "已导入 1 条，跳过 1 条（重复 0 条）" in result.output
    assert "第 2 行" in result.output


def test_notes_import_missing_file_exits_2(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(
        app, ["notes", "import", str(tmp_path / "missing.jsonl"), "--workspace", str(course)]
    )

    assert result.exit_code == 2, result.output
    assert "文件不存在" in result.output


def test_notes_import_invalid_workspace_exits_2(tmp_path: Path) -> None:
    queue = write_lines(tmp_path / "0001-queue.jsonl", [make_queue_note()])

    result = runner.invoke(
        app, ["notes", "import", str(queue), "--workspace", str(tmp_path / "missing")]
    )

    assert result.exit_code == 2, result.output
    assert "找不到课程工作区" in result.output


def test_notes_import_without_file_is_usage_error(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["notes", "import", "--workspace", str(course)])

    assert result.exit_code == 2, result.output
    assert "用法" in result.output


def test_notes_summary_json_stays_compatible(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    notes_dir = course / ".notes"
    notes_dir.mkdir()
    (notes_dir / "0001.jsonl").write_text(
        json.dumps({"lesson": "0001", "text": "问题"}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["notes", str(course), "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "course": course.name,
        "total": 1,
        "lessons": [{"number": "0001", "count": 1}],
    }


def test_notes_summary_accepts_workspace_option(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["notes", "--workspace", str(course), "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"course": course.name, "total": 0, "lessons": []}


def write_note_rows(course: Path, rows: list[dict[str, object]]) -> None:
    notes_dir = course / ".notes"
    notes_dir.mkdir(exist_ok=True)
    text = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    (notes_dir / "0001.jsonl").write_text(text + "\n", encoding="utf-8")


def make_note_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "v": 2,
        "id": "7c1b0a9e-4d2f-4e0b-9a3c-1f2e3d4c5b6a",
        "lesson": "0001",
        "page": "0001-课程导览.html",
        "anchor": "",
        "quote": "",
        "note": "正文",
        "ts": "2026-12-18T13:30:00.000Z",
        "source": "page",
        "synced": True,
    }
    row.update(overrides)
    return row


def test_review_appends_notes_sorted_and_truncated(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    long_quote = "选" * 45
    long_note = "记" * 90
    write_note_rows(
        course,
        [
            make_note_row(id="b", lesson="0002", note="第二条", ts="2026-12-18T13:31:00.000Z"),
            make_note_row(
                id="a",
                lesson="0001",
                quote=long_quote,
                note=long_note,
                ts="2026-12-18T13:30:00.000Z",
            ),
        ],
    )

    result = runner.invoke(app, ["review", str(course)])

    assert result.exit_code == 0, result.output
    review = (course / "review.md").read_text(encoding="utf-8")
    assert "## 笔记" in review
    first_line = f"- [0001] “{'选' * 40}…” → {'记' * 80}…"
    assert first_line in review
    assert review.index("0001]") < review.index("0002]")
    assert "- [0002] → 第二条" in review


def test_review_collapses_multiline_note_and_quote(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    write_note_rows(
        course,
        [make_note_row(quote="第一行\n第二行", note="问题\n## 伪造标题")],
    )

    result = runner.invoke(app, ["review", str(course)])

    assert result.exit_code == 0, result.output
    review = (course / "review.md").read_text(encoding="utf-8")
    assert "- [0001] “第一行 第二行” → 问题 ## 伪造标题" in review
    assert "\n## 伪造标题" not in review


def test_review_notes_quote_empty_has_no_quote_segment(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    write_note_rows(course, [make_note_row(note="只有正文")])

    result = runner.invoke(app, ["review", str(course)])

    assert result.exit_code == 0, result.output
    review = (course / "review.md").read_text(encoding="utf-8")
    assert "- [0001] → 只有正文" in review


def test_review_without_notes_shows_none(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(app, ["review", str(course)])

    assert result.exit_code == 0, result.output
    review = (course / "review.md").read_text(encoding="utf-8")
    assert "## 笔记" in review
    assert "- 暂无。" in review


def test_review_corrupt_notes_exits_2(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    notes_dir = course / ".notes"
    notes_dir.mkdir()
    (notes_dir / "0001.jsonl").write_text("not-json\n", encoding="utf-8")

    result = runner.invoke(app, ["review", str(course)])

    assert result.exit_code == 2, result.output
    assert "笔记 JSON 格式错误" in result.output


def test_export_renders_review_page_and_index_link(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    (course / "lessons" / "0001-课程导览.html").write_text(
        "<title>课程导览</title>", encoding="utf-8"
    )
    (course / "review.md").write_text(
        "# 复习清单 · c51-course\n\n## 卡点\n\n- 定时器 <初值> 怎么算\n",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["export", str(course)])

    assert result.exit_code == 0, result.output
    index_html = (course / "site" / "index.html").read_text(encoding="utf-8")
    review_html = (course / "site" / "review.html").read_text(encoding="utf-8")
    assert 'href="review.html"' in index_html
    assert "复习清单" in index_html
    assert "← 返回首页" in review_html
    assert 'href="./index.html"' in review_html
    assert "<h1>复习清单 · c51-course</h1>" in review_html
    assert "<h2>卡点</h2>" in review_html
    assert "<li>定时器 &lt;初值&gt; 怎么算</li>" in review_html


def test_export_escapes_lesson_title(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    (course / "lessons" / "0001-课程导览.html").write_text(
        "<title>T & <script>x</script></title>", encoding="utf-8"
    )

    result = runner.invoke(app, ["export", str(course)])

    assert result.exit_code == 0, result.output
    index_html = (course / "site" / "index.html").read_text(encoding="utf-8")
    assert "<script>x</script>" not in index_html
    assert "T &amp; &lt;script&gt;x&lt;/script&gt;" in index_html


def test_export_without_review_md_shows_hint(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    (course / "lessons" / "0001-课程导览.html").write_text(
        "<title>课程导览</title>", encoding="utf-8"
    )

    result = runner.invoke(app, ["export", str(course)])

    assert result.exit_code == 0, result.output
    review_html = (course / "site" / "review.html").read_text(encoding="utf-8")
    assert "还没有 review.md，先运行" in review_html
    assert "syllab review" in review_html


def test_serve_rejects_non_loopback_host(tmp_path: Path) -> None:
    course = make_course(tmp_path)

    result = runner.invoke(
        app, ["serve", "--workspace", str(course), "--host", "0.0.0.0", "--port", "0"]
    )

    assert result.exit_code == 2, result.output
    assert "只允许本机地址" in result.output


def test_serve_rejects_port_in_use(tmp_path: Path) -> None:
    course = make_course(tmp_path)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()
        port = int(holder.getsockname()[1])

        result = runner.invoke(app, ["serve", "--workspace", str(course), "--port", str(port)])

    assert result.exit_code == 2, result.output
    assert "已被占用" in result.output
    assert f"--port {port + 1}" in result.output
