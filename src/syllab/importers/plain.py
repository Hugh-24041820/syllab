"""MD / HTML / TXT 内置适配器（不依赖第三方库）。"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from .result import CONVERTED, PENDING, Result

TOOL = "内置"

_SKIP_TAGS = {"script", "style", "noscript"}
_HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
_BLOCK_TAGS = {
    "p",
    "div",
    "section",
    "article",
    "header",
    "footer",
    "head",
    "ul",
    "ol",
    "table",
    "tr",
    "blockquote",
    "pre",
}


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("gb18030", errors="replace")


def _normalize(text: str, *, keep_indent: bool = False) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    lines = [line if keep_indent else line.strip() for line in text.split("\n")]
    lines = [line.rstrip() for line in lines]
    out: list[str] = []
    blank = False
    for line in lines:
        if line.strip() == "":
            if out and not blank:
                out.append("")
            blank = True
        else:
            out.append(line)
            blank = False
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out).strip("\n")


class _HtmlTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def _newline(self) -> None:
        if self.parts and self.parts[-1] != "\n":
            self.parts.append("\n")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag in _HEADING_TAGS:
            self._newline()
            self.parts.append("#" * _HEADING_TAGS[tag] + " ")
        elif tag == "li":
            self._newline()
            self.parts.append("- ")
        elif tag == "br":
            self._newline()
        elif tag in {"td", "th"}:
            self.parts.append(" | ")
        elif tag in _BLOCK_TAGS:
            self._newline()

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth:
            return
        if tag in _HEADING_TAGS or tag in _BLOCK_TAGS or tag in {"li", "td", "th"}:
            self._newline()

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        text = re.sub(r"\s+", " ", data)
        if text.strip() == "":
            return
        self.parts.append(text)

    def text(self) -> str:
        return _normalize("".join(self.parts))


def _plain_result(path: Path) -> Result:
    text = _normalize(_read_text(path), keep_indent=True)
    if not text.strip():
        return Result(PENDING, reason="文件为空或只有空白字符")
    return Result(CONVERTED, tool=TOOL, md_text=text + "\n")


def convert_md(path: str | Path) -> Result:
    return _plain_result(Path(path))


def convert_txt(path: str | Path) -> Result:
    return _plain_result(Path(path))


def convert_html(path: str | Path) -> Result:
    parser = _HtmlTextExtractor()
    parser.feed(_read_text(Path(path)))
    parser.close()
    text = parser.text()
    if not text.strip():
        return Result(PENDING, reason="HTML 中没有可提取文本")
    return Result(CONVERTED, tool=TOOL, md_text=text + "\n")
