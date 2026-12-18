"""重建 `tests/fixtures/import/` 下的导入适配器 fixtures。

用法（在仓库根目录）：

    uv run python tests/fixtures/import/build_fixtures.py

全部内容为自造测试材料，不含教材原文与个人信息。`legacy.doc` 需要本机安装
Microsoft Word（Windows COM）才能重建；其它 fixture 只需 `import` extra。
"""

from __future__ import annotations

import os
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _png_bytes(width: int, height: int) -> bytes:
    """用标准库生成一张小 PNG（渐变底色），避免引入 Pillow。"""
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type: None
        for x in range(width):
            red = (x * 255) // max(width - 1, 1)
            green = (y * 255) // max(height - 1, 1)
            raw.extend((red, green, 160))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def build_image_png() -> None:
    (HERE / "image.png").write_bytes(_png_bytes(96, 64))


def build_text_layer_pdf() -> None:
    import pymupdf

    doc = pymupdf.open()
    try:
        page = doc.new_page(width=595, height=842)
        lines = [
            ("Syllab import fixture: text-layer PDF", "helv", 16),
            ("Page 1 — deterministic extraction sample", "helv", 12),
            ("课谱摄取管线：文本层 PDF 测试页。", "china-s", 13),
            ("C51 单片机定时器中断：初值计算与重装。", "china-s", 13),
        ]
        y = 80
        for text, font, size in lines:
            page.insert_text((72, y), text, fontname=font, fontsize=size)
            y += size + 14

        page2 = doc.new_page(width=595, height=842)
        y = 80
        for text, font, size in [
            ("Syllab import fixture: text-layer PDF", "helv", 16),
            ("Page 2 — second page sample", "helv", 12),
            ("串口通信帧格式：起始位、数据位、停止位。", "china-s", 13),
            ("This page checks multi-page extraction.", "helv", 12),
        ]:
            page2.insert_text((72, y), text, fontname=font, fontsize=size)
            y += size + 14
        doc.save(str(HERE / "text-layer.pdf"), garbage=4, deflate=True)
    finally:
        doc.close()


def build_scanned_pdf() -> None:
    import pymupdf

    # 先渲染成位图，再作为整页图片嵌入：最终 PDF 没有文本层，OCR 才能识别出字。
    src = pymupdf.open()
    try:
        page = src.new_page(width=320, height=200)
        page.insert_image(page.rect, stream=_png_bytes(160, 96))
        page.draw_rect(pymupdf.Rect(16, 52, 304, 148), color=(1, 1, 1), fill=(1, 1, 1))
        page.insert_text((28, 92), "Syllab OCR fixture", fontname="helv", fontsize=22)
        page.insert_text((28, 130), "扫描件识别测试 定时器初值", fontname="china-s", fontsize=20)
        png = page.get_pixmap(dpi=150).tobytes("png")
    finally:
        src.close()

    doc = pymupdf.open()
    try:
        page = doc.new_page(width=320, height=200)
        page.insert_image(page.rect, stream=png)
        doc.save(str(HERE / "scanned.pdf"), garbage=4, deflate=True)
    finally:
        doc.close()


def build_broken_pdf() -> None:
    head = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\n"
    (HERE / "broken.pdf").write_bytes(head + b"2 0 obj\n<< /Type /Pages /Kids [\n")


def build_slides_pptx() -> None:
    from pptx import Presentation

    prs = Presentation()
    layout = prs.slide_layouts[1]  # Title and Content

    slide1 = prs.slides.add_slide(layout)
    slide1.shapes.title.text = "课谱导入测试 · 幻灯片一"
    body1 = slide1.placeholders[1].text_frame
    body1.text = "第一页要点：原件 SHA-256 去重"
    body1.add_paragraph().text = "摄取管线输出 Markdown"
    slide1.notes_slide.notes_text_frame.text = "第一页备注：正文与备注都应进入产物。"

    slide2 = prs.slides.add_slide(layout)
    slide2.shapes.title.text = "课谱导入测试 · 幻灯片二"
    body2 = slide2.placeholders[1].text_frame
    body2.text = "第二页要点：旧版 .doc 交由 antiword"
    body2.add_paragraph().text = "扫描 PDF 走 OCR 分支"
    slide2.notes_slide.notes_text_frame.text = "第二页备注：缺少工具时状态为需 OCR 或待处理。"

    prs.save(str(HERE / "slides.pptx"))


def build_notes_docx() -> None:
    from docx import Document

    doc = Document()
    doc.add_heading("课谱导入测试 · Word 文档", level=1)
    doc.add_paragraph("这是自造的短 DOCX fixture，用来测试标题、段落与表格提取。")
    doc.add_heading("表格示例", level=2)
    table = doc.add_table(rows=2, cols=2)
    table.style = "Table Grid"
    headers = ("工具", "用途")
    values = ("pymupdf", "PDF 文本层提取")
    for cell, text in zip(table.rows[0].cells, headers, strict=True):
        cell.text = text
    for cell, text in zip(table.rows[1].cells, values, strict=True):
        cell.text = text
    doc.add_paragraph("结尾段落：转换产物应为 UTF-8 Markdown。")
    doc.save(str(HERE / "notes.docx"))


def build_legacy_doc() -> bool:
    """用 Word COM 把自造 docx 另存为 Word 97-2003 `.doc`（OLE）。"""
    if os.name != "nt":
        return False
    with tempfile.TemporaryDirectory(prefix="syllab-fixture-") as tmp:
        src = Path(tmp) / "legacy-source.docx"
        from docx import Document

        doc = Document()
        doc.add_paragraph("课谱旧版 DOC 测试（legacy.doc）")
        doc.add_paragraph("旧版 Word 97-2003 文档由 antiword 提取。")
        doc.add_paragraph("Legacy DOC fixture for syllab import.")
        doc.save(str(src))

        target = HERE / "legacy.doc"
        script = r"""
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($env:SYLLAB_FIXTURE_SRC, $false, $true)
    $doc.SaveAs2($env:SYLLAB_FIXTURE_DST, 0)
    $doc.Close(0)
} finally {
    $word.Quit()
}
"""
        env = dict(
            os.environ,
            SYLLAB_FIXTURE_SRC=str(src),
            SYLLAB_FIXTURE_DST=str(target),
        )
        try:
            proc = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        return proc.returncode == 0 and target.exists() and target.stat().st_size > 0


def build_plain_files() -> None:
    (HERE / "plain.md").write_text(
        "# 课谱摄取测试：Markdown\n\n"
        "- 条目一：确定性转换\n"
        "- 条目二：来源可溯源\n\n"
        "正文段落：**摄取管线**把原件转成可读的 Markdown。\n",
        encoding="utf-8",
    )
    (HERE / "page.html").write_text(
        "<!doctype html>\n"
        '<html lang="zh-CN">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        "  <title>课谱摄取测试页</title>\n"
        "  <style>.hidden { display: none; }</style>\n"
        "</head>\n"
        "<body>\n"
        "  <h1>课谱 · HTML 测试</h1>\n"
        "  <p>HTTP 页面正文：标签应当被去掉。</p>\n"
        "  <ul>\n"
        "    <li>第一项：标题保留层级</li>\n"
        "    <li>第二项：脚本内容不入库</li>\n"
        "  </ul>\n"
        "  <script>window.__syllab_test__ = 'script-should-not-appear';</script>\n"
        "</body>\n"
        "</html>\n",
        encoding="utf-8",
    )
    (HERE / "note.txt").write_text(
        "课谱摄取测试：纯文本\n第二行：中文编码 UTF-8。\n",
        encoding="utf-8",
    )


def main() -> int:
    build_plain_files()
    build_image_png()
    build_text_layer_pdf()
    build_scanned_pdf()
    build_broken_pdf()
    build_slides_pptx()
    build_notes_docx()
    if not build_legacy_doc():
        if (HERE / "legacy.doc").exists():
            print("警告：Word COM 不可用，保留仓库里已有的 legacy.doc。")
        else:
            raise SystemExit("无法生成 legacy.doc：需要 Windows + Microsoft Word。")

    files = sorted(p for p in HERE.iterdir() if p.is_file() and p.suffix != ".py")
    total = 0
    for path in files:
        size = path.stat().st_size
        total += size
        print(f"{path.name:16s} {size:8d} bytes")
    print(f"合计 {total} bytes（上限 2 MB）")
    if total >= 2 * 1024 * 1024:
        raise SystemExit("fixtures 合计超过 2 MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
