"""笔记存储：`.notes/*.jsonl` 的目录解析、规范化、读取与幂等合并（P1-2a）。

纯函数 + 文件操作，供本地笔记服务与后续的 `syllab notes import` 共用。
规格见 `docs/notes.md` §2（目录与 schema）、§5（规范化）、§6（合并规则）。
"""

from __future__ import annotations

import json
import re
import threading
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_FILENAME_PREFIX_RE = re.compile(r"^(\d{4})")
_LESSON_RE = re.compile(r"^\d{4}$")
_MAX_NOTE_LEN = 2000
_MAX_QUOTE_LEN = 500
_MAX_ANCHOR_LEN = 80
_MERGE_LOCK = threading.Lock()


def note_dir(ws: Path) -> Path:
    """解析笔记目录：`.notes/` 存在用它；否则 `notes/` 存在用它；否则返回 `.notes`。

    只解析路径，不创建目录（调用方写盘前自行 `mkdir(parents=True, exist_ok=True)`）。
    """
    workspace = Path(ws)
    dot_notes = workspace / ".notes"
    if dot_notes.is_dir():
        return dot_notes
    plain_notes = workspace / "notes"
    if plain_notes.is_dir():
        return plain_notes
    return dot_notes


def _now_utc_iso() -> str:
    now = datetime.now(UTC)
    return now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _normalize_ts(value: Any) -> str:
    if isinstance(value, str):
        candidate = value.strip()
        if candidate:
            try:
                datetime.fromisoformat(candidate)
            except ValueError:
                pass
            else:
                return candidate
    return _now_utc_iso()


def _lesson_from_prefix(filename_prefix: str | None) -> str:
    if not filename_prefix:
        return ""
    match = _FILENAME_PREFIX_RE.match(Path(filename_prefix).name)
    return match.group(1) if match else ""


def _text_value(raw: Mapping[str, Any], key: str, label: str) -> str:
    value = raw.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{label}必须是文字")
    return value


def normalize_note(raw: Mapping[str, Any], filename_prefix: str | None = None) -> dict[str, Any]:
    """按 `docs/notes.md` §5 补默认值、trim 并按 §2.3 校验，返回 schema v2 行。

    不合法时抛 `ValueError`（中文原因）。
    """
    lesson_raw = raw.get("lesson")
    if lesson_raw is None or (isinstance(lesson_raw, str) and not lesson_raw.strip()):
        lesson = _lesson_from_prefix(filename_prefix)
    else:
        lesson = lesson_raw if isinstance(lesson_raw, str) else str(lesson_raw)
    if not _LESSON_RE.fullmatch(lesson):
        raise ValueError(f"课号必须是 4 位数字：{lesson!r}")

    note = _text_value(raw, "note", "笔记内容").strip()
    if not note:
        raise ValueError("笔记内容不能为空")
    if len(note) > _MAX_NOTE_LEN:
        raise ValueError(f"笔记内容不能超过 {_MAX_NOTE_LEN} 字")

    quote = _text_value(raw, "quote", "引用原文").strip()
    if len(quote) > _MAX_QUOTE_LEN:
        raise ValueError(f"引用原文不能超过 {_MAX_QUOTE_LEN} 字")

    anchor = _text_value(raw, "anchor", "小节标题").strip()
    if len(anchor) > _MAX_ANCHOR_LEN:
        raise ValueError(f"小节标题不能超过 {_MAX_ANCHOR_LEN} 字")

    raw_id = raw.get("id")
    note_id = raw_id.strip() if isinstance(raw_id, str) else ""
    if not note_id:
        note_id = str(uuid.uuid4())

    source_raw = raw.get("source")
    source = source_raw.strip() if isinstance(source_raw, str) and source_raw.strip() else "page"

    page_raw = raw.get("page")
    page = "" if page_raw is None else str(page_raw)

    return {
        "v": 2,
        "id": note_id,
        "lesson": lesson,
        "page": page,
        "anchor": anchor,
        "quote": quote,
        "note": note,
        "ts": _normalize_ts(raw.get("ts")),
        "source": source,
        "synced": True,
    }


def _sort_key(row: Mapping[str, Any]) -> tuple[str, str, str]:
    return (
        str(row.get("lesson") or ""),
        str(row.get("ts") or ""),
        str(row.get("id") or ""),
    )


def _fingerprint(row: Mapping[str, Any]) -> tuple[str, str, str, str, str]:
    return (
        str(row.get("lesson") or ""),
        str(row.get("ts") or ""),
        str(row.get("note") or ""),
        str(row.get("quote") or ""),
        str(row.get("anchor") or ""),
    )


def read_notes(ws: Path) -> list[dict[str, Any]]:
    """读取 `note_dir` 下全部 `*.jsonl`，按 `(lesson, ts, id)` 排序。"""
    directory = note_dir(ws)
    if not directory.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.jsonl"), key=lambda item: item.name):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"笔记文件不是 UTF-8：{path.name}") from exc
        for line_number, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"笔记 JSON 格式错误：{path.name} 第 {line_number} 行") from exc
            if not isinstance(row, dict):
                raise ValueError(f"笔记 JSON 格式错误：{path.name} 第 {line_number} 行")
            rows.append(row)
    rows.sort(key=_sort_key)
    return rows


def list_notes(ws: Path, lesson: str | None = None) -> list[dict[str, Any]]:
    """列出笔记；给出 `lesson` 时只保留该课号。"""
    rows = read_notes(ws)
    if lesson is None:
        return rows
    return [row for row in rows if row.get("lesson") == lesson]


def merge_notes(
    ws: Path,
    notes: Sequence[Mapping[str, Any]],
    filename_prefix: str | None = None,
) -> dict[str, Any]:
    """按 §6 幂等合并一批笔记：任何一条不合法则整批不写。"""
    with _MERGE_LOCK:
        normalized = [normalize_note(raw, filename_prefix) for raw in notes]
        existing = read_notes(ws)
        ids = {str(row["id"]) for row in existing if isinstance(row.get("id"), str) and row["id"]}
        fingerprints = {_fingerprint(row) for row in existing}

        results: list[dict[str, Any]] = []
        pending: list[dict[str, Any]] = []
        saved = 0
        skipped = 0
        for row in normalized:
            note_id = str(row["id"])
            if note_id in ids:
                results.append({"id": note_id, "action": "skipped", "reason": "duplicate-id"})
                skipped += 1
                continue
            fingerprint = _fingerprint(row)
            if fingerprint in fingerprints:
                results.append(
                    {
                        "id": note_id,
                        "action": "skipped",
                        "reason": "duplicate-content",
                    }
                )
                skipped += 1
                continue
            ids.add(note_id)
            fingerprints.add(fingerprint)
            pending.append(row)
            results.append({"id": note_id, "action": "saved", "reason": ""})
            saved += 1

        if pending:
            directory = note_dir(ws)
            directory.mkdir(parents=True, exist_ok=True)
            for row in pending:
                path = directory / f"{row['lesson']}.jsonl"
                line = json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                with path.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write(line)

    return {"saved": saved, "skipped": skipped, "results": results}
