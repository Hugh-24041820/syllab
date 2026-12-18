"""PPTX 适配器：python-pptx 提取正文、表格与备注。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .result import CONVERTED, PENDING, Result

TOOL_NAME = "python-pptx"
INSTALL_HINT = "缺 python-pptx：运行 uv sync --extra import（或 pip install python-pptx）后重跑"


def _version(module: Any) -> str:
    version = getattr(module, "__version__", None)
    if version:
        return str(version)
    try:
        from importlib.metadata import version as dist_version

        return dist_version("python-pptx")
    except Exception:
        return "unknown"


def _table_lines(table: Any) -> list[str]:
    rows = list(table.rows)
    if not rows:
        return []
    cells = [[cell.text.strip().replace("\n", " ") for cell in row.cells] for row in rows]
    width = max(len(row) for row in cells)
    header = cells[0] + [""] * (width - len(cells[0]))
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in range(width)) + " |",
    ]
    for row in cells[1:]:
        padded = row + [""] * (width - len(row))
        lines.append("| " + " | ".join(padded) + " |")
    return lines


def convert(path: str | Path) -> Result:
    try:
        import pptx
        from pptx import Presentation
    except ImportError:
        return Result(PENDING, reason=INSTALL_HINT)
    version = _version(pptx)
    try:
        prs = Presentation(str(path))
    except Exception as exc:
        return Result(PENDING, reason=f"PPTX 解析失败：{type(exc).__name__}: {exc}")

    parts: list[str] = []
    try:
        for index, slide in enumerate(prs.slides, start=1):
            block: list[str] = [f"## 第 {index} 页"]
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
                    lines = [para.text.strip() for para in shape.text_frame.paragraphs]
                    lines = [line for line in lines if line]
                    if lines:
                        block.append("\n".join(lines))
                elif getattr(shape, "has_table", False) and shape.has_table:
                    table_lines = _table_lines(shape.table)
                    if table_lines:
                        block.append("\n".join(table_lines))
            notes = ""
            if slide.has_notes_slide:
                notes_frame = slide.notes_slide.notes_text_frame
                if notes_frame is not None:
                    notes = notes_frame.text.strip()
            if notes:
                block.append("> 备注：" + notes.replace("\n", "\n> "))
            parts.append("\n\n".join(block))
    except Exception as exc:
        return Result(PENDING, reason=f"PPTX 解析失败：{type(exc).__name__}: {exc}")

    md_text = "\n\n".join(parts).strip()
    if not md_text:
        return Result(PENDING, reason="PPTX 中没有可提取文本")
    return Result(CONVERTED, tool=f"{TOOL_NAME} {version}", md_text=md_text + "\n")
