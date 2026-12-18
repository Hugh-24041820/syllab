"""格式探测：扩展名初判 + 内容嗅探，冲突时以内容为准并给出提醒。"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path

EXTENSION_KINDS: dict[str, str] = {
    ".pdf": "pdf",
    ".pptx": "pptx",
    ".ppt": "ppt",
    ".docx": "docx",
    ".doc": "doc",
    ".md": "md",
    ".markdown": "md",
    ".html": "html",
    ".htm": "html",
    ".txt": "txt",
    ".text": "txt",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".gif": "image",
    ".webp": "image",
    ".bmp": "image",
}

KIND_LABELS: dict[str, str] = {
    "pdf": "PDF",
    "pptx": "PPTX",
    "docx": "DOCX",
    "doc": "DOC",
    "md": "Markdown",
    "html": "HTML",
    "txt": "文本",
    "image": "图片",
    "ppt": "旧版 PPT",
    "unknown": "未知内容",
}

_PDF_MAGIC = b"%PDF-"
_ZIP_MAGIC = b"PK\x03\x04"
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_JPEG_MAGIC = b"\xff\xd8\xff"
_GIF_MAGICS = (b"GIF87a", b"GIF89a")
_DOC_STREAM = "WordDocument".encode("utf-16-le")
_PPT_STREAM = "PowerPoint Document".encode("utf-16-le")


@dataclass
class Detection:
    """探测结果：`kind` 是格式路由键，`warning` 是扩展名与内容冲突的提醒。"""

    kind: str
    warning: str = ""


def extension_kind(path: Path) -> str | None:
    return EXTENSION_KINDS.get(path.suffix.lower())


def _is_image_magic(head: bytes) -> bool:
    if head.startswith(_PNG_MAGIC) or head.startswith(_JPEG_MAGIC):
        return True
    if any(head.startswith(magic) for magic in _GIF_MAGICS):
        return True
    if head.startswith(b"BM") and len(head) >= 26 and head[6:10] == b"\x00\x00\x00\x00":
        return True
    return len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP"


def _decode_text(data: bytes, ext_kind: str | None = None) -> str | None:
    """内容是不是可解码文本（UTF-8 或纯文本扩展名下的 GB18030）？不是则返回 None。"""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        if ext_kind not in {"md", "html", "txt"}:
            return None
        try:
            text = data.decode("gb18030")
        except UnicodeDecodeError:
            return None
    if "\x00" in text:
        return None
    control = sum(1 for ch in text if ord(ch) < 32 and ch not in "\n\r\t\f\b")
    if text and control / len(text) > 0.01:
        return None
    return text


def _kind_from_text(text: str, ext_kind: str | None) -> str:
    lower = text.lstrip("\ufeff \t\r\n")[:1024].lower()
    if lower.startswith("<!doctype html") or lower.startswith("<html"):
        return "html"
    if ext_kind in {"md", "html", "txt"}:
        return ext_kind
    return "txt"


def _sniff_zip(path: Path) -> str | None:
    try:
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
    except (zipfile.BadZipFile, OSError):
        return None
    if any(name.startswith("ppt/") for name in names):
        return "pptx"
    if any(name.startswith("word/") for name in names):
        return "docx"
    return None


def _sniff_ole(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if _DOC_STREAM in data:
        return "doc"
    if _PPT_STREAM in data:
        return "ppt"
    return None


def detect(path: str | Path) -> Detection:
    """探测文件格式。

    扩展名只作初判；内容嗅探（`%PDF-`、ZIP + `ppt/` 或 `word/`、OLE 流名、
    图片魔数、UTF-8 文本）为准。两者冲突时按内容路由，并在 `warning` 记一条提醒。
    """
    p = Path(path)
    with p.open("rb") as fh:
        head = fh.read(4096)
    ext_kind = extension_kind(p)

    content_kind: str | None = None
    if head.startswith(_PDF_MAGIC) or _PDF_MAGIC in head[:1024]:
        content_kind = "pdf"
    elif head.startswith(_ZIP_MAGIC):
        content_kind = _sniff_zip(p)
    elif head.startswith(_OLE_MAGIC):
        content_kind = _sniff_ole(p)
        if content_kind is None and ext_kind in {"doc", "ppt"}:
            content_kind = ext_kind
    elif _is_image_magic(head):
        content_kind = "image"
    else:
        text = _decode_text(p.read_bytes(), ext_kind)
        if text is not None:
            content_kind = _kind_from_text(text, ext_kind)

    kind = content_kind if content_kind is not None else "unknown"
    warning = ""
    if ext_kind is not None and ext_kind != kind:
        expected = KIND_LABELS.get(ext_kind, ext_kind)
        actual = KIND_LABELS.get(kind, kind)
        warning = f"扩展名 {p.suffix.lower()} 暗示{expected}，但内容嗅探为{actual}，按内容处理"
    return Detection(kind=kind, warning=warning)
