"""扫描 PDF 的 OCR 封装：复用本机 MinerU，不自动安装。"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .result import CONVERTED, NEED_OCR, PENDING, Result

ENV_VAR = "SYLLAB_MINERU"
TOOL_NAME = "MinerU"
MISSING_HINT = (
    "扫描 PDF 无文本层，未找到 MinerU；见 docs/import.md §4。"
    f"可安装 MinerU 或用环境变量 {ENV_VAR} 指定 mineru 可执行文件，安装后重跑"
)


def find_mineru() -> str | None:
    override = os.environ.get(ENV_VAR)
    if override:
        path = Path(override)
        if path.is_file():
            return str(path)
        return shutil.which(override)
    return shutil.which("mineru")


def version_of(binary: str) -> str:
    try:
        proc = subprocess.run(
            [binary, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    output = ((proc.stdout or "") + " " + (proc.stderr or "")).strip()
    match = re.search(r"version\s+([0-9][\w.\-]*)", output, re.IGNORECASE)
    if match:
        return match.group(1)
    return output.splitlines()[0].strip() if output else "unknown"


def run_mineru(binary: str, src: Path, outdir: Path) -> str:
    """调用 MinerU 解析单个文件，返回生成的 Markdown 文本。"""
    cmd = [binary, "-p", str(src), "-o", str(outdir)]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=900,
    )
    if proc.returncode != 0:
        lines = (proc.stderr or proc.stdout or "").strip().splitlines()
        message = lines[-1] if lines else f"退出码 {proc.returncode}"
        raise RuntimeError(message)
    for md_file in sorted(outdir.rglob("*.md")):
        content = md_file.read_text(encoding="utf-8", errors="replace").strip()
        if content:
            return content
    raise RuntimeError("MinerU 未生成 markdown 产物")


def convert(path: str | Path) -> Result:
    src = Path(path)
    binary = find_mineru()
    if binary is None:
        return Result(NEED_OCR, reason=MISSING_HINT)
    version = version_of(binary)
    with tempfile.TemporaryDirectory(prefix="syllab-ocr-") as tmp:
        try:
            text = run_mineru(binary, src, Path(tmp))
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            return Result(PENDING, reason=f"{TOOL_NAME} {version} 运行失败：{exc}")
    md_text = text.strip()
    if not md_text:
        return Result(PENDING, reason=f"{TOOL_NAME} {version} 未产出非空文本")
    return Result(CONVERTED, tool=f"{TOOL_NAME} {version}", md_text=md_text + "\n")
