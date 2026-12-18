from __future__ import annotations

import contextlib
import hashlib
import http.client
import importlib.metadata
import importlib.util
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime
from html import escape as html_escape
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from . import importers, mcp_server
from .handoff import build_handoff, handoff_summary, plan_lessons
from .importers.doc import find_antiword
from .importers.doc import version_of as antiword_version
from .importers.ocr import find_mineru
from .model_guard import ModelGuard
from .notes_store import merge_notes, normalize_note, read_notes
from .server import run_server

app = typer.Typer(
    help="课谱 Syllab — 把 AI 家教变成可检查、可复习的学习工程",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates" / "course"
LESSON_RE = re.compile(r"^(\d{4})-.+\.html$")
_RESOURCES_LOCK_TIMEOUT = 5.0
_RESOURCES_LOCK_POLL = 0.1
_IMPORT_HEADER = ["资料", "类型", "来源", "转换工具+版本", "状态", "用途", "SHA-256"]
_IMPORT_SECTION = "## 导入资料"
_IMPORT_TYPE_LABELS = {
    "pptx": "PPTX",
    "docx": "DOCX",
    "doc": "DOC",
    "md": "MD",
    "html": "HTML",
    "txt": "TXT",
}
_MANAGED_IMPORT_DIRS = frozenset(
    {
        "resources",
        "lessons",
        "assets",
        "records",
        "reference",
        "notes",
        ".notes",
        "site",
        ".git",
    }
)
_MANAGED_ROOT_FILES = frozenset(
    {
        "MISSION.md",
        "syllabus.md",
        "RESOURCES.md",
        "review.md",
        "AGENTS.md",
        "handoff.md",
        ".mcp.json",
    }
)
_PROVENANCE_SOURCE_RE = re.compile(r'^<!--\s*syllab:import\s+source="([^"]+)"')


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _resolve_workspace(path: Path) -> Path:
    """Accept either the course dir or its parent; always return the course dir."""
    path = path.expanduser().resolve()
    if (path / "lessons").is_dir():
        return path
    children = (
        [p for p in path.iterdir() if p.is_dir() and (p / "lessons").is_dir()]
        if path.is_dir()
        else []
    )
    if len(children) == 1:
        return children[0]
    raise typer.BadParameter(f"找不到课程工作区：{path}（需要包含 lessons/ 目录）")


def _lesson_files(workspace: Path) -> list[Path]:
    return sorted((workspace / "lessons").glob("*.html"))


def _lesson_number(path: Path) -> int | None:
    m = LESSON_RE.match(path.name)
    return int(m.group(1)) if m else None


def _record_files(workspace: Path) -> list[Path]:
    return sorted((workspace / "records").glob("*.md"))


def _plan_lessons(workspace: Path) -> list[dict[str, object]]:
    syllabus = workspace / "syllabus.md"
    if not syllabus.is_file():
        console.print(f"[red]缺少 syllabus.md：[/red]{syllabus}")
        raise typer.Exit(2)
    return plan_lessons(workspace)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="gb18030", errors="ignore")


def _note_files(workspace: Path) -> list[Path]:
    notes_dir = workspace / ".notes"
    if not notes_dir.is_dir():
        notes_dir = workspace / "notes"
    return sorted(notes_dir.glob("*.jsonl")) if notes_dir.is_dir() else []


def _count_notes(workspace: Path) -> int:
    return sum(
        1 for path in _note_files(workspace) for line in _read(path).splitlines() if line.strip()
    )


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "…"


def _render_review_markdown(text: str) -> str:
    """把 review.md 最小渲染成 HTML：`#` h1、`##` h2、`-` li、其余段落。"""
    blocks: list[str] = []
    in_list = False
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if line.startswith("- "):
            if not in_list:
                blocks.append("<ul>")
                in_list = True
            blocks.append(f"<li>{html_escape(line[2:].strip())}</li>")
            continue
        if in_list:
            blocks.append("</ul>")
            in_list = False
        if line.startswith("## "):
            blocks.append(f"<h2>{html_escape(line[3:].strip())}</h2>")
        elif line.startswith("# "):
            blocks.append(f"<h1>{html_escape(line[2:].strip())}</h1>")
        elif line.strip():
            blocks.append(f"<p>{html_escape(line.strip())}</p>")
    if in_list:
        blocks.append("</ul>")
    return "\n".join(blocks)


def _glossary_terms(workspace: Path, number: str) -> list[str]:
    glossary = workspace / "reference" / "glossary.md"
    if not glossary.is_file():
        console.print(f"[red]缺少术语表：[/red]{glossary}")
        raise typer.Exit(2)

    terms: list[str] = []
    first_seen_index: int | None = None
    explanation_index: int | None = None
    for line in _read(glossary).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if "首次出现" in cells:
            first_seen_index = cells.index("首次出现")
            explanation_index = cells.index("一句话解释") if "一句话解释" in cells else None
            continue
        if first_seen_index is None or len(cells) <= first_seen_index:
            continue
        first_seen = cells[first_seen_index]
        if not re.fullmatch(r"\d{4}", first_seen) or int(first_seen) > int(number):
            continue
        term = cells[1] if len(cells) > 1 else first_seen
        explanation = (
            cells[explanation_index]
            if explanation_index is not None and len(cells) > explanation_index
            else ""
        )
        terms.append(f"{term}：{explanation}" if explanation else term)
    return terms


# ---------------------------------------------------------------------------
# import helpers
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_write_text(path: Path, text: str) -> None:
    tmp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    try:
        tmp.write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _acquire_lock(lock_path: Path, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise TimeoutError(str(lock_path)) from None
            time.sleep(_RESOURCES_LOCK_POLL)
            continue
        os.close(fd)
        return


def _release_lock(lock_path: Path) -> None:
    with contextlib.suppress(FileNotFoundError):
        lock_path.unlink()


def _render_table_row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(cell and set(cell) <= {"-", ":"} for cell in cells)


def _ensure_schema_marker(lines: list[str]) -> list[str]:
    if any(re.match(r"^>\s*schema:\s*2\s*$", line.strip()) for line in lines):
        return lines
    for index, line in enumerate(lines):
        if line.startswith("# "):
            rest = lines[index + 1 :]
            while rest and not rest[0].strip():
                rest = rest[1:]
            return [*lines[: index + 1], "", "> schema: 2", "", *rest]
    return ["> schema: 2", "", *lines]


def _parse_import_rows(lines: list[str]) -> list[dict[str, str]]:
    section_start = next(
        (i for i, line in enumerate(lines) if line.strip() == _IMPORT_SECTION), None
    )
    if section_start is None:
        return []
    rows: list[dict[str, str]] = []
    for line in lines[section_start + 1 :]:
        if line.startswith("## "):
            break
        if not line.strip().startswith("|"):
            continue
        cells = _split_table_row(line)
        if cells == _IMPORT_HEADER or _is_separator_row(cells):
            continue
        if len(cells) < len(_IMPORT_HEADER):
            cells += [""] * (len(_IMPORT_HEADER) - len(cells))
        rows.append(dict(zip(_IMPORT_HEADER, cells[: len(_IMPORT_HEADER)], strict=True)))
    return rows


def _render_resources(lines: list[str], rows: list[dict[str, str]]) -> str:
    table_lines = [
        _render_table_row(_IMPORT_HEADER),
        "|" + "|".join(["---"] * len(_IMPORT_HEADER)) + "|",
        *[_render_table_row([row.get(col, "") for col in _IMPORT_HEADER]) for row in rows],
    ]
    section_start = next(
        (i for i, line in enumerate(lines) if line.strip() == _IMPORT_SECTION), None
    )
    if section_start is None:
        body = list(lines)
        while body and not body[-1].strip():
            body.pop()
        body += ["", _IMPORT_SECTION, "", *table_lines]
        return "\n".join(body).rstrip("\n") + "\n"

    section_end = len(lines)
    for i in range(section_start + 1, len(lines)):
        if lines[i].startswith("## "):
            section_end = i
            break
    block_start: int | None = None
    block_end: int | None = None
    for i in range(section_start + 1, section_end):
        if lines[i].strip().startswith("|"):
            if block_start is None:
                block_start = i
            block_end = i + 1
    if block_start is not None and block_end is not None:
        new_lines = [*lines[:block_start], *table_lines, *lines[block_end:]]
    else:
        insert_at = section_start + 1
        if insert_at < len(lines) and not lines[insert_at].strip():
            insert_at += 1
            new_lines = [*lines[:insert_at], *table_lines, "", *lines[insert_at:]]
        else:
            new_lines = [*lines[:insert_at], "", *table_lines, *lines[insert_at:]]
    return "\n".join(new_lines).rstrip("\n") + "\n"


def _is_within(path: Path, directory: Path) -> bool:
    return path == directory or directory in path.parents


def _is_managed_workspace_path(path: Path, ws: Path) -> bool:
    """工作区受管路径：受管目录下的文件与根目录受管文件，不参与导入（§2）。"""
    if path == ws or not _is_within(path, ws):
        return False
    parts = path.relative_to(ws).parts
    if not parts:
        return False
    if parts[0] in _MANAGED_IMPORT_DIRS:
        return True
    return len(parts) == 1 and parts[0] in _MANAGED_ROOT_FILES


def _collect_import_inputs(inputs: list[Path], ws: Path) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for raw in inputs:
        path = raw.expanduser().resolve()
        if path.is_dir():
            candidates = sorted((p for p in path.rglob("*") if p.is_file()), key=lambda p: str(p))
        else:
            candidates = [path]
        for candidate in candidates:
            resolved = candidate.resolve()
            if _is_managed_workspace_path(resolved, ws):
                continue
            if resolved not in seen:
                seen.add(resolved)
                files.append(resolved)
    return files


def _ensure_raw(raw_dir: Path, src: Path, sha: str) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    candidate = raw_dir / src.name
    if not candidate.exists():
        shutil.copy2(src, candidate)
        return candidate
    if _sha256_file(candidate) == sha:
        return candidate
    target = raw_dir / f"{src.stem}.{sha[:8]}{src.suffix}"
    if target.exists():
        if _sha256_file(target) == sha:
            return target
        target = raw_dir / f"{src.stem}.{sha}{src.suffix}"
        if target.exists():
            return target
    shutil.copy2(src, target)
    return target


def _md_owner(path: Path) -> str | None:
    """读 md 首行溯源注释里的 source；不是本管线产物（或读不到）时返回 None。"""
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            first_line = fh.readline(8192)
    except OSError:
        return None
    match = _PROVENANCE_SOURCE_RE.match(first_line)
    return match.group(1) if match else None


def _md_available(candidate: Path, source_rel: str) -> bool:
    """md 路径可用：不存在，或已存在且溯源 source 就是本来源（重跑沿用原名）。"""
    return not candidate.exists() or _md_owner(candidate) == source_rel


def _resolve_md_path(md_dir: Path, raw_path: Path, sha: str, source_rel: str) -> Path:
    """按 §2 冲突规则选 md 文件名：`<stem>.md` → `<stem>.<ext>.md` → `<stem>.<sha8>.md`。"""
    stem = raw_path.stem
    ext = raw_path.suffix.lstrip(".").lower()
    candidates = [f"{stem}.md"]
    if ext:
        candidates.append(f"{stem}.{ext}.md")
    candidates.extend([f"{stem}.{sha[:8]}.md", f"{stem}.{sha}.md"])
    for name in candidates:
        candidate = md_dir / name
        if _md_available(candidate, source_rel):
            return candidate
    counter = 2
    while True:
        candidate = md_dir / f"{stem}.{sha[:8]}-{counter}.md"
        if _md_available(candidate, source_rel):
            return candidate
        counter += 1


def _archive_raw(raw_path: Path, old_sha: str) -> Path | None:
    """同名修复：旧 raw 改名归档为 `<stem>.<旧sha8><ext>`，不覆盖已有归档。"""
    if not raw_path.exists():
        return None
    old_sha = old_sha or _sha256_file(raw_path)
    old_content_sha = _sha256_file(raw_path)
    targets = [
        raw_path.with_name(f"{raw_path.stem}.{old_sha[:8]}{raw_path.suffix}"),
        raw_path.with_name(f"{raw_path.stem}.{old_sha}{raw_path.suffix}"),
    ]
    counter = 2
    while True:
        for target in targets:
            if not target.exists():
                raw_path.rename(target)
                return target
            if _sha256_file(target) == old_content_sha:
                raw_path.unlink()
                return target
        targets = [raw_path.with_name(f"{raw_path.stem}.{old_sha[:8]}-{counter}{raw_path.suffix}")]
        counter += 1


def _md_is_valid(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size == 0:
            return False
        data = path.read_bytes()
    except OSError:
        return False
    return bool(data.strip()) and b"\x00" not in data


def _import_type_label(kind: str, status: str, tool: str) -> str:
    if kind == "pdf":
        if status == importers.NEED_OCR or tool.lower().startswith("mineru"):
            return "扫描PDF"
        return "PDF"
    return _IMPORT_TYPE_LABELS.get(kind, "未知")


def _provenance_line(source_rel: str, sha: str, tool: str, converted_at: str) -> str:
    return (
        f'<!-- syllab:import source="{source_rel}" sha256="{sha}" '
        f'tool="{tool}" status="{importers.CONVERTED}" converted="{converted_at}" -->'
    )


def _import_one(
    src: Path,
    raw_dir: Path,
    md_dir: Path,
    rows: list[dict[str, str]],
    hash_index: dict[str, dict[str, str]],
    source_index: dict[str, dict[str, str]],
    offline: bool = False,
) -> tuple[dict[str, object], str, str]:
    try:
        sha = _sha256_file(src)
        existing = hash_index.get(sha)
        archive_note = ""
        if existing is not None:
            # 幂等键是 SHA-256（全局唯一）：同 hash 只认已有那一行（即使文件名不同）
            source_rel = existing["来源"]
            raw_path = raw_dir / Path(source_rel).name
            if not raw_path.exists():
                raw_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, raw_path)
            md_path = _resolve_md_path(md_dir, raw_path, sha, source_rel)
            md_rel = f"resources/md/{md_path.name}"
            if existing["状态"] == importers.CONVERTED and _md_is_valid(md_path):
                if source_rel == f"resources/raw/{src.name}":
                    reason = "已处理，跳过"
                    line = f"跳过 {src.name} → {md_rel}（已处理）"
                else:
                    reason = f"与已登记来源 {source_rel} 同内容（跳过）"
                    line = f"跳过 {src.name} → {reason}"
                record: dict[str, object] = {
                    "source": source_rel,
                    "type": existing["类型"],
                    "tool": existing["转换工具+版本"],
                    "status": importers.CONVERTED,
                    "md": md_rel,
                    "reason": reason,
                    "sha256": sha,
                }
                return record, line, "skipped"
        else:
            same_name_rel = f"resources/raw/{src.name}"
            same_name_row = source_index.get(same_name_rel)
            if same_name_row is not None and same_name_row["状态"] != importers.CONVERTED:
                # 同名修复：旧行 待处理 / 需 OCR；旧 raw 改名归档，新 raw 用原名，原地更新旧行
                raw_dir.mkdir(parents=True, exist_ok=True)
                raw_path = raw_dir / src.name
                archived = _archive_raw(raw_path, same_name_row["SHA-256"])
                shutil.copy2(src, raw_path)
                source_rel = same_name_rel
                existing = same_name_row
                if archived is not None:
                    archive_note = f"（同名修复：旧原件归档为 {archived.name}）"
            else:
                raw_path = _ensure_raw(raw_dir, src, sha)
                source_rel = f"resources/raw/{raw_path.name}"
        md_path = _resolve_md_path(md_dir, raw_path, sha, source_rel)
        md_rel = f"resources/md/{md_path.name}"
        try:
            kind = importers.detect(raw_path).kind
        except OSError:
            kind = "unknown"
        result = importers.convert(raw_path, offline=offline)
        type_label = _import_type_label(kind, result.status, result.tool)
        md_out: str | None = None
        if result.status == importers.CONVERTED:
            converted_at = datetime.now().astimezone().isoformat(timespec="seconds")
            comment = _provenance_line(source_rel, sha, result.tool, converted_at)
            body = result.md_text.lstrip("\n")
            if not body.endswith("\n"):
                body += "\n"
            _atomic_write_text(md_path, f"{comment}\n\n{body}")
            md_out = md_rel
        purpose = existing.get("用途", "").strip() if existing is not None else ""
        if not purpose:
            purpose = "待补充"
        new_row = {
            "资料": raw_path.stem,
            "类型": type_label,
            "来源": source_rel,
            "转换工具+版本": result.tool,
            "状态": result.status,
            "用途": purpose,
            "SHA-256": sha,
        }
        if existing is not None:
            old_sha = existing["SHA-256"]
            existing.update(new_row)
            row = existing
            if old_sha != sha and hash_index.get(old_sha) is row:
                hash_index.pop(old_sha, None)
            hash_index[sha] = row
            source_index[source_rel] = row
        else:
            rows.append(new_row)
            hash_index[sha] = new_row
            source_index[source_rel] = new_row
            row = new_row
        reason = result.reason
        if result.status == importers.CONVERTED:
            line = f"已转换 {src.name} → {md_out}{archive_note}"
            if reason:
                line += f"（{reason}）"
        else:
            line = f"{result.status} {src.name} → {reason or '转换失败'}{archive_note}"
        record = {
            "source": source_rel,
            "type": row["类型"],
            "tool": row["转换工具+版本"],
            "status": row["状态"],
            "md": md_out,
            "reason": reason,
            "sha256": sha,
        }
        return record, line, result.status
    except OSError as exc:
        reason = f"处理失败：{exc}"
        record = {
            "source": str(src),
            "type": "未知",
            "tool": "—",
            "status": importers.PENDING,
            "md": None,
            "reason": reason,
            "sha256": "",
        }
        return record, f"待处理 {src.name} → {reason}", importers.PENDING


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------


@app.command()
def init(
    course: str = typer.Argument(..., help="课程短名，例如 c51"),
    path: Path = typer.Option(Path("."), "--path", "-p", help="工作区父目录"),
) -> None:
    """建立课程工作区。"""
    target = path.expanduser().resolve() / f"{course}-course"
    if target.exists():
        console.print(f"[red]目录已存在：[/red]{target}")
        raise typer.Exit(2)
    shutil.copytree(TEMPLATE_DIR, target)
    for p in target.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".md", ".html", ".css", ".js", ".json"}:
            text = _read(p)
            p.write_text(text.replace("{{COURSE}}", course), encoding="utf-8")
    console.print(
        Panel(
            f"课程工作区已建立：[bold]{target}[/bold]\n\n"
            f"下一步：\n"
            f"  1. 编辑 MISSION.md，写清为什么学\n"
            f"  2. 编辑 syllabus.md，排课节\n"
            f"  3. 运行 [cyan]syllab check {target.name}[/cyan]\n"
            f"  4. （可选）把工作区的 .mcp.json 片段加进支持 MCP 的宿主"
            f"（见 README「MCP 接入」），或在终端跑 syllab mcp .",
            title="课谱 · init",
            border_style="cyan",
        )
    )


@app.command("import")
def import_cmd(
    inputs: list[Path] = typer.Argument(..., help="文件或目录，可多个"),
    workspace: Path = typer.Option(Path("."), "--workspace", help="课程工作区"),
    offline: bool = typer.Option(
        False, "--offline", help="不调用模型与网络（扫描 PDF 直接标需 OCR）"
    ),
    json_output: bool = typer.Option(False, "--json", help="输出 JSON 数组"),
) -> None:
    """把资料原件与转换产物导入工作区并登记到 RESOURCES.md。"""
    for raw in inputs:
        if not raw.expanduser().exists():
            typer.echo(f"输入不存在：{raw}")
            raise typer.Exit(2)
    ws = _resolve_workspace(workspace)
    files = _collect_import_inputs(inputs, ws)
    if not files:
        typer.echo("没有可导入的文件")
        raise typer.Exit(2)
    raw_dir = ws / "resources" / "raw"
    md_dir = ws / "resources" / "md"
    raw_dir.mkdir(parents=True, exist_ok=True)
    md_dir.mkdir(parents=True, exist_ok=True)
    resources_path = ws / "RESOURCES.md"
    lock_path = ws / "RESOURCES.md.lock"
    try:
        _acquire_lock(lock_path, _RESOURCES_LOCK_TIMEOUT)
    except TimeoutError:
        typer.echo(
            f"无法获取锁文件 {lock_path.name}（等待超过 {_RESOURCES_LOCK_TIMEOUT:g} 秒），请稍后重试"
        )
        raise typer.Exit(2) from None
    try:
        original = (
            _read(resources_path) if resources_path.is_file() else f"# 资料清单 · {ws.name}\n"
        )
        lines = _ensure_schema_marker(original.splitlines())
        rows = _parse_import_rows(lines)
        hash_index: dict[str, dict[str, str]] = {}
        source_index: dict[str, dict[str, str]] = {}
        for row in rows:
            if row["SHA-256"]:
                hash_index.setdefault(row["SHA-256"], row)
            if row["来源"]:
                source_index.setdefault(row["来源"], row)
        records: list[dict[str, object]] = []
        output_lines: list[str] = []
        converted = pending = need_ocr = skipped = 0
        for src in files:
            record, line, outcome = _import_one(
                src, raw_dir, md_dir, rows, hash_index, source_index, offline=offline
            )
            records.append(record)
            output_lines.append(line)
            if outcome == "skipped":
                skipped += 1
            elif outcome == importers.CONVERTED:
                converted += 1
            elif outcome == importers.NEED_OCR:
                need_ocr += 1
            else:
                pending += 1
        new_text = _render_resources(lines, rows)
        if new_text != original:
            _atomic_write_text(resources_path, new_text)
    finally:
        _release_lock(lock_path)
    if json_output:
        typer.echo(json.dumps(records, ensure_ascii=False, indent=2))
    else:
        for line in output_lines:
            typer.echo(line)
        typer.echo(
            f"共 {len(files)} 个：{converted} 已转换，{pending} 待处理，"
            f"{need_ocr} 需 OCR（跳过 {skipped} 个已处理）"
        )
    if pending or need_ocr:
        raise typer.Exit(1)


@app.command()
def plan(
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
    json_output: bool = typer.Option(False, "--json", help="输出 JSON"),
) -> None:
    """按依赖顺序列出课节。"""
    ws = _resolve_workspace(workspace)
    lessons = _plan_lessons(ws)
    if not lessons:
        console.print("[red]syllabus.md 中没有找到课节。[/red]")
        raise typer.Exit(2)
    if json_output:
        console.print_json(json.dumps({"course": ws.name, "lessons": lessons}, ensure_ascii=False))
        return

    table = Table(title=f"课节计划 · {ws.name}")
    table.add_column("课号", style="cyan", no_wrap=True)
    table.add_column("主题")
    table.add_column("前置", style="dim")
    for item in lessons:
        prerequisites = item["prerequisites"]
        assert isinstance(prerequisites, list)
        table.add_row(
            str(item["number"]),
            str(item["title"]),
            "、".join(prerequisites) if prerequisites else "—",
        )
    console.print(table)


@app.command()
def check(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """检查课件的教学规范（确定性规则，不调用模型）。"""
    ws = _resolve_workspace(workspace)
    lessons = _lesson_files(ws)
    if not lessons:
        console.print(f"[red]没有找到 lessons/*.html：[/red]{ws}")
        raise typer.Exit(2)

    rows: list[tuple[str, str, str, str]] = []
    errors = 0
    warnings = 0

    for index, path in enumerate(lessons, start=1):
        html = _read(path)
        number = _lesson_number(path)
        current = number if number is not None else index

        if re.search(r"\$[^$\n]{1,200}\$", html):
            rows.append(
                (path.name, "R1 公式残留", "错误", "正文里有 $...$ LaTeX 源码，纯文件打开不会渲染")
            )
            errors += 1

        if "notes-panel.css" not in html or "notes-panel.js" not in html:
            rows.append((path.name, "R2 笔记面板", "错误", "缺少 notes-panel.css / notes-panel.js"))
            errors += 1

        if not re.search(r"class=[\"'][^\"']*\bquiz\b", html):
            rows.append((path.name, "R3 练习", "错误", "没有 .quiz 练习块"))
            errors += 1

        if number is None:
            rows.append((path.name, "R4 课号", "错误", "文件名必须是 NNNN-*.html"))
            errors += 1
        elif number != index:
            rows.append((path.name, "R4 课号", "错误", f"课号不连续，期望 {index:04d}"))
            errors += 1

        for ref in re.findall(r"(?:第\s*|lesson-)(\d{4})", html):
            if int(ref) > current:
                rows.append((path.name, "R5 前向引用", "错误", f"引用了第 {ref} 课，学生还没学到"))
                errors += 1

        if "前置" not in html:
            rows.append((path.name, "前置清单", "提醒", "没有写“前置概念”，学生不知道需要先会什么"))
            warnings += 1

    table = Table(title=f"课谱 · 教学规范检查 · {ws.name}")
    table.add_column("课节", style="cyan", no_wrap=True)
    table.add_column("规则", no_wrap=True)
    table.add_column("级别", no_wrap=True)
    table.add_column("说明")
    for row in rows:
        style = "red" if row[2] == "错误" else "yellow"
        table.add_row(row[0], row[1], f"[{style}]{row[2]}[/{style}]", row[3])

    if rows:
        console.print(table)
    else:
        console.print(
            Panel("全部通过：没有发现规范问题。", title="课谱 · check", border_style="green")
        )

    console.print(f"\n共 {len(lessons)} 课：{errors} 个错误，{warnings} 个提醒。")
    if errors:
        console.print("[red]有错误，先修完再继续。[/red]")
        raise typer.Exit(1)


@app.command()
def status(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """一屏学习台：进度、下一课、最近记录。"""
    ws = _resolve_workspace(workspace)
    lessons = _lesson_files(ws)
    records = _record_files(ws)
    notes = _count_notes(ws)
    recorded = {p.name[:4] for p in records if re.match(r"^\d{4}-", p.name)}
    done = sum(1 for p in lessons if (p.name[:4] in recorded))
    total = len(lessons) or 1
    ratio = int(done / total * 20)
    bar = "█" * ratio + "░" * (20 - ratio)

    next_lesson = "—"
    for p in lessons:
        if p.name[:4] not in recorded:
            next_lesson = p.stem
            break

    recent = "还没有学习记录。"
    if records:
        lines = [
            ln.strip()
            for ln in _read(records[-1]).splitlines()
            if ln.strip() and not ln.startswith("#")
        ]
        recent = "\n".join(lines[:3]) or "（记录为空）"

    body = Text()
    body.append(f"{ws.name}\n\n", style="bold cyan")
    body.append(f"进度  {bar}  {done}/{len(lessons)} 课\n", style="green")
    body.append(f"下一课  {next_lesson}\n", style="bold")
    body.append(f"记录  {len(records)} 份 · 笔记 {notes} 条\n\n", style="dim")
    body.append("最近记录\n", style="bold")
    body.append(recent + "\n", style="dim")
    body.append("\n下一步：syllab check / syllab export", style="cyan")
    console.print(Panel(body, title="课谱 · 今日学习台", border_style="cyan"))


@app.command()
def export(
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
    out: Path = typer.Option(Path("site"), "--out", "-o", help="输出目录"),
) -> None:
    """导出可分享的静态课程站。"""
    ws = _resolve_workspace(workspace)
    lessons = _lesson_files(ws)
    target = (ws / out).resolve() if not out.is_absolute() else out
    if target.exists():
        shutil.rmtree(target)
    (target / "lessons").mkdir(parents=True)
    (target / "assets").mkdir(parents=True)

    for p in lessons:
        shutil.copy2(p, target / "lessons" / p.name)
    assets = ws / "assets"
    if assets.is_dir():
        for p in assets.iterdir():
            if p.is_file():
                shutil.copy2(p, target / "assets" / p.name)

    items = []
    for p in lessons:
        title = p.stem
        m = re.search(r"<title>(.*?)</title>", _read(p), re.S | re.I)
        if m:
            title = re.sub(r"\s+", " ", m.group(1)).strip()
        items.append(f'<li><a href="lessons/{p.name}">{html_escape(title)}</a></li>')
    items.append('<li><a href="review.html">复习清单 · 笔记与卡点</a></li>')

    safe_name = html_escape(ws.name)
    index_html = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>课谱 · {safe_name}</title>
<style>
:root {{ color-scheme: dark; }}
body {{ margin:0; font-family:"Segoe UI","Microsoft YaHei",sans-serif; background:#0b1020; color:#e8eefc; }}
main {{ max-width:860px; margin:0 auto; padding:56px 24px 80px; }}
h1 {{ font-size:38px; margin:0 0 8px; }}
p.lead {{ color:#9fb0d0; margin:0 0 32px; }}
ul {{ list-style:none; padding:0; }}
li {{ background:#141b32; border:1px solid #24304f; border-radius:12px; margin:10px 0; }}
a {{ display:block; padding:16px 18px; color:#e8eefc; text-decoration:none; }}
a:hover {{ background:#1a2340; }}
footer {{ color:#6f7f9f; margin-top:40px; font-size:13px; }}
</style>
<main>
<h1>课谱 · {safe_name}</h1>
<p class="lead">一条命令开一门课。把 AI 家教变成可检查、可复习的学习工程。</p>
<ul>{"".join(items)}</ul>
<footer>由 <code>syllab export</code> 生成 · {len(lessons)} 课</footer>
</main></html>"""
    (target / "index.html").write_text(index_html, encoding="utf-8")

    review_md = ws / "review.md"
    if review_md.is_file():
        review_body = _render_review_markdown(_read(review_md))
    else:
        review_body = "<p>还没有 review.md，先运行 <code>syllab review</code>。</p>"
    review_page = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>复习清单 · {safe_name}</title>
<style>
:root {{ color-scheme: dark; }}
body {{ margin:0; font-family:"Segoe UI","Microsoft YaHei",sans-serif; background:#0b1020; color:#e8eefc; }}
main {{ max-width:860px; margin:0 auto; padding:40px 24px 80px; }}
a.back {{ color:#9fb0d0; text-decoration:none; font-size:14px; }}
a.back:hover {{ color:#e8eefc; }}
h1 {{ font-size:32px; margin:24px 0 16px; }}
h2 {{ font-size:20px; margin:32px 0 12px; color:#c9d6ee; }}
p {{ color:#c3cee4; line-height:1.7; }}
ul {{ padding-left:22px; }}
li {{ margin:8px 0; line-height:1.7; color:#dbe4f5; }}
code {{ background:#141b32; padding:2px 6px; border-radius:4px; }}
footer {{ color:#6f7f9f; margin-top:40px; font-size:13px; }}
</style>
<main>
<a class="back" href="./index.html">← 返回首页</a>
{review_body}
<footer>由 <code>syllab export</code> 生成 · 笔记原文不随站点导出</footer>
</main></html>"""
    (target / "review.html").write_text(review_page, encoding="utf-8")
    console.print(
        Panel(
            f"已导出：[bold]{target}[/bold]\n打开 {target / 'index.html'}",
            title="课谱 · export",
            border_style="green",
        )
    )


def _port_in_use(host: str, port: int) -> bool:
    """探测端口是否已有服务在听。

    `server.py` 的 HTTPServer 开了 `allow_reuse_address`，Windows 下允许两个进程
    绑同一端口、不会抛 OSError；先 connect 探一次，保证端口被占用时能按规格报错。
    """
    if port <= 0:
        return False
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.2)
        try:
            return probe.connect_ex((host, port)) == 0
        except OSError:
            return False


@app.command()
def serve(
    workspace: Path = typer.Option(Path("."), "--workspace", help="课程工作区"),
    host: str = typer.Option("127.0.0.1", "--host", help="监听地址（只允许本机）"),
    port: int = typer.Option(8765, "--port", help="监听端口"),
) -> None:
    """启动本地笔记服务：课节页直接写 .notes/*.jsonl。"""
    if host not in {"127.0.0.1", "localhost", "::1"}:
        console.print("[red]只允许本机地址：[/red]--host 用 127.0.0.1 / localhost / ::1。")
        raise typer.Exit(2)
    ws = _resolve_workspace(workspace)
    if _port_in_use(host, port):
        console.print(f"[red]端口 {port} 已被占用：[/red]换一个端口重试：--port {port + 1}")
        raise typer.Exit(2)
    try:
        run_server(ws, host, port)
    except OSError as exc:
        console.print(f"[red]端口 {port} 无法监听：[/red]{exc}\n换一个端口重试：--port {port + 1}")
        raise typer.Exit(2) from exc


@app.command()
def lesson(
    number: str = typer.Argument(..., help="课号，例如 0003"),
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
) -> None:
    """输出一课的生成提示词，不写入任何文件。"""
    if not re.fullmatch(r"[0-9]{4}", number):
        console.print("[red]课号必须是 4 位数字，例如 0002。[/red]")
        raise typer.Exit(2)
    ws = _resolve_workspace(workspace)
    lessons = _plan_lessons(ws)
    selected = next((item for item in lessons if item["number"] == number), None)
    if selected is None:
        console.print(f"[red]syllabus.md 中找不到第 {number} 课。[/red]")
        raise typer.Exit(2)
    terms = _glossary_terms(ws, number)
    prerequisites = selected["prerequisites"]
    assert isinstance(prerequisites, list)
    prerequisite_text = "、".join(prerequisites) if prerequisites else "无"
    terms_text = "\n".join(f"- {term}" for term in terms) or "- 暂无本课之前的术语。"
    prompt = f"""你在课程工作区 {ws} 中生成第 {number} 课。

课程信息：
- 课号：{number}
- 标题：{selected["title"]}
- 前置：{prerequisite_text}
- 术语：
{terms_text}

先读：
- MISSION.md
- syllabus.md
- reference/glossary.md
- 已存在的 lessons/ 与 records/

生成要求：
1. 文件名为 {number}-<dash-case>.html，只生成本课，不修改其他课节。
2. 开头写“前置概念”清单；只引用更低课号的内容。
3. 结论先行，机制讲解用自己的话，并给出一个可验证实验。
4. 公式用 HTML 的 <sup>/<sub>，不写 $...$。
5. 至少 3 个 .quiz，选项字数接近，正确答案位置打散。
6. 引入 ../assets/notes-panel.css 和 ../assets/notes-panel.js。
7. 结尾给“出错时怎么查”和可信来源；不编造来源或实验数据。

验收标准：
- 文件名以 {number}- 开头，页面包含标题、前置概念、术语、机制讲解、实验、quiz、自测与来源。
- 没有前向引用、LaTeX 残留或缺失的笔记面板资源。
- 学生能独立完成实验，并通过 quiz 检验理解。
"""
    console.print(Panel(prompt, title=f"课谱 · lesson {number}", border_style="cyan"))


@app.command()
def notes(
    target: list[str] = typer.Argument(None, help="课程工作区；或 import <文件.jsonl>"),
    json_output: bool = typer.Option(False, "--json", help="输出 JSON"),
    workspace: Path = typer.Option(Path("."), "--workspace", help="课程工作区（notes import 用）"),
) -> None:
    """按课号汇总笔记；`syllab notes import <文件.jsonl>` 合并离线队列。"""
    args = list(target or [])
    if args and args[0] == "import":
        if len(args) != 2:
            typer.echo("用法：syllab notes import <文件.jsonl> [--workspace <工作区>] [--json]")
            raise typer.Exit(2)
        _notes_import(Path(args[1]), workspace, json_output)
        return
    if len(args) > 1:
        typer.echo("用法：syllab notes [工作区] [--json]")
        raise typer.Exit(2)

    ws = _resolve_workspace(Path(args[0]) if args else workspace)
    files = _note_files(ws)
    counts: dict[str, int] = {}
    for path in files:
        for line_number, line in enumerate(_read(path).splitlines(), start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                console.print(f"[red]笔记 JSON 格式错误：[/red]{path.name} 第 {line_number} 行")
                raise typer.Exit(2) from exc
            if not isinstance(row, dict):
                console.print(f"[red]笔记 JSON 必须是对象：[/red]{path.name} 第 {line_number} 行")
                raise typer.Exit(2)
            number = next(
                (
                    row[key]
                    for key in ("lesson", "lesson_id", "lesson_number", "number")
                    if key in row
                ),
                None,
            )
            if number is None:
                match = re.match(r"^(\d{4})", path.name)
                number = match.group(1) if match else None
            number = str(number)
            if not re.fullmatch(r"\d{4}", number):
                console.print(f"[red]无法识别笔记课号：[/red]{path.name} 第 {line_number} 行")
                raise typer.Exit(2)
            counts[number] = counts.get(number, 0) + 1

    lessons = [{"number": number, "count": counts[number]} for number in sorted(counts)]
    if json_output:
        console.print_json(
            json.dumps(
                {"course": ws.name, "total": sum(counts.values()), "lessons": lessons},
                ensure_ascii=False,
            )
        )
        return
    if not lessons:
        console.print("还没有笔记。在课程页里标注疑问后，会写入 .notes/*.jsonl。")
        return

    table = Table(title="课谱 · 笔记")
    table.add_column("课号", style="cyan", no_wrap=True)
    table.add_column("笔记条数", justify="right")
    for item in lessons:
        table.add_row(str(item["number"]), str(item["count"]))
    console.print(table)
    console.print(f"共 {sum(counts.values())} 条笔记。")


def _notes_import(file: Path, workspace: Path, json_output: bool) -> None:
    """`syllab notes import`：逐行校验离线队列，合法的整批合并进 .notes/*.jsonl。"""
    source = file.expanduser()
    if not source.is_file():
        typer.echo(f"文件不存在：{file}")
        raise typer.Exit(2)
    try:
        # 兼容 Windows PowerShell 5.1 默认写入的 UTF-8 BOM。
        text = source.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        typer.echo(f"无法读取文件：{file}（{exc}）")
        raise typer.Exit(2) from exc
    ws = _resolve_workspace(workspace)

    valid: list[dict[str, object]] = []
    errors: list[str] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError:
            errors.append(f"第 {line_number} 行：不是合法 JSON")
            continue
        if not isinstance(raw, dict):
            errors.append(f"第 {line_number} 行：不是 JSON 对象")
            continue
        try:
            valid.append(normalize_note(raw, source.name))
        except ValueError as exc:
            errors.append(f"第 {line_number} 行：{exc}")

    try:
        outcome = merge_notes(ws, valid, filename_prefix=source.name)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc
    except OSError as exc:
        console.print(f"[red]写入笔记失败：[/red]{exc}")
        raise typer.Exit(2) from exc

    saved = int(outcome["saved"])
    duplicate = int(outcome["skipped"])
    skipped = duplicate + len(errors)
    if json_output:
        typer.echo(
            json.dumps(
                {"saved": saved, "skipped": skipped, "duplicate": duplicate, "errors": errors},
                ensure_ascii=False,
            )
        )
    else:
        typer.echo(f"已导入 {saved} 条，跳过 {skipped} 条（重复 {duplicate} 条）")
        for error in errors:
            typer.echo(error)
    if errors:
        raise typer.Exit(1)


@app.command()
def review(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """按“学会了 / 卡点 / 下一步”生成复习清单。"""
    ws = _resolve_workspace(workspace)
    records = _record_files(ws)
    sections: dict[str, list[str]] = {"学会了": [], "卡点": [], "下一步": []}
    for path in records:
        for line in _read(path).splitlines():
            match = re.match(r"^\s*(?:[-*]\s*)?(学会了|卡点|下一步)\s*[:：]\s*(.+)$", line)
            if match:
                category, content = match.group(1), match.group(2).strip()
                sections[category].append(f"- {content}（{path.stem}）")

    lines = [f"# 复习清单 · {ws.name}", ""]
    if not records:
        lines.extend(["还没有学习记录。", ""])
    for category, items in sections.items():
        lines.append(f"## {category}")
        lines.extend(items or ["- 暂无。"])
        lines.append("")

    lines.append("## 笔记")
    try:
        note_rows = read_notes(ws)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc
    if not note_rows:
        lines.append("- 暂无。")
    else:
        for row in note_rows:
            lesson_label = str(row.get("lesson") or "").strip()
            quote = re.sub(r"\s+", " ", str(row.get("quote") or "")).strip()
            body = re.sub(r"\s+", " ", str(row.get("note") or "")).strip()
            entry = f"- [{lesson_label}]"
            if quote:
                entry += f" “{_truncate(quote, 40)}”"
            entry += f" → {_truncate(body, 80)}"
            lines.append(entry)
    lines.append("")

    out = ws / "review.md"
    try:
        out.write_text("\n".join(lines), encoding="utf-8")
    except OSError as exc:
        console.print(f"[red]无法写入 review.md：[/red]{out}（{exc}）")
        raise typer.Exit(2) from exc
    console.print(Panel(f"已生成：[bold]{out}[/bold]", title="课谱 · review", border_style="green"))


@app.command()
def handoff(
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
    out: Path = typer.Option(
        Path("handoff.md"), "--out", help="输出路径（默认 <工作区>/handoff.md）"
    ),
    stdout: bool = typer.Option(False, "--stdout", help="只打印交接包，不写文件"),
    json_output: bool = typer.Option(False, "--json", help="输出 JSON 摘要"),
) -> None:
    """生成零上下文新会话必读的交接包 handoff.md（7 节）。"""
    ws = _resolve_workspace(workspace)
    try:
        text = build_handoff(ws)
        summary = handoff_summary(ws)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc
    out_path = out.expanduser()
    target = out_path if out_path.is_absolute() else ws / out_path
    try:
        display = target.resolve().relative_to(ws.resolve()).as_posix()
    except ValueError:
        display = str(target.resolve())
    summary["path"] = display
    if not stdout:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            _atomic_write_text(target, text)
        except OSError as exc:
            console.print(f"[red]无法写入交接包：[/red]{target}（{exc}）")
            raise typer.Exit(2) from exc
    if json_output:
        typer.echo(json.dumps(summary, ensure_ascii=False, indent=2))
    elif stdout:
        typer.echo(text, nl=False)
    else:
        typer.echo(f"已生成交接包：{target}（{summary['chars']} 字）")


# ---------------------------------------------------------------------------
# mcp（P3-1，stdio MCP 服务，规格见 docs/mcp.md）
# ---------------------------------------------------------------------------


@app.command()
def mcp(
    workspace: Path | None = typer.Argument(
        None, help="课程工作区（默认 SYLLAB_WORKSPACE 或当前目录）"
    ),
) -> None:
    """启动 stdio MCP 服务：check/status/lesson/handoff 暴露为 tools。"""
    stderr_reconfigure = getattr(sys.stderr, "reconfigure", None)
    if stderr_reconfigure is not None:
        with contextlib.suppress(ValueError, OSError):
            stderr_reconfigure(encoding="utf-8", errors="replace")
    env_workspace = os.environ.get("SYLLAB_WORKSPACE", "").strip()
    if workspace is not None:
        candidate = workspace
    elif env_workspace:
        candidate = Path(env_workspace)
    else:
        candidate = Path(".")
    expanded = candidate.expanduser()
    if not expanded.exists():
        typer.echo(f"找不到课程工作区：{expanded}（需要包含 lessons/ 目录）", err=True)
        raise typer.Exit(2)
    try:
        ws = _resolve_workspace(expanded)
    except typer.BadParameter as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from None
    typer.echo(
        f"课谱 MCP 服务（stdio）· 工作区：{ws.resolve()} · 协议：{mcp_server.DEFAULT_PROTOCOL_VERSION}",
        err=True,
    )
    stdout_reconfigure = getattr(sys.stdout, "reconfigure", None)
    if stdout_reconfigure is not None:
        with contextlib.suppress(ValueError, OSError):
            stdout_reconfigure(encoding="utf-8", newline="\n")
    raw_in = getattr(sys.stdin, "buffer", None)
    try:
        if raw_in is not None and callable(getattr(raw_in, "readline", None)):
            code = mcp_server.serve_stdio(ws, raw_in, sys.stdout)
        else:
            stdin_reconfigure = getattr(sys.stdin, "reconfigure", None)
            if stdin_reconfigure is not None:
                with contextlib.suppress(ValueError, OSError):
                    stdin_reconfigure(encoding="utf-8")
            code = mcp_server.serve(ws, sys.stdin, sys.stdout)
    except KeyboardInterrupt:
        code = 0
    if code:
        raise typer.Exit(code)


# ---------------------------------------------------------------------------
# chat（P2-3，可选直连模式，规格见 docs/direct.md）
# ---------------------------------------------------------------------------

_CHAT_ENV = ("SYLLAB_API_BASE", "SYLLAB_API_KEY", "SYLLAB_MODEL")
_DEFAULT_TIMEOUT = 60.0
_SYSTEM_TAIL = (
    "你是这门课的家教。先读上面的交接包；回答问题时按交接包里的教学口径与约束来；不编造来源与数据。"
)
_CHAT_HELP = (
    "命令：\n"
    "  /help           显示本帮助\n"
    "  /model [名字]   查看当前 / 上一个模型与告警；带名字则切换\n"
    "  /handoff        打印 handoff.md 的绝对路径\n"
    "  /exit           退出（/quit 同）\n"
    "其它输入直接作为问题发给模型；对话只在内存，不写任何文件。"
)


@dataclass(frozen=True)
class _ChatConfig:
    api_base: str
    api_key: str = field(repr=False)
    model: str
    timeout: float


class _ChatError(RuntimeError):
    """直连请求失败：消息是给人看的中文原因（key 已打码）。"""


def _mask_key(text: str, key: str) -> str:
    return text.replace(key, "***") if key else text


def _chat_config(model_override: str | None) -> _ChatConfig | None:
    """只读环境变量；缺必填项时打印中文提示并返回 None。"""
    missing = [name for name in _CHAT_ENV if not os.environ.get(name, "").strip()]
    if missing:
        typer.echo(f"未配置直连模式：缺少 {'、'.join(missing)}。")
        typer.echo("设置方式（当前 shell，示例）：")
        typer.echo('  PowerShell：$env:SYLLAB_API_BASE="https://api.deepseek.com/v1"')
        typer.echo('              $env:SYLLAB_API_KEY="<你的 key>"')
        typer.echo('              $env:SYLLAB_MODEL="deepseek-chat"')
        typer.echo("  bash：export SYLLAB_API_BASE=... SYLLAB_API_KEY=... SYLLAB_MODEL=...")
        typer.echo(f"SYLLAB_TIMEOUT 可选（秒，默认 {_DEFAULT_TIMEOUT:g}）。")
        typer.echo(
            "不配置也能继续用外部 Agent + syllab handoff："
            "先跑 syllab handoff <工作区>，把 handoff.md 贴给任意 AI。"
        )
        return None
    timeout_text = os.environ.get("SYLLAB_TIMEOUT", "").strip()
    timeout = _DEFAULT_TIMEOUT
    if timeout_text:
        try:
            parsed = float(timeout_text)
            if not math.isfinite(parsed) or parsed <= 0:
                raise ValueError("timeout must be finite and positive")
            timeout = parsed
        except ValueError:
            typer.echo(
                f"SYLLAB_TIMEOUT={timeout_text} 不是有限正数，按默认 {_DEFAULT_TIMEOUT:g} 秒。"
            )
    return _ChatConfig(
        api_base=os.environ["SYLLAB_API_BASE"].strip(),
        api_key=os.environ["SYLLAB_API_KEY"].strip(),
        model=(model_override or "").strip() or os.environ["SYLLAB_MODEL"].strip(),
        timeout=timeout,
    )


def _chat_post(config: _ChatConfig, model: str, messages: list[dict[str, str]]) -> str:
    """POST {base}/chat/completions（非流式）；失败抛 `_ChatError`（中文原因）。"""
    url = config.api_base.rstrip("/") + "/chat/completions"
    body = json.dumps({"model": model, "messages": messages}, ensure_ascii=False).encode("utf-8")
    try:
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {config.api_key}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=config.timeout) as response:
            status = int(getattr(response, "status", 200))
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = _mask_key(str(exc.reason or "").strip(), config.api_key)
        raise _ChatError(f"接口返回 {exc.code}：{detail or '请求被拒绝'}") from exc
    except TimeoutError as exc:
        raise _ChatError(
            f"请求超时（{config.timeout:g} 秒），检查网络或调大 SYLLAB_TIMEOUT。"
        ) from exc
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise _ChatError(f"网络错误：{_mask_key(str(exc), config.api_key)}") from exc
    if status != 200:
        raise _ChatError(f"接口返回 {status}：检查 SYLLAB_API_BASE 与 key 权限。")
    try:
        payload = json.loads(raw.decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise _ChatError("响应不是 JSON：检查 SYLLAB_API_BASE 是否指向 OpenAI 兼容接口。") from None
    except (KeyError, IndexError, TypeError):
        raise _ChatError("响应格式不对：没有 choices[0].message.content。") from None
    if not isinstance(content, str) or not content.strip():
        raise _ChatError("响应里没有回答内容。")
    return content.strip()


def _chat_model_line(guard: ModelGuard, name: str) -> None:
    """`/model`：无参数看状态，有参数按 `switch_to` 事件打印防呆文案。"""
    if not name:
        state = guard.state()
        previous = state["previous"] or "—"
        alert = "有" if state["alert"] else "无"
        console.print(
            f"当前模型：{state['current']}；上一个模型：{previous}；告警：{alert}",
            soft_wrap=True,
        )
        return
    event = guard.switch_to(name)
    if event == "warning":
        console.print(
            f"⚠ 已切换模型：{guard.previous} → {guard.current}。"
            "上下文不会迁移；新会话请先读 handoff.md（/handoff 看路径）。",
            style="yellow",
            soft_wrap=True,
        )
    elif event == "cleared":
        console.print(f"已切回原模型 {guard.current}，告警解除（期间没有新输入）。", soft_wrap=True)
    else:
        console.print(f"当前已是 {guard.current}。", soft_wrap=True)


@app.command()
def chat(
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
    model: str = typer.Option(None, "--model", help="本次会话的模型（覆盖 SYLLAB_MODEL）"),
) -> None:
    """直连模式（可选）：接 OpenAI 兼容 API，系统提示词 = handoff.md 全文。"""
    config = _chat_config(model)
    if config is None:
        raise typer.Exit(2)
    ws = _resolve_workspace(workspace)
    handoff_path = ws / "handoff.md"
    if handoff_path.is_file():
        handoff_text = _read(handoff_path)
    else:
        try:
            handoff_text = build_handoff(ws)
            _atomic_write_text(handoff_path, handoff_text)
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(2) from exc
        except OSError as exc:
            console.print(f"[red]无法写入交接包：[/red]{handoff_path}（{exc}）")
            raise typer.Exit(2) from exc
        typer.echo(f"已生成 handoff.md：{handoff_path}（想刷新先跑 syllab handoff）")

    host = urllib.parse.urlsplit(config.api_base).hostname or config.api_base
    console.print(f"课谱 · 直连模式：{config.model} @ {host}", soft_wrap=True)
    console.print(f"系统提示词：handoff.md（{len(handoff_text)} 字）", soft_wrap=True)
    console.print(
        "输入 /help 看命令（/model <名字> 切模型、/handoff 看交接包路径、/exit 退出）",
        soft_wrap=True,
    )

    guard = ModelGuard(config.model)
    system_prompt = f"{handoff_text.rstrip()}\n\n{_SYSTEM_TAIL}"
    history: list[dict[str, str]] = []
    while True:
        try:
            line = input("> ")
        except (EOFError, KeyboardInterrupt):
            break
        text = line.strip()
        if not text:
            continue
        if text in {"/exit", "/quit"}:
            break
        if text == "/help":
            typer.echo(_CHAT_HELP)
            continue
        if text == "/handoff":
            typer.echo(str(handoff_path.resolve()))
            continue
        parts = text.split(maxsplit=1)
        if parts[0] == "/model":
            model_arg = parts[1].strip() if len(parts) > 1 else ""
            if model_arg and any(ch.isspace() for ch in model_arg):
                console.print("用法：/model [名字]（模型名不能包含空格）", soft_wrap=True)
                continue
            _chat_model_line(guard, model_arg)
            continue
        guard.record_input()
        messages = [
            {"role": "system", "content": system_prompt},
            *history,
            {"role": "user", "content": text},
        ]
        try:
            answer = _chat_post(config, guard.current, messages)
        except _ChatError as exc:
            console.print(f"[red]请求失败：[/red]{exc}", soft_wrap=True)
            continue
        console.print(answer, soft_wrap=True)
        history.extend(
            [
                {"role": "user", "content": text},
                {"role": "assistant", "content": answer},
            ]
        )


# ---------------------------------------------------------------------------
# setup / doctor（P1-3，规格见 docs/setup.md）
# ---------------------------------------------------------------------------

_SETUP_GROUPS = ("core", "ocr", "legacy-doc")
_GROUP_TITLES = {
    "core": "文本层 PDF / PPTX / DOCX",
    "ocr": "扫描 PDF / MinerU OCR",
    "legacy-doc": "旧 .doc / antiword",
}
_GROUP_CONTENTS = {
    "core": "pymupdf、python-pptx、python-docx",
    "ocr": "MinerU（mineru）",
    "legacy-doc": "antiword（外部命令）",
}
_GROUP_SIZES = {
    "core": "轻（几 MB）",
    "ocr": "重（GB 级模型）",
    "legacy-doc": "小（单文件）",
}
_CORE_TOOLS = (
    ("pymupdf", "pymupdf"),
    ("pptx", "python-pptx"),
    ("docx", "python-docx"),
)
_MINERU_WARNING = (
    "MinerU 体积大（GB 级）、首次运行会下载模型、耗时较长；已有安装可设 SYLLAB_MINERU 跳过安装"
)
_ANTIWORD_HINTS = (
    "Ubuntu/Debian：sudo apt-get install -y antiword",
    "macOS：brew install antiword",
    "Windows（MSYS2）：pacman -S antiword",
)
_STATUS_STYLES = {"ok": "green", "missing": "red", "warn": "yellow"}
_MIN_PYTHON = (3, 11)


@dataclass
class _Check:
    id: str
    status: str
    detail: str
    fix: str


@dataclass
class _Plan:
    group: str
    kind: str
    lines: list[str]
    argv: list[str] | None = None


def _package_version(dist: str) -> str | None:
    try:
        return importlib.metadata.version(dist)
    except importlib.metadata.PackageNotFoundError:
        return None


def _pip_available() -> bool:
    try:
        return importlib.util.find_spec("pip") is not None
    except (ImportError, ValueError):
        return False


def _install_argv(packages: list[str]) -> list[str] | None:
    """优先当前解释器的 pip；没有 pip 但有 uv 时退回 `uv pip install --python`。"""
    if _pip_available():
        return [sys.executable, "-m", "pip", "install", *packages]
    uv = shutil.which("uv")
    if uv:
        return [uv, "pip", "install", "--python", sys.executable, *packages]
    return None


def _format_argv(argv: list[str]) -> str:
    return " ".join(f'"{item}"' if " " in item else item for item in argv)


def _run_command(argv: list[str]) -> int:
    try:
        return subprocess.run(argv, check=False).returncode
    except OSError as exc:
        typer.echo(f"执行失败：{exc}")
        return 1


def _is_windows() -> bool:
    return os.name == "nt"


def _git_antiword_candidates() -> list[Path]:
    """只探测 Git for Windows 自带位置，不改 PATH（docs/setup.md §1）。"""
    program_files = Path(os.environ.get("PROGRAMFILES") or r"C:\Program Files")
    git = program_files / "Git"
    return [
        git / "mingw64" / "bin" / "antiword.exe",
        git / "ucrt64" / "bin" / "antiword.exe",
        git / "usr" / "bin" / "antiword.exe",
    ]


def _find_git_antiword() -> Path | None:
    return next((path for path in _git_antiword_candidates() if path.is_file()), None)


def _doctor_checks(ws: Path) -> list[_Check]:
    """8 项体检，顺序固定；只读不写、不联网。"""
    checks: list[_Check] = []

    missing_parts = [name for name in ("MISSION.md", "syllabus.md") if not (ws / name).is_file()]
    if not (ws / "lessons").is_dir():
        missing_parts.append("lessons/")
    if missing_parts:
        detail = (
            f"缺 {missing_parts[0]}"
            if len(missing_parts) == 1
            else "缺 " + "、".join(missing_parts)
        )
        checks.append(
            _Check(
                "workspace",
                "missing",
                detail,
                "syllab init <课程> --path <目录>",
            )
        )
    else:
        checks.append(_Check("workspace", "ok", "MISSION.md 等齐全", ""))

    notes_name = next((name for name in (".notes", "notes") if (ws / name).is_dir()), None)
    if notes_name is None:
        checks.append(_Check("notes-dir", "warn", "首次保存建 .notes/", ""))
    else:
        checks.append(_Check("notes-dir", "ok", f"{notes_name}/", ""))

    python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if tuple(sys.version_info[:2]) >= _MIN_PYTHON:
        checks.append(_Check("python", "ok", python_version, ""))
    else:
        checks.append(
            _Check("python", "missing", f"{python_version}（需 3.11+）", "升级到 Python 3.11+")
        )

    for check_id, dist in _CORE_TOOLS:
        version = _package_version(dist)
        if version:
            checks.append(_Check(check_id, "ok", version, ""))
        else:
            checks.append(
                _Check(check_id, "missing", f"未安装 {dist}", "syllab setup --group core")
            )

    mineru = find_mineru()
    if mineru:
        checks.append(_Check("mineru", "ok", mineru, ""))
    else:
        checks.append(_Check("mineru", "warn", "未找到（扫描 PDF）", "syllab setup --group ocr"))

    antiword = find_antiword()
    if antiword:
        version = antiword_version(antiword)
        detail = (
            Path(antiword).name if version == "unknown" else f"{version}（{Path(antiword).name}）"
        )
        checks.append(_Check("antiword", "ok", detail, ""))
    elif _find_git_antiword() is None:
        checks.append(
            _Check("antiword", "warn", "未找到（旧 .doc）", "syllab setup --group legacy-doc")
        )
    else:
        checks.append(
            _Check("antiword", "warn", "Git 自带（未启用）", "syllab setup --group legacy-doc")
        )
    return checks


def _group_ready(group: str) -> bool:
    if group == "core":
        return all(_package_version(dist) for _, dist in _CORE_TOOLS)
    if group == "ocr":
        return find_mineru() is not None
    return find_antiword() is not None


def _plan_group(group: str) -> _Plan:
    if group == "core":
        versions = {dist: _package_version(dist) for _, dist in _CORE_TOOLS}
        missing = [dist for _, dist in _CORE_TOOLS if not versions[dist]]
        if not missing:
            detail = "、".join(f"{dist} {versions[dist]}" for _, dist in _CORE_TOOLS)
            lines = [f"已就绪：{detail}"]
            reinstall = _install_argv([dist for _, dist in _CORE_TOOLS])
            if reinstall is not None:
                lines.append(f"可重装：{_format_argv(reinstall)}")
            return _Plan(group, "ready", lines)
        argv = _install_argv(missing)
        if argv is None:
            manual = [sys.executable, "-m", "pip", "install", *missing]
            return _Plan(
                group,
                "manual",
                ["没有找到 pip 或 uv，请手动执行：", f"  {_format_argv(manual)}"],
            )
        return _Plan(group, "install", [f"命令：{_format_argv(argv)}"], argv)

    if group == "ocr":
        binary = find_mineru()
        if binary:
            lines = [f"已就绪：{binary}"]
            reinstall = _install_argv(["mineru"])
            if reinstall is not None:
                lines.append(f"可重装：{_format_argv(reinstall)}")
            return _Plan(group, "ready", lines)
        argv = _install_argv(["mineru"])
        if argv is None:
            manual = [sys.executable, "-m", "pip", "install", "mineru"]
            return _Plan(
                group,
                "manual",
                ["没有找到 pip 或 uv，请手动执行：", f"  {_format_argv(manual)}"],
            )
        return _Plan(
            group,
            "install",
            [f"命令：{_format_argv(argv)}", f"提醒：{_MINERU_WARNING}"],
            argv,
        )

    binary = find_antiword()
    if binary:
        version = antiword_version(binary)
        detail = binary if version == "unknown" else f"{version}（{binary}）"
        return _Plan(group, "ready", [f"已就绪：{detail}"])
    git_binary = _find_git_antiword()
    if git_binary is not None:
        argv = ["setx", "SYLLAB_ANTIWORD", str(git_binary)]
        return _Plan(
            group,
            "setx",
            [f"找到 Git 自带：{git_binary}", f"命令：{_format_argv(argv)}"],
            argv,
        )
    return _Plan(
        group,
        "hint",
        ["未找到 antiword，按平台安装：", *[f"  {hint}" for hint in _ANTIWORD_HINTS]],
    )


@app.command("doctor")
def doctor_cmd(
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
    json_output: bool = typer.Option(False, "--json", help="输出 JSON"),
) -> None:
    """体检工作区与可选工具，缺什么给可复制的修复命令。"""
    expanded = workspace.expanduser()
    if not expanded.exists():
        typer.echo(f"工作区不存在：{workspace}")
        raise typer.Exit(2)
    ws = expanded.resolve()
    checks = _doctor_checks(ws)
    missing = sum(1 for check in checks if check.status == "missing")
    if json_output:
        payload = {
            "ok": missing == 0,
            "workspace": ws.name,
            "checks": [asdict(check) for check in checks],
        }
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        table = Table(title=f"课谱 · doctor · {ws.name}")
        table.add_column("项目", style="cyan", no_wrap=True, width=9)
        table.add_column("状态", no_wrap=True, width=7)
        table.add_column("说明", width=19)
        table.add_column("修复命令", width=32)
        for check in checks:
            style = _STATUS_STYLES[check.status]
            table.add_row(
                check.id,
                f"[{style}]{check.status}[/{style}]",
                check.detail,
                check.fix or "—",
            )
        console.print(table)
        git_binary = _find_git_antiword()
        if git_binary is not None and find_antiword() is None:
            console.print(f"\n提示：Git for Windows 自带 antiword（尚未启用）：\n  {git_binary}")
            console.print(f'  启用：setx SYLLAB_ANTIWORD "{git_binary}"')
        ok_count = sum(1 for check in checks if check.status == "ok")
        warn_count = sum(1 for check in checks if check.status == "warn")
        console.print(
            f"\n共 {len(checks)} 项：{ok_count} 通过，{missing} 缺失，{warn_count} 可选未装。"
        )
        if missing:
            console.print("[red]有必需项缺失，按「修复命令」处理后重跑 syllab doctor。[/red]")
    if missing:
        raise typer.Exit(1)


@app.command("setup")
def setup_cmd(
    groups: list[str] = typer.Option(
        None, "--group", help="工具组：core / ocr / legacy-doc，可重复"
    ),
    list_groups: bool = typer.Option(False, "--list", help="列出工具组与安装状态"),
    dry_run: bool = typer.Option(False, "--dry-run", help="只打印计划，不执行"),
    yes: bool = typer.Option(False, "--yes", help="跳过确认"),
) -> None:
    """按工具组安装可选依赖（默认只装轻量的 core）。"""
    selected = list(groups) if groups else ["core"]
    unknown = [name for name in selected if name not in _SETUP_GROUPS]
    if unknown:
        typer.echo(f"未知工具组：{'、'.join(unknown)}（可选：core / ocr / legacy-doc）")
        raise typer.Exit(2)

    if list_groups:
        table = Table(title="课谱 · setup 工具组")
        table.add_column("工具组", style="cyan", no_wrap=True, width=10)
        table.add_column("包含", width=33)
        table.add_column("状态", no_wrap=True, width=4)
        table.add_column("体积", style="dim", width=19)
        for group in _SETUP_GROUPS:
            status = "已装" if _group_ready(group) else "缺"
            table.add_row(group, _GROUP_CONTENTS[group], status, _GROUP_SIZES[group])
        console.print(table)
        return

    ordered = [name for name in _SETUP_GROUPS if name in selected]
    plans = [_plan_group(name) for name in ordered]

    typer.echo("课谱 · setup 计划")
    for plan in plans:
        typer.echo(f"  {plan.group}（{_GROUP_TITLES[plan.group]}）")
        for line in plan.lines:
            typer.echo(f"    {line}")
    if dry_run:
        typer.echo("\n（--dry-run：只打印计划，不执行）")
        return
    actionable = any(plan.kind in {"install", "setx", "manual"} for plan in plans)
    if actionable and not yes and not typer.confirm("执行以上命令？", default=False):
        typer.echo("已取消，未做任何改动。")
        return

    outcomes: list[str] = []
    failures = 0
    for plan in plans:
        if plan.kind == "ready":
            outcomes.append(f"{plan.group} 已就绪")
            continue
        if plan.kind == "hint":
            outcomes.append(f"{plan.group} 待手动安装")
            continue
        if plan.kind == "manual":
            failures += 1
            outcomes.append(f"{plan.group} 失败（没有 pip / uv）")
            continue
        argv = plan.argv or []
        if plan.kind == "setx":
            if not _is_windows():
                typer.echo(f"请手动执行：{_format_argv(argv)}")
                outcomes.append(f"{plan.group} 待手动设置")
                continue
            code = _run_command(argv)
            if code != 0:
                failures += 1
                typer.echo(f"setx 失败（退出码 {code}），请手动执行：{_format_argv(argv)}")
                outcomes.append(f"{plan.group} 失败")
                continue
            typer.echo(f"已设置 SYLLAB_ANTIWORD={argv[2]}；新开终端生效。")
            outcomes.append(f"{plan.group} 已就绪")
            continue

        code = _run_command(argv)
        if code != 0:
            failures += 1
            outcomes.append(f"{plan.group} 失败（退出码 {code}）")
            continue
        if _group_ready(plan.group):
            outcomes.append(f"{plan.group} 已装")
            continue
        failures += 1
        outcomes.append(f"{plan.group} 失败（安装后仍未检测到）")
        if plan.group == "ocr":
            typer.echo("MinerU 不在 PATH：可设 SYLLAB_MINERU 指向 mineru 可执行文件。")
        else:
            typer.echo("安装后仍未检测到依赖，请重跑 syllab doctor 查看。")

    border = "red" if failures else "green"
    console.print(Panel("完成：" + "；".join(outcomes), title="课谱 · setup", border_style=border))
    if failures:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
