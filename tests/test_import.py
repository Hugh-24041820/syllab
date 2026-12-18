"""`syllab import` 命令测试（P0-3）。"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from syllab import cli
from syllab.cli import app
from syllab.importers import ocr as ocr_adapter

runner = CliRunner()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "import"
STATUSES = {"已转换", "待处理", "需 OCR"}
HEADER = ["资料", "类型", "来源", "转换工具+版本", "状态", "用途", "SHA-256"]


def make_workspace(tmp_path: Path) -> Path:
    result = runner.invoke(app, ["init", "c51", "--path", str(tmp_path)])
    assert result.exit_code == 0, result.output
    return tmp_path / "c51-course"


def make_inbox(tmp_path: Path, names: list[str], *, folder: str = "inbox") -> Path:
    inbox = tmp_path / folder
    inbox.mkdir(exist_ok=True)
    for name in names:
        shutil.copy2(FIXTURES / name, inbox / name)
    return inbox


def parse_import_rows(ws: Path) -> list[list[str]]:
    text = (ws / "RESOURCES.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    start = lines.index("## 导入资料")
    rows: list[list[str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("## "):
            break
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells == HEADER or all(set(cell) <= {"-", ":"} for cell in cells):
            continue
        rows.append(cells)
    return rows


def row_by_name(rows: list[list[str]], name: str) -> list[str]:
    matches = [row for row in rows if row[2].endswith(f"/{name}")]
    assert len(matches) == 1, rows
    return matches[0]


def test_init_template_has_resources_schema_v2(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    assert (ws / "resources" / "raw" / ".gitkeep").is_file()
    assert (ws / "resources" / "md" / ".gitkeep").is_file()
    text = (ws / "RESOURCES.md").read_text(encoding="utf-8")
    assert "> schema: 2" in text
    assert "## 导入资料" in text
    assert "| " + " | ".join(HEADER) + " |" in text
    assert "{{COURSE}}" not in text
    # 旧人工表保留
    assert "| 课程课件 |" in text


def test_import_converts_routes_and_registers_rows(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["text-layer.pdf", "slides.pptx", "image.png"])

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert result.exit_code == 1, result.output
    assert "已转换 text-layer.pdf" in result.output
    assert "已转换 slides.pptx" in result.output
    assert "待处理 image.png" in result.output
    assert "共 3 个" in result.output

    raw = ws / "resources" / "raw"
    assert sorted(p.name for p in raw.iterdir() if p.name != ".gitkeep") == [
        "image.png",
        "slides.pptx",
        "text-layer.pdf",
    ]
    md_dir = ws / "resources" / "md"
    assert (md_dir / "text-layer.md").is_file()
    assert (md_dir / "slides.md").is_file()

    slides_md = (md_dir / "slides.md").read_text(encoding="utf-8")
    first_line = slides_md.splitlines()[0]
    sha = hashlib.sha256((FIXTURES / "slides.pptx").read_bytes()).hexdigest()
    assert first_line.startswith('<!-- syllab:import source="resources/raw/slides.pptx"')
    assert f'sha256="{sha}"' in first_line
    assert 'tool="python-pptx ' in first_line
    assert 'status="已转换"' in first_line
    assert re.search(r'converted="\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}"', first_line)
    assert "课谱导入测试 · 幻灯片一" in slides_md

    resources_text = (ws / "RESOURCES.md").read_text(encoding="utf-8")
    assert "|---|---|---|---|---|---|---|" in resources_text
    rows = parse_import_rows(ws)
    assert len(rows) == 3
    for row in rows:
        assert len(row) == 7
        assert all(row), row
        assert row[4] in STATUSES
        assert re.fullmatch(r"[0-9a-f]{64}", row[6])
        assert row[5] == "待补充"

    text_pdf = row_by_name(rows, "text-layer.pdf")
    assert text_pdf[0] == "text-layer"
    assert text_pdf[1] == "PDF"
    assert text_pdf[2] == "resources/raw/text-layer.pdf"
    assert text_pdf[3].startswith("pymupdf ")
    assert text_pdf[4] == "已转换"
    assert text_pdf[6] == hashlib.sha256((FIXTURES / "text-layer.pdf").read_bytes()).hexdigest()

    slides = row_by_name(rows, "slides.pptx")
    assert slides[1] == "PPTX"
    assert slides[3].startswith("python-pptx ")
    assert slides[4] == "已转换"

    image = row_by_name(rows, "image.png")
    assert image[1] == "未知"
    assert image[3] == "—"
    assert image[4] == "待处理"


def test_import_bad_file_does_not_abort_batch(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["broken.pdf", "slides.pptx"])

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert result.exit_code == 1, result.output
    assert "待处理 broken.pdf" in result.output
    assert "已转换 slides.pptx" in result.output
    assert (ws / "resources" / "md" / "slides.md").is_file()
    rows = parse_import_rows(ws)
    assert len(rows) == 2
    broken = row_by_name(rows, "broken.pdf")
    assert broken[1] == "PDF"
    assert broken[3] == "—"
    assert broken[4] == "待处理"
    assert "待处理 broken.pdf → " in result.output


def test_import_rerun_is_idempotent_and_skips(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["text-layer.pdf", "slides.pptx"])

    first = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])
    assert first.exit_code == 0, first.output
    resources_before = (ws / "RESOURCES.md").read_text(encoding="utf-8")
    md_before = (ws / "resources" / "md" / "slides.md").read_text(encoding="utf-8")
    rows_before = parse_import_rows(ws)
    assert len(rows_before) == 2

    second = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert second.exit_code == 0, second.output
    assert "跳过" in second.output
    assert len(parse_import_rows(ws)) == 2
    assert (ws / "RESOURCES.md").read_text(encoding="utf-8") == resources_before
    assert (ws / "resources" / "md" / "slides.md").read_text(encoding="utf-8") == md_before


def test_import_reconverts_when_md_deleted(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["plain.md"])
    first = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])
    assert first.exit_code == 0, first.output
    md = ws / "resources" / "md" / "plain.md"
    md.unlink()

    second = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert second.exit_code == 0, second.output
    assert md.is_file()
    assert md.read_text(encoding="utf-8").splitlines()[0].startswith("<!-- syllab:import ")
    assert len(parse_import_rows(ws)) == 1


def test_import_retries_pending_in_place_and_keeps_purpose(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["image.png"])
    first = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])
    assert first.exit_code == 1, first.output
    resources = ws / "RESOURCES.md"
    text = resources.read_text(encoding="utf-8")
    resources.write_text(text.replace("| 待补充 |", "| 示意图 |"), encoding="utf-8")

    second = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert second.exit_code == 1, second.output
    rows = parse_import_rows(ws)
    assert len(rows) == 1
    assert rows[0][4] == "待处理"
    assert rows[0][5] == "示意图"


def test_import_same_name_different_content_keeps_old_file(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    first_dir.mkdir()
    second_dir.mkdir()
    (first_dir / "note.txt").write_text("第一版内容\n", encoding="utf-8")
    (second_dir / "note.txt").write_text("第二版内容\n", encoding="utf-8")

    r1 = runner.invoke(app, ["import", str(first_dir), "--workspace", str(ws)])
    assert r1.exit_code == 0, r1.output
    r2 = runner.invoke(app, ["import", str(second_dir), "--workspace", str(ws)])

    assert r2.exit_code == 0, r2.output
    sha2 = hashlib.sha256((second_dir / "note.txt").read_bytes()).hexdigest()
    raw = ws / "resources" / "raw"
    assert (raw / "note.txt").read_bytes() == (first_dir / "note.txt").read_bytes()
    assert (raw / f"note.{sha2[:8]}.txt").read_bytes() == (second_dir / "note.txt").read_bytes()
    rows = parse_import_rows(ws)
    assert len(rows) == 2
    assert {row[2] for row in rows} == {
        "resources/raw/note.txt",
        f"resources/raw/note.{sha2[:8]}.txt",
    }


def test_import_offline_flag_runs_without_model(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["plain.md", "note.txt"])

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws), "--offline"])

    assert result.exit_code == 0, result.output
    assert (ws / "resources" / "md" / "plain.md").is_file()
    assert (ws / "resources" / "md" / "note.md").is_file()


def test_import_json_output(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["plain.md", "broken.pdf"])

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws), "--json"])

    assert result.exit_code == 1, result.output
    data = json.loads(result.output)
    assert isinstance(data, list) and len(data) == 2
    for item in data:
        assert set(item) == {"source", "type", "tool", "status", "md", "reason", "sha256"}
    plain = next(item for item in data if item["source"] == "resources/raw/plain.md")
    assert plain["type"] == "MD"
    assert plain["tool"] == "内置"
    assert plain["status"] == "已转换"
    assert plain["md"] == "resources/md/plain.md"
    assert re.fullmatch(r"[0-9a-f]{64}", plain["sha256"])
    broken = next(item for item in data if item["source"] == "resources/raw/broken.pdf")
    assert broken["status"] == "待处理"
    assert broken["md"] is None
    assert broken["reason"]


def test_import_usage_errors_exit_2(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    missing_input = runner.invoke(
        app, ["import", str(tmp_path / "missing.pdf"), "--workspace", str(ws)]
    )
    assert missing_input.exit_code == 2
    assert "不存在" in missing_input.output

    missing_ws = runner.invoke(
        app,
        ["import", str(FIXTURES / "plain.md"), "--workspace", str(tmp_path / "nowhere")],
    )
    assert missing_ws.exit_code == 2


def test_import_lock_timeout_exits_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["plain.md"])
    (ws / "RESOURCES.md.lock").write_text("locked", encoding="utf-8")
    monkeypatch.setattr(cli, "_RESOURCES_LOCK_TIMEOUT", 0.05)

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert result.exit_code == 2
    assert "RESOURCES.md.lock" in result.output


def test_import_offline_skips_mineru_for_scanned_pdf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["scanned.pdf"])

    def fail_find() -> str | None:
        raise AssertionError("--offline 不应查找 MinerU")

    def fail_run(*args: object, **kwargs: object) -> str:
        raise AssertionError("--offline 不应执行 MinerU")

    monkeypatch.setattr(ocr_adapter, "find_mineru", fail_find)
    monkeypatch.setattr(ocr_adapter, "run_mineru", fail_run)

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws), "--offline"])

    assert result.exit_code == 1, result.output
    assert "需 OCR scanned.pdf" in result.output
    assert "--offline" in result.output
    row = row_by_name(parse_import_rows(ws), "scanned.pdf")
    assert row[1] == "扫描PDF"
    assert row[3] == "—"
    assert row[4] == "需 OCR"
    assert not (ws / "resources" / "md" / "scanned.md").exists()


def test_import_scanned_pdf_uses_mineru_without_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["scanned.pdf"])
    calls: list[str] = []

    def fake_find() -> str:
        calls.append("find_mineru")
        return "/fake/mineru"

    monkeypatch.setattr(ocr_adapter, "find_mineru", fake_find)
    monkeypatch.setattr(ocr_adapter, "version_of", lambda binary: "9.9.9")
    monkeypatch.setattr(
        ocr_adapter, "run_mineru", lambda binary, src, outdir: "# 扫描页\n\nOCR 文本示例\n"
    )

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert result.exit_code == 0, result.output
    assert calls == ["find_mineru"]
    row = row_by_name(parse_import_rows(ws), "scanned.pdf")
    assert row[1] == "扫描PDF"
    assert row[3] == "MinerU 9.9.9"
    assert row[4] == "已转换"
    assert (ws / "resources" / "md" / "scanned.md").is_file()


def test_import_workspace_itself_has_nothing_to_import(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    (ws / ".git").mkdir()
    (ws / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (ws / "site").mkdir()
    (ws / "site" / "index.html").write_text("<h1>export</h1>\n", encoding="utf-8")
    (ws / "assets" / "extra.css").write_text("body{}\n", encoding="utf-8")
    (ws / "records" / "0002-记录.md").write_text("学会了：测试\n", encoding="utf-8")
    (ws / "notes").mkdir()  # 模板 P1-3 起不再预建 notes/，旧工作区兼容仍需覆盖
    (ws / "notes" / "notes.jsonl").write_text("{}\n", encoding="utf-8")

    result = runner.invoke(app, ["import", str(ws), "--workspace", str(ws)])

    assert result.exit_code == 2, result.output
    assert "没有可导入的文件" in result.output
    raw = ws / "resources" / "raw"
    assert sorted(p.name for p in raw.iterdir()) == [".gitkeep"]
    assert parse_import_rows(ws) == []


def test_import_skips_managed_inputs_but_keeps_external_files(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["plain.md"])
    extra = ws / "resources" / "md" / "手写笔记.md"
    extra.write_text("# 用户自己的 md\n", encoding="utf-8")
    (ws / ".notes").mkdir()
    (ws / ".notes" / "notes.jsonl").write_text("{}\n", encoding="utf-8")
    (ws / "notes").mkdir()  # 模板 P1-3 起不再预建 notes/，旧工作区兼容仍需覆盖
    (ws / "site").mkdir()
    (ws / "site" / "index.html").write_text("<h1>export</h1>\n", encoding="utf-8")
    (ws / ".git").mkdir()
    (ws / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (ws / "review.md").write_text("# 复习清单\n", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "import",
            str(inbox),
            str(ws / "lessons"),
            str(ws / "records"),
            str(ws / "assets"),
            str(ws / "reference"),
            str(ws / "notes"),
            str(ws / ".notes"),
            str(ws / "site"),
            str(ws / ".git"),
            str(ws / "resources"),
            str(ws / "MISSION.md"),
            str(ws / "syllabus.md"),
            str(ws / "RESOURCES.md"),
            str(ws / "review.md"),
            str(ws / "AGENTS.md"),
            "--workspace",
            str(ws),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "共 1 个" in result.output
    rows = parse_import_rows(ws)
    assert len(rows) == 1
    assert rows[0][2] == "resources/raw/plain.md"
    raw = ws / "resources" / "raw"
    assert sorted(p.name for p in raw.iterdir()) == [".gitkeep", "plain.md"]
    assert extra.read_text(encoding="utf-8") == "# 用户自己的 md\n"


def test_import_md_name_conflict_uses_ext_suffix(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "stemcol.md").write_text("# 来自 md 的内容\n", encoding="utf-8")
    (inbox / "stemcol.txt").write_text("来自 txt 的内容\n", encoding="utf-8")

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert result.exit_code == 0, result.output
    md_dir = ws / "resources" / "md"
    assert sorted(p.name for p in md_dir.iterdir() if p.name != ".gitkeep") == [
        "stemcol.md",
        "stemcol.txt.md",
    ]
    main_md = (md_dir / "stemcol.md").read_text(encoding="utf-8")
    assert 'source="resources/raw/stemcol.md"' in main_md
    assert "来自 md 的内容" in main_md
    assert "来自 txt 的内容" not in main_md
    txt_md = (md_dir / "stemcol.txt.md").read_text(encoding="utf-8")
    assert 'source="resources/raw/stemcol.txt"' in txt_md
    assert "来自 txt 的内容" in txt_md
    assert "已转换 stemcol.md → resources/md/stemcol.md" in result.output
    assert "已转换 stemcol.txt → resources/md/stemcol.txt.md" in result.output
    rows = parse_import_rows(ws)
    assert {row[2] for row in rows} == {
        "resources/raw/stemcol.md",
        "resources/raw/stemcol.txt",
    }


def test_import_md_name_conflict_json_and_rerun(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "stemcol.md").write_text("# 来自 md 的内容\n", encoding="utf-8")
    (inbox / "stemcol.txt").write_text("来自 txt 的内容\n", encoding="utf-8")

    first = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws), "--json"])
    assert first.exit_code == 0, first.output
    md_by_source = {item["source"]: item["md"] for item in json.loads(first.output)}
    assert md_by_source == {
        "resources/raw/stemcol.md": "resources/md/stemcol.md",
        "resources/raw/stemcol.txt": "resources/md/stemcol.txt.md",
    }
    resources_before = (ws / "RESOURCES.md").read_text(encoding="utf-8")
    txt_md_before = (ws / "resources" / "md" / "stemcol.txt.md").read_text(encoding="utf-8")

    second = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws), "--json"])

    assert second.exit_code == 0, second.output
    data = json.loads(second.output)
    assert {item["source"]: item["md"] for item in data} == md_by_source
    assert all(item["status"] == "已转换" for item in data)
    assert len(parse_import_rows(ws)) == 2
    assert (ws / "RESOURCES.md").read_text(encoding="utf-8") == resources_before
    assert (ws / "resources" / "md" / "stemcol.txt.md").read_text(encoding="utf-8") == txt_md_before


def test_import_md_conflict_falls_back_to_sha8(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    md_dir = ws / "resources" / "md"
    foreign = md_dir / "stemcol.txt.md"
    foreign.write_text("# 用户手写的同名文件\n", encoding="utf-8")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "stemcol.md").write_text("# 来自 md 的内容\n", encoding="utf-8")
    (inbox / "stemcol.txt").write_text("来自 txt 的内容\n", encoding="utf-8")
    txt_sha = hashlib.sha256((inbox / "stemcol.txt").read_bytes()).hexdigest()

    result = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert result.exit_code == 0, result.output
    assert foreign.read_text(encoding="utf-8") == "# 用户手写的同名文件\n"
    assert "已转换 stemcol.md → resources/md/stemcol.md" in result.output
    assert f"已转换 stemcol.txt → resources/md/stemcol.{txt_sha[:8]}.md" in result.output
    sha_md = md_dir / f"stemcol.{txt_sha[:8]}.md"
    content = sha_md.read_text(encoding="utf-8")
    assert 'source="resources/raw/stemcol.txt"' in content
    assert "来自 txt 的内容" in content


def test_import_global_sha256_dedup_across_filenames(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    first_dir = tmp_path / "d_a"
    second_dir = tmp_path / "d_b"
    first_dir.mkdir()
    second_dir.mkdir()
    (first_dir / "dup_one.txt").write_text("同一份内容\n", encoding="utf-8")
    (second_dir / "dup_two.txt").write_text("同一份内容\n", encoding="utf-8")
    sha = hashlib.sha256((first_dir / "dup_one.txt").read_bytes()).hexdigest()

    first = runner.invoke(app, ["import", str(first_dir), "--workspace", str(ws)])
    assert first.exit_code == 0, first.output
    second = runner.invoke(app, ["import", str(second_dir), "--workspace", str(ws)])

    assert second.exit_code == 0, second.output
    assert "跳过 dup_two.txt" in second.output
    assert "resources/raw/dup_one.txt" in second.output
    assert "同内容" in second.output
    raw = ws / "resources" / "raw"
    assert sorted(p.name for p in raw.iterdir() if p.name != ".gitkeep") == ["dup_one.txt"]
    md_dir = ws / "resources" / "md"
    assert sorted(p.name for p in md_dir.iterdir() if p.name != ".gitkeep") == ["dup_one.md"]
    rows = parse_import_rows(ws)
    assert len(rows) == 1
    assert rows[0][2] == "resources/raw/dup_one.txt"
    assert rows[0][6] == sha


def test_import_global_sha256_dedup_within_single_batch(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    d_a = tmp_path / "d_a"
    d_b = tmp_path / "d_b"
    d_a.mkdir()
    d_b.mkdir()
    (d_a / "dup_one.txt").write_text("同一份内容\n", encoding="utf-8")
    (d_b / "dup_two.txt").write_text("同一份内容\n", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "import",
            str(d_a / "dup_one.txt"),
            str(d_b / "dup_two.txt"),
            "--workspace",
            str(ws),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "跳过 dup_two.txt" in result.output
    assert "resources/raw/dup_one.txt" in result.output
    raw = ws / "resources" / "raw"
    assert sorted(p.name for p in raw.iterdir() if p.name != ".gitkeep") == ["dup_one.txt"]
    rows = parse_import_rows(ws)
    assert len(rows) == 1
    assert rows[0][2] == "resources/raw/dup_one.txt"


def test_import_same_name_repair_updates_pending_row_in_place(tmp_path: Path) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["broken.pdf"])
    old_bytes = (FIXTURES / "broken.pdf").read_bytes()
    old_sha = hashlib.sha256(old_bytes).hexdigest()
    first = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])
    assert first.exit_code == 1, first.output
    resources = ws / "RESOURCES.md"
    resources.write_text(
        resources.read_text(encoding="utf-8").replace("| 待补充 |", "| 扫描讲义 |"),
        encoding="utf-8",
    )
    rows_before = parse_import_rows(ws)
    assert len(rows_before) == 1
    assert rows_before[0][4] == "待处理"

    # 用户在原路径把坏 PDF 换成正常 PDF 后重跑
    shutil.copy2(FIXTURES / "text-layer.pdf", inbox / "broken.pdf")
    new_sha = hashlib.sha256((FIXTURES / "text-layer.pdf").read_bytes()).hexdigest()
    second = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert second.exit_code == 0, second.output
    assert "已转换 broken.pdf → resources/md/broken.md" in second.output
    assert "同名修复" in second.output
    raw = ws / "resources" / "raw"
    raw_names = sorted(p.name for p in raw.iterdir() if p.name != ".gitkeep")
    assert raw_names == sorted(["broken.pdf", f"broken.{old_sha[:8]}.pdf"])
    assert (raw / "broken.pdf").read_bytes() == (FIXTURES / "text-layer.pdf").read_bytes()
    assert (raw / f"broken.{old_sha[:8]}.pdf").read_bytes() == old_bytes
    rows = parse_import_rows(ws)
    assert len(rows) == 1
    row = rows[0]
    assert row[0] == "broken"
    assert row[1] == "PDF"
    assert row[2] == "resources/raw/broken.pdf"
    assert row[3].startswith("pymupdf ")
    assert row[4] == "已转换"
    assert row[5] == "扫描讲义"
    assert row[6] == new_sha
    md = ws / "resources" / "md" / "broken.md"
    assert md.is_file()
    md_text = md.read_text(encoding="utf-8")
    first_line = md_text.splitlines()[0]
    assert first_line.startswith('<!-- syllab:import source="resources/raw/broken.pdf"')
    assert f'sha256="{new_sha}"' in first_line
    assert "Syllab import fixture: text-layer PDF" in md_text

    third = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert third.exit_code == 0, third.output
    assert "跳过 broken.pdf" in third.output
    assert len(parse_import_rows(ws)) == 1
    assert sorted(p.name for p in raw.iterdir() if p.name != ".gitkeep") == raw_names


def test_import_same_name_repair_updates_need_ocr_row_in_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = make_workspace(tmp_path)
    inbox = make_inbox(tmp_path, ["scanned.pdf"])
    monkeypatch.setattr(ocr_adapter, "find_mineru", lambda: None)
    old_sha = hashlib.sha256((FIXTURES / "scanned.pdf").read_bytes()).hexdigest()
    first = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])
    assert first.exit_code == 1, first.output
    rows_before = parse_import_rows(ws)
    assert len(rows_before) == 1
    assert rows_before[0][1] == "扫描PDF"
    assert rows_before[0][4] == "需 OCR"

    shutil.copy2(FIXTURES / "text-layer.pdf", inbox / "scanned.pdf")
    new_sha = hashlib.sha256((FIXTURES / "text-layer.pdf").read_bytes()).hexdigest()
    second = runner.invoke(app, ["import", str(inbox), "--workspace", str(ws)])

    assert second.exit_code == 0, second.output
    raw = ws / "resources" / "raw"
    assert sorted(p.name for p in raw.iterdir() if p.name != ".gitkeep") == sorted(
        ["scanned.pdf", f"scanned.{old_sha[:8]}.pdf"]
    )
    rows = parse_import_rows(ws)
    assert len(rows) == 1
    row = rows[0]
    assert row[1] == "PDF"
    assert row[2] == "resources/raw/scanned.pdf"
    assert row[3].startswith("pymupdf ")
    assert row[4] == "已转换"
    assert row[6] == new_sha
    md = ws / "resources" / "md" / "scanned.md"
    assert md.is_file()
    assert f'sha256="{new_sha}"' in md.read_text(encoding="utf-8").splitlines()[0]
