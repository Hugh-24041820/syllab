"""摄取适配器层测试（P0-2）。

覆盖 `syllab.importers` 的 detect / convert / Result，用 `tests/fixtures/import/`
里的自造 fixtures 逐适配器验证；缺工具分支通过 monkeypatch 覆盖。
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

from syllab.importers import (
    CONVERTED,
    NEED_OCR,
    PENDING,
    Result,
    convert,
    detect,
)
from syllab.importers import doc as doc_adapter
from syllab.importers import ocr as ocr_adapter

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "import"


def test_fixtures_total_size_under_2mb() -> None:
    files = [p for p in FIXTURES.iterdir() if p.is_file() and p.suffix != ".py"]
    total = sum(p.stat().st_size for p in files)
    assert total < 2 * 1024 * 1024
    assert len(files) >= 10


@pytest.mark.parametrize(
    ("filename", "kind"),
    [
        ("text-layer.pdf", "pdf"),
        ("scanned.pdf", "pdf"),
        ("broken.pdf", "pdf"),
        ("slides.pptx", "pptx"),
        ("notes.docx", "docx"),
        ("legacy.doc", "doc"),
        ("plain.md", "md"),
        ("page.html", "html"),
        ("note.txt", "txt"),
        ("image.png", "image"),
    ],
)
def test_detect_kinds_for_fixtures(filename: str, kind: str) -> None:
    detection = detect(FIXTURES / filename)
    assert detection.kind == kind
    assert detection.warning == ""


def test_detect_content_beats_extension_and_warns(tmp_path: Path) -> None:
    fake_pdf = tmp_path / "plain-as-pdf.pdf"
    fake_pdf.write_bytes((FIXTURES / "plain.md").read_bytes())

    detection = detect(fake_pdf)
    assert detection.kind == "txt"
    assert detection.warning
    assert ".pdf" in detection.warning

    result = convert(fake_pdf)
    assert result.status == CONVERTED
    assert result.tool == "内置"
    assert "摄取管线" in result.md_text
    assert result.reason == detection.warning

    fake_txt = tmp_path / "pdf-as-txt.txt"
    fake_txt.write_bytes((FIXTURES / "text-layer.pdf").read_bytes())
    detection = detect(fake_txt)
    assert detection.kind == "pdf"
    assert detection.warning
    assert ".txt" in detection.warning
    result = convert(fake_txt)
    assert result.status == CONVERTED
    assert result.tool.startswith("pymupdf ")
    assert "text-layer PDF" in result.md_text


def test_result_only_accepts_three_status_words() -> None:
    result = Result(CONVERTED)
    assert result.status == "已转换"
    assert result.tool == "—"
    assert result.md_text == ""
    assert result.reason == ""
    with pytest.raises(ValueError):
        Result("成功")


def test_pdf_text_layer_success() -> None:
    result = convert(FIXTURES / "text-layer.pdf")
    assert result.status == CONVERTED
    assert result.tool.startswith("pymupdf ")
    assert len(result.tool) > len("pymupdf ")
    assert result.md_text.strip()
    assert "\x00" not in result.md_text
    assert "Syllab import fixture: text-layer PDF" in result.md_text
    assert "课谱摄取管线" in result.md_text
    assert "Page 2" in result.md_text
    assert "串口通信帧格式" in result.md_text
    assert result.reason == ""


def test_pdf_missing_pymupdf_is_pending(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pymupdf", None)
    monkeypatch.setitem(sys.modules, "fitz", None)
    result = convert(FIXTURES / "text-layer.pdf")
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.md_text == ""
    assert "pymupdf" in result.reason


def test_broken_pdf_is_pending() -> None:
    result = convert(FIXTURES / "broken.pdf")
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.md_text == ""
    assert "PDF" in result.reason
    assert result.reason


def test_scanned_pdf_without_mineru_needs_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr_adapter, "find_mineru", lambda: None)
    result = convert(FIXTURES / "scanned.pdf")
    assert result.status == NEED_OCR
    assert result.tool == "—"
    assert result.md_text == ""
    assert "MinerU" in result.reason


def test_scanned_pdf_offline_skips_mineru_without_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_find() -> str | None:
        raise AssertionError("offline=True 不应查找 MinerU")

    def fail_run(*args: object, **kwargs: object) -> str:
        raise AssertionError("offline=True 不应执行 MinerU")

    monkeypatch.setattr(ocr_adapter, "find_mineru", fail_find)
    monkeypatch.setattr(ocr_adapter, "run_mineru", fail_run)
    result = convert(FIXTURES / "scanned.pdf", offline=True)
    assert result.status == NEED_OCR
    assert result.tool == "—"
    assert result.md_text == ""
    assert "--offline" in result.reason
    assert "跳过 OCR" in result.reason


def test_pdf_text_layer_offline_still_converts() -> None:
    result = convert(FIXTURES / "text-layer.pdf", offline=True)
    assert result.status == CONVERTED
    assert result.tool.startswith("pymupdf ")
    assert "Syllab import fixture: text-layer PDF" in result.md_text


def test_scanned_pdf_with_mineru_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr_adapter, "find_mineru", lambda: "/fake/mineru")
    monkeypatch.setattr(ocr_adapter, "version_of", lambda binary: "9.9.9")
    monkeypatch.setattr(
        ocr_adapter,
        "run_mineru",
        lambda binary, src, outdir: "# 扫描页\n\nOCR 文本示例：定时器初值。\n",
    )
    result = convert(FIXTURES / "scanned.pdf")
    assert result.status == CONVERTED
    assert result.tool == "MinerU 9.9.9"
    assert "OCR 文本示例" in result.md_text
    assert result.reason == ""


def test_scanned_pdf_mineru_failure_is_pending(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(binary: str, src: Path, outdir: Path) -> str:
        raise RuntimeError("模型未下载")

    monkeypatch.setattr(ocr_adapter, "find_mineru", lambda: "/fake/mineru")
    monkeypatch.setattr(ocr_adapter, "version_of", lambda binary: "9.9.9")
    monkeypatch.setattr(ocr_adapter, "run_mineru", boom)
    result = convert(FIXTURES / "scanned.pdf")
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.md_text == ""
    assert "模型未下载" in result.reason


def test_pptx_extracts_body_and_notes() -> None:
    result = convert(FIXTURES / "slides.pptx")
    assert result.status == CONVERTED
    assert result.tool.startswith("python-pptx ")
    assert "课谱导入测试 · 幻灯片一" in result.md_text
    assert "第一页要点：原件 SHA-256 去重" in result.md_text
    assert "第一页备注：正文与备注都应进入产物。" in result.md_text
    assert "课谱导入测试 · 幻灯片二" in result.md_text
    assert "第二页备注：缺少工具时状态为需 OCR 或待处理。" in result.md_text


def test_pptx_missing_library_is_pending(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pptx", None)
    result = convert(FIXTURES / "slides.pptx")
    assert result.status == PENDING
    assert result.tool == "—"
    assert "python-pptx" in result.reason


def test_docx_extracts_heading_paragraph_and_table() -> None:
    result = convert(FIXTURES / "notes.docx")
    assert result.status == CONVERTED
    assert result.tool.startswith(("python-docx ", "markitdown "))
    assert "课谱导入测试 · Word 文档" in result.md_text
    assert "这是自造的短 DOCX fixture" in result.md_text
    assert "pymupdf" in result.md_text
    assert "PDF 文本层提取" in result.md_text
    assert "结尾段落" in result.md_text


def test_docx_missing_libraries_is_pending(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "docx", None)
    monkeypatch.setitem(sys.modules, "markitdown", None)
    result = convert(FIXTURES / "notes.docx")
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.md_text == ""
    assert "python-docx" in result.reason or "markitdown" in result.reason


def test_docx_prefers_markitdown_when_available(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = types.ModuleType("markitdown")
    fake.__dict__["__version__"] = "0.1.2"

    class FakeMarkItDown:
        def convert(self, source: object) -> object:
            return types.SimpleNamespace(text_content="# markitdown 输出\n\n表格内容\n")

    fake.__dict__["MarkItDown"] = FakeMarkItDown
    monkeypatch.setitem(sys.modules, "markitdown", fake)

    result = convert(FIXTURES / "notes.docx")
    assert result.status == CONVERTED
    assert result.tool == "markitdown 0.1.2"
    assert result.md_text.startswith("# markitdown 输出")
    assert "表格内容" in result.md_text


@pytest.mark.skipif(doc_adapter.find_antiword() is None, reason="本机没有 antiword")
def test_legacy_doc_antiword_success() -> None:
    result = convert(FIXTURES / "legacy.doc")
    assert result.status == CONVERTED
    assert result.tool.startswith("antiword ")
    assert "DOC" in result.md_text
    assert "Legacy DOC fixture for syllab import." in result.md_text


def test_legacy_doc_missing_antiword_is_pending(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(doc_adapter, "find_antiword", lambda: None)
    result = convert(FIXTURES / "legacy.doc")
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.md_text == ""
    assert "antiword" in result.reason
    assert "安装" in result.reason


def test_markdown_txt_and_html_success() -> None:
    md_result = convert(FIXTURES / "plain.md")
    assert md_result.status == CONVERTED
    assert md_result.tool == "内置"
    assert "# 课谱摄取测试：Markdown" in md_result.md_text
    assert "**摄取管线**" in md_result.md_text
    assert md_result.md_text.endswith("\n")

    txt_result = convert(FIXTURES / "note.txt")
    assert txt_result.status == CONVERTED
    assert txt_result.tool == "内置"
    assert txt_result.md_text.strip() == (FIXTURES / "note.txt").read_text(encoding="utf-8").strip()
    assert txt_result.md_text.endswith("\n")

    html_result = convert(FIXTURES / "page.html")
    assert html_result.status == CONVERTED
    assert html_result.tool == "内置"
    assert "# 课谱 · HTML 测试" in html_result.md_text
    assert "HTTP 页面正文：标签应当被去掉。" in html_result.md_text
    assert "- 第一项：标题保留层级" in html_result.md_text
    assert "<p>" not in html_result.md_text
    assert "<script" not in html_result.md_text
    assert "script-should-not-appear" not in html_result.md_text
    assert "display: none" not in html_result.md_text


def test_empty_plain_file_is_pending(tmp_path: Path) -> None:
    empty = tmp_path / "empty.md"
    empty.write_bytes(b"")
    result = convert(empty)
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.md_text == ""
    assert "空" in result.reason


def test_image_is_pending() -> None:
    detection = detect(FIXTURES / "image.png")
    assert detection.kind == "image"
    result = convert(FIXTURES / "image.png")
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.md_text == ""
    assert "图片" in result.reason or "次批" in result.reason


def test_old_ppt_is_pending(tmp_path: Path) -> None:
    ppt = tmp_path / "old.ppt"
    ppt.write_bytes(
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
        + b"\x00" * 8
        + "PowerPoint Document".encode("utf-16-le")
        + b"\x00" * 64
    )
    detection = detect(ppt)
    assert detection.kind == "ppt"
    result = convert(ppt)
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.md_text == ""
    assert "ppt" in result.reason or "次批" in result.reason


def test_unknown_binary_is_pending(tmp_path: Path) -> None:
    mystery = tmp_path / "mystery.bin"
    mystery.write_bytes(b"\x00\x01\x02\xff\xfe\xfd\x00\x10")
    detection = detect(mystery)
    assert detection.kind == "unknown"
    result = convert(mystery)
    assert result.status == PENDING
    assert result.tool == "—"
    assert result.reason


def test_gbk_text_is_detected_and_converted(tmp_path: Path) -> None:
    gbk_txt = tmp_path / "gbk-note.txt"
    gbk_txt.write_bytes("中文GBK编码：定时器初值。\n".encode("gb18030"))
    assert detect(gbk_txt).kind == "txt"
    result = convert(gbk_txt)
    assert result.status == CONVERTED
    assert result.tool == "内置"
    assert "定时器初值" in result.md_text
