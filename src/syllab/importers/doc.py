"""旧版 `.doc`（OLE）适配器：调用本机 antiword（不自动安装）。"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from .result import CONVERTED, PENDING, Result

TOOL_NAME = "antiword"
ENV_VAR = "SYLLAB_ANTIWORD"
INSTALL_HINT = (
    "安装 antiword：Ubuntu/Debian `sudo apt-get install -y antiword`；"
    "macOS `brew install antiword`；Windows MSYS2 `pacman -S antiword`"
)


def find_antiword() -> str | None:
    override = os.environ.get(ENV_VAR)
    if override:
        path = Path(override)
        if path.is_file():
            return str(path)
        return shutil.which(override)
    return shutil.which(TOOL_NAME)


def version_of(binary: str) -> str:
    try:
        proc = subprocess.run(
            [binary],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    output = (proc.stdout or "") + (proc.stderr or "")
    match = re.search(r"version\s*:?\s*([0-9][\w.\-]*)", output, re.IGNORECASE)
    return match.group(1) if match else "unknown"


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("gb18030", errors="replace")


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


def convert(path: str | Path) -> Result:
    binary = find_antiword()
    if binary is None:
        return Result(PENDING, reason=f"缺 {TOOL_NAME}：{INSTALL_HINT}；安装后重跑")
    version = version_of(binary)
    try:
        proc = subprocess.run(
            [binary, "-w", "0", str(path)],
            capture_output=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return Result(PENDING, reason=f"antiword {version} 运行失败：{exc}")
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="replace").strip()
        detail = stderr or f"退出码 {proc.returncode}"
        return Result(PENDING, reason=f"antiword {version} 转换失败：{detail}")
    md_text = _normalize(_decode(proc.stdout))
    if not md_text:
        return Result(PENDING, reason="antiword 未提取到文本（文件可能损坏或为空）")
    return Result(CONVERTED, tool=f"{TOOL_NAME} {version}", md_text=md_text + "\n")
