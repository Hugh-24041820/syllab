"""PDF 文本层适配器：pymupdf 逐页抽字；无文本层时转 OCR 分支（`--offline` 下跳过 OCR）。"""

from __future__ import annotations

import importlib.metadata
import re
from pathlib import Path
from typing import Any

from . import ocr
from .result import CONVERTED, NEED_OCR, PENDING, Result

TEXT_LAYER_MIN_CHARS_PER_PAGE = 40
TOOL_NAME = "pymupdf"
INSTALL_HINT = "缺 pymupdf：运行 uv sync --extra import（或 pip install pymupdf）后重跑"
OFFLINE_SKIP_REASON = "扫描 PDF 无文本层，--offline 模式下跳过 OCR（不调用 MinerU）"


def _load_pymupdf() -> Any | None:
    try:
        import pymupdf

        return pymupdf
    except ImportError:
        pass
    try:
        import fitz

        return fitz
    except ImportError:
        return None


def _version(module: Any) -> str:
    version = getattr(module, "__version__", None)
    if version:
        return str(version)
    try:
        return importlib.metadata.version("pymupdf")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _count_chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def convert(path: str | Path, *, offline: bool = False) -> Result:
    """抽 PDF 文本层。无文本层时：`offline=True` 直接 `需 OCR`（不查 MinerU、不执行）；否则走 OCR。"""
    src = Path(path)
    module = _load_pymupdf()
    if module is None:
        return Result(PENDING, reason=INSTALL_HINT)
    version = _version(module)
    try:
        doc = module.open(str(src))
        try:
            texts = [page.get_text() for page in doc]
        finally:
            doc.close()
    except Exception as exc:
        return Result(PENDING, reason=f"PDF 解析失败（文件可能损坏）：{type(exc).__name__}: {exc}")

    if not texts:
        return Result(PENDING, reason="PDF 解析失败：没有可读页面")
    average = sum(_count_chars(text) for text in texts) / len(texts)
    if average < TEXT_LAYER_MIN_CHARS_PER_PAGE:
        if offline:
            return Result(NEED_OCR, reason=OFFLINE_SKIP_REASON)
        return ocr.convert(src)

    stripped = [text.strip() for text in texts]
    md_text = "\n\n".join(text for text in stripped if text) + "\n"
    if not md_text.strip() or "\x00" in md_text:
        return Result(PENDING, reason="pymupdf 未提取到可用文本")
    return Result(CONVERTED, tool=f"{TOOL_NAME} {version}", md_text=md_text)
