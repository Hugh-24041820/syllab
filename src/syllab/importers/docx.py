"""DOCX 适配器：优先 markitdown，不可用则回退 python-docx。"""

from __future__ import annotations

import importlib.metadata
from pathlib import Path
from typing import Any

from .result import CONVERTED, PENDING, Result

TOOL_NAME = "python-docx"
INSTALL_HINT = (
    "缺 python-docx（或 markitdown）：运行 uv sync --extra import"
    "（或 pip install python-docx）后重跑"
)


def _distribution_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _normalize(text: str) -> str:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    out: list[str] = []
    blank = False
    for line in lines:
        if not line.strip():
            if out and not blank:
                out.append("")
            blank = True
        else:
            out.append(line)
            blank = False
    while out and not out[-1]:
        out.pop()
    return "\n".join(out).strip()


def _try_markitdown(path: Path) -> tuple[str, str] | None:
    try:
        import markitdown
        from markitdown import MarkItDown
    except Exception:
        return None
    version = getattr(markitdown, "__version__", None) or _distribution_version("markitdown")
    try:
        converted = MarkItDown().convert(str(path))
        text = getattr(converted, "text_content", "") or ""
    except Exception:
        return None
    normalized = _normalize(text)
    if not normalized:
        return None
    return normalized, f"markitdown {version}"


def _table_lines(table: Any) -> list[str]:
    rows = [[cell.text.strip().replace("\n", " ") for cell in row.cells] for row in table.rows]
    if not rows:
        return []
    width = max(len(row) for row in rows)
    header = rows[0] + [""] * (width - len(rows[0]))
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in range(width)) + " |",
    ]
    for row in rows[1:]:
        padded = row + [""] * (width - len(row))
        lines.append("| " + " | ".join(padded) + " |")
    return lines


def _convert_with_python_docx(path: Path) -> Result:
    try:
        import docx
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError:
        return Result(PENDING, reason=INSTALL_HINT)
    version = getattr(docx, "__version__", None) or _distribution_version("python-docx")
    try:
        document = Document(str(path))
        lines: list[str] = []
        for block in document.iter_inner_content():
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if not text:
                    continue
                style_name = ""
                if block.style is not None and block.style.name:
                    style_name = block.style.name
                if style_name.startswith("Heading "):
                    suffix = style_name.removeprefix("Heading ").strip()
                    level = int(suffix) if suffix.isdigit() else 1
                    lines.append("#" * max(1, min(level, 6)) + " " + text)
                elif style_name == "Title":
                    lines.append("# " + text)
                else:
                    lines.append(text)
                lines.append("")
            elif isinstance(block, Table):
                table_lines = _table_lines(block)
                if table_lines:
                    lines.extend(table_lines)
                    lines.append("")
    except Exception as exc:
        return Result(PENDING, reason=f"DOCX 解析失败：{type(exc).__name__}: {exc}")
    md_text = _normalize("\n".join(lines))
    if not md_text:
        return Result(PENDING, reason="DOCX 中没有可提取文本")
    return Result(CONVERTED, tool=f"{TOOL_NAME} {version}", md_text=md_text + "\n")


def convert(path: str | Path) -> Result:
    p = Path(path)
    markitdown_result = _try_markitdown(p)
    if markitdown_result is not None:
        md_text, tool = markitdown_result
        return Result(CONVERTED, tool=tool, md_text=md_text + "\n")
    return _convert_with_python_docx(p)
