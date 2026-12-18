"""按探测到的 kind 路由到各格式适配器。"""

from __future__ import annotations

from pathlib import Path

from . import doc as doc_adapter
from . import docx as docx_adapter
from . import pdf as pdf_adapter
from . import plain as plain_adapter
from . import pptx as pptx_adapter
from .detect import detect
from .result import CONVERTED, PENDING, Result

_UNSUPPORTED_REASONS: dict[str, str] = {
    "image": "图片转换属次批，暂不支持（待处理）",
    "ppt": "旧版 .ppt 转换属次批，暂不支持；可另存为 .pptx 后重跑",
    "unknown": "无法识别文件格式（内容嗅探未匹配支持的类型）",
}


def _run_adapter(kind: str, path: Path, *, offline: bool = False) -> Result:
    if kind == "pdf":
        return pdf_adapter.convert(path, offline=offline)
    if kind == "pptx":
        return pptx_adapter.convert(path)
    if kind == "docx":
        return docx_adapter.convert(path)
    if kind == "doc":
        return doc_adapter.convert(path)
    if kind == "md":
        return plain_adapter.convert_md(path)
    if kind == "html":
        return plain_adapter.convert_html(path)
    if kind == "txt":
        return plain_adapter.convert_txt(path)
    return Result(PENDING, reason=_UNSUPPORTED_REASONS.get(kind, _UNSUPPORTED_REASONS["unknown"]))


def convert(path: str | Path, *, offline: bool = False) -> Result:
    """探测并转换单个文件；任何失败都落成 `待处理` / `需 OCR` 的 Result。

    `offline=True` 时不调用模型与网络：扫描 PDF 直接落 `需 OCR`，不查也不跑 MinerU。
    """
    src = Path(path)
    try:
        detection = detect(src)
    except OSError as exc:
        return Result(PENDING, reason=f"无法读取文件：{exc}")
    try:
        result = _run_adapter(detection.kind, src, offline=offline)
    except Exception as exc:
        result = Result(PENDING, reason=f"转换异常：{type(exc).__name__}: {exc}")
    if result.status == CONVERTED and (not result.md_text.strip() or "\x00" in result.md_text):
        result = Result(PENDING, reason="转换产物为空或包含二进制字符")
    if detection.warning:
        result.reason = (
            f"{detection.warning}；{result.reason}" if result.reason else detection.warning
        )
    return result
