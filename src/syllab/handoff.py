"""交接包 `handoff.md` 生成（P2-2，规格见 `docs/handoff.md`）。

纯函数读取工作区文件，确定性拼出 7 节 Markdown；不调 LLM、不联网。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .notes_store import read_notes

SCHEMA = 1
MAX_DOC_CHARS = 4000
_NO_ITEMS = "- 暂无。"
_CARD_RE = re.compile(r"^\s*(?:[-*]\s*)?卡点\s*[:：]\s*(.+)$")
_NEXT_RE = re.compile(r"^\s*(?:[-*]\s*)?下一步\s*[:：]\s*(.+)$")
_DATE_RE = re.compile(r"^\s*(?:[-*]\s*)?日期\s*[:：]\s*(.+)$")
_FIXED_STYLE = "术语以 glossary.md 为准；先概念后公式、不编造来源/数据；每课给可验证小任务"
_FIXED_RULES = (
    "- 术语一律以 reference/glossary.md 为准，新术语先入表再使用。",
    "- 先概念后公式；公式用 <sup>/<sub>/HTML 实体，不写 $...$。",
    "- 不编造来源与实验数据；引用要给可信来源。",
    "- 每课结尾给一个可验证的小任务；课节含 .quiz，并引入 ../assets/notes-panel.css 与 notes-panel.js。",
)


@dataclass
class _Snapshot:
    syllabus_exists: bool
    lessons: list[dict[str, object]]
    records: list[Path]
    completed: dict[str, str]
    learning: set[str]
    recent_record: Path | None
    cards: list[tuple[str, str]]
    next_steps: list[tuple[str, str]]
    notes: list[dict[str, Any]]
    mission: str | None
    glossary: list[str]
    next_lesson: dict[str, object] | None


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="gb18030", errors="ignore")


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "…"


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def plan_lessons(workspace: Path) -> list[dict[str, object]]:
    """解析 syllabus.md（表格或列表写法），顺序与 `cli._plan_lessons` 一致。"""
    syllabus = Path(workspace) / "syllabus.md"
    if not syllabus.is_file():
        return []

    lessons: list[dict[str, object]] = []
    for line in _read_text(syllabus).splitlines():
        stripped = line.strip()
        if stripped.startswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if len(cells) >= 3 and re.fullmatch(r"\d{4}", cells[0]):
                lessons.append(
                    {
                        "number": cells[0],
                        "title": cells[1],
                        "prerequisites": re.findall(r"\d{4}", cells[2]),
                    }
                )
            continue

        match = re.match(r"^\s*[-*]\s*(\d{4})\s+(.+)$", line)
        if not match:
            continue
        number, rest = match.group(1), match.group(2)
        prerequisite_match = re.search(r"（\s*前置\s*[:：]\s*([^）]+)）", rest)
        if prerequisite_match:
            title = rest[: prerequisite_match.start()].strip()
            prerequisites = re.findall(r"\d{4}", prerequisite_match.group(1))
        else:
            title = rest.strip()
            prerequisites = []
        lessons.append({"number": number, "title": title, "prerequisites": prerequisites})
    return lessons


def _record_files(workspace: Path) -> list[Path]:
    records_dir = workspace / "records"
    if not records_dir.is_dir():
        return []
    return sorted(path for path in records_dir.glob("*.md") if path.is_file())


def _matching_record(records: list[Path], number: str) -> Path | None:
    pattern = re.compile(rf"^{re.escape(number)}-.*\.md$")
    return next((path for path in records if pattern.fullmatch(path.name)), None)


def _has_lesson_notes(workspace: Path, number: str) -> bool:
    return any((workspace / name / f"{number}.jsonl").is_file() for name in (".notes", "notes"))


def _record_date(path: Path) -> str:
    for line in _read_text(path).splitlines():
        match = _DATE_RE.match(line)
        if match:
            return match.group(1).strip()
    return "未标注"


def _collect_record_lines(records: list[Path], pattern: re.Pattern[str]) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for path in records:
        for line in _read_text(path).splitlines():
            match = pattern.match(line)
            if not match:
                continue
            content = _collapse(match.group(1))
            if content:
                items.append((content, path.name))
    return items


def _mission_body(text: str) -> str:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip()), None)
    if start is None:
        return ""
    if lines[start].lstrip().startswith("#"):
        lines = lines[start + 1 :]
    elif start:
        lines = lines[start:]

    cleaned: list[str] = []
    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            if cleaned and cleaned[-1] != "":
                cleaned.append("")
            continue
        cleaned.append(line)
    while cleaned and cleaned[-1] == "":
        cleaned.pop()
    while cleaned and cleaned[0] == "":
        cleaned.pop(0)
    return "\n".join(cleaned)


def _mission_boundary(mission: str | None) -> str | None:
    if mission is None:
        return None
    lines = mission.splitlines()
    body: list[str] = []
    in_section = False
    for line in lines:
        if not in_section:
            if line.strip() == "## 不做什么":
                in_section = True
            continue
        if line.startswith("## "):
            break
        body.append(line)
    if not in_section:
        return None
    text = _collapse("\n".join(body))
    if not text:
        return None
    return _truncate(text, 200)


def _glossary_lines(workspace: Path, max_lesson: int | None) -> list[str]:
    glossary = workspace / "reference" / "glossary.md"
    if max_lesson is None or not glossary.is_file():
        return [_NO_ITEMS]

    lines: list[str] = []
    term_index = 0
    first_seen_index: int | None = None
    explanation_index: int | None = None
    for line in _read_text(glossary).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if "首次出现" in cells:
            first_seen_index = cells.index("首次出现")
            explanation_index = cells.index("一句话解释") if "一句话解释" in cells else None
            term_index = cells.index("术语") if "术语" in cells else 0
            continue
        if first_seen_index is None or len(cells) <= first_seen_index:
            continue
        first_seen = cells[first_seen_index]
        if not re.fullmatch(r"\d{4}", first_seen) or int(first_seen) > max_lesson:
            continue
        term = cells[term_index].strip() if len(cells) > term_index else ""
        if not term:
            continue
        explanation = (
            cells[explanation_index].strip()
            if explanation_index is not None and len(cells) > explanation_index
            else ""
        )
        lines.append(f"- {term}：{explanation}" if explanation else f"- {term}")
        if len(lines) >= 20:
            break
    return lines or [_NO_ITEMS]


def _snapshot(workspace: Path) -> _Snapshot:
    ws = Path(workspace)
    lessons = plan_lessons(ws)
    records = _record_files(ws)
    completed: dict[str, str] = {}
    learning: set[str] = set()
    for item in lessons:
        number = str(item["number"])
        record = _matching_record(records, number)
        if record is not None:
            completed[number] = record.name
        elif _has_lesson_notes(ws, number):
            learning.add(number)
    next_lesson = next(
        (item for item in lessons if str(item["number"]) not in completed),
        None,
    )
    mission_path = ws / "MISSION.md"
    mission = _read_text(mission_path) if mission_path.is_file() else None
    max_completed = max((int(number) for number in completed), default=None)
    return _Snapshot(
        syllabus_exists=(ws / "syllabus.md").is_file(),
        lessons=lessons,
        records=records,
        completed=completed,
        learning=learning,
        recent_record=records[-1] if records else None,
        cards=list(reversed(_collect_record_lines(records, _CARD_RE)[-3:])),
        next_steps=list(reversed(_collect_record_lines(records, _NEXT_RE)[-2:])),
        notes=_select_notes(ws),
        mission=mission,
        glossary=_glossary_lines(ws, max_completed),
        next_lesson=next_lesson,
    )


def _select_notes(workspace: Path) -> list[dict[str, Any]]:
    rows = read_notes(workspace)
    ordered = sorted(
        rows,
        key=lambda row: (str(row.get("lesson") or ""), str(row.get("ts") or "")),
        reverse=True,
    )
    return ordered[:8]


def _record_label(record: Path, lessons: list[dict[str, object]]) -> str:
    match = re.match(r"^(\d{4})-", record.name)
    if match is None:
        return record.stem
    number = match.group(1)
    titles = {str(item["number"]): str(item["title"]) for item in lessons}
    title = titles.get(number) or record.stem[len(number) + 1 :].strip() or record.stem
    return f"{number} {title}"


def _prerequisites(item: dict[str, object]) -> list[str]:
    raw = item.get("prerequisites")
    return [str(value) for value in raw] if isinstance(raw, list) else []


def _next_lesson_text(item: dict[str, object], completed: dict[str, str]) -> str:
    number = str(item["number"])
    title = str(item["title"])
    prerequisites = _prerequisites(item)
    unfinished = [value for value in prerequisites if value not in completed]
    if unfinished:
        return f"{number} {title}（先补前置：{'、'.join(unfinished)}）"
    prerequisite_text = "、".join(prerequisites) if prerequisites else "无"
    return f"{number} {title}（前置：{prerequisite_text}）"


def _quick_answers(snap: _Snapshot) -> list[str]:
    total = len(snap.lessons)
    done = len(snap.completed)
    if total == 0:
        learned = "syllabus.md 里还没有课节"
    else:
        learned = f"已完成 {done}/{total} 课"
        if snap.recent_record is not None:
            learned += f"，最近记录：{_record_label(snap.recent_record, snap.lessons)}"

    stuck = ""
    if snap.cards:
        stuck = snap.cards[0][0]
    elif snap.notes:
        first = snap.notes[0]
        stuck = _collapse(str(first.get("quote") or "")) or _collapse(str(first.get("note") or ""))
    if not stuck:
        stuck = "暂无卡点记录"

    if snap.next_lesson is None:
        next_text = "syllabus.md 里还没有课节" if total == 0 else "已列课节全部完成"
    else:
        next_text = _next_lesson_text(snap.next_lesson, snap.completed)

    lines = [
        f"- 学到哪：{learned}",
        f"- 卡在什么概念：{stuck}",
        f"- 下一课：{next_text}",
        f"- 教学口径：{_FIXED_STYLE}",
    ]
    return [_truncate(line, 80) for line in lines]


def _progress_lines(snap: _Snapshot) -> list[str]:
    if not snap.syllabus_exists:
        return ["（缺 syllabus.md）"]
    lines: list[str] = []
    for item in snap.lessons:
        number = str(item["number"])
        title = str(item["title"])
        if number in snap.completed:
            lines.append(f"- [x] {number} {title}（记录：{snap.completed[number]}）")
        elif number in snap.learning:
            lines.append(f"- [~] {number} {title}")
        else:
            lines.append(f"- [ ] {number} {title}")
    total = len(snap.lessons)
    done = len(snap.completed)
    learning = len(snap.learning)
    new = total - done - learning
    if lines:
        lines.append("")
    lines.append(f"共 {total} 课：{done} 已完成 · {learning} 在学 · {new} 未开始")
    if snap.recent_record is None:
        lines.append("最近记录：无")
    else:
        lines.append(f"最近记录：{snap.recent_record.name}（{_record_date(snap.recent_record)}）")
    return lines


def _next_steps_lines(snap: _Snapshot) -> list[str]:
    if not snap.syllabus_exists:
        lines = ["（缺 syllabus.md）"]
    elif not snap.lessons:
        lines = ["（syllabus.md 里还没有课节）"]
    elif snap.next_lesson is None:
        lines = ["- 已列课节全部完成。"]
    else:
        lines = [f"- 下一课：{_next_lesson_text(snap.next_lesson, snap.completed)}"]
    for content, name in snap.next_steps:
        lines.append(f"- {_truncate(content, 120)}（来自 {name}）")
    return lines


def _note_line(row: dict[str, Any]) -> str:
    lesson = str(row.get("lesson") or "").strip()
    quote = _collapse(str(row.get("quote") or ""))
    body = _collapse(str(row.get("note") or ""))
    entry = f"- [{lesson}]"
    if quote:
        entry += f" “{_truncate(quote, 30)}”"
    entry += f" → {_truncate(body, 60)}"
    return entry


def _render(ws: Path, snap: _Snapshot) -> str:
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    header = (
        f"# 交接包 · {ws.name}\n\n"
        f"> 生成时间：{timestamp} ｜ schema: {SCHEMA} ｜ 由 `syllab handoff` 生成\n"
        "> 给零上下文的新会话：只需要读这一份文件。"
    )
    sec1_lines = _quick_answers(snap)
    if snap.mission is None:
        sec2_body = "（缺 MISSION.md）"
    else:
        sec2_body = _truncate(_mission_body(snap.mission), 600)
    sec3_lines = _progress_lines(snap)
    cards_lines = [
        f"- {_truncate(content, 120)}（来自 {name}）" for content, name in snap.cards
    ] or [_NO_ITEMS]
    notes = list(snap.notes)
    sec5_lines = _next_steps_lines(snap)
    sec6_lines = list(_FIXED_RULES)
    boundary = _mission_boundary(snap.mission)
    if boundary is not None:
        sec6_lines.append(f"- 本课程边界：{boundary}")
    sec7_lines = list(snap.glossary)

    def build_text() -> str:
        sec4_lines = ["### 卡点", "", *cards_lines, "", "### 未解决笔记", ""]
        if notes:
            sec4_lines.extend(_note_line(row) for row in notes)
        else:
            sec4_lines.append(_NO_ITEMS)
        sec2_section = "## 2. 使命（MISSION.md）"
        if sec2_body:
            sec2_section += f"\n\n{sec2_body}"
        parts = [
            header,
            "## 1. 四问速答\n\n" + "\n".join(sec1_lines),
            sec2_section,
            "## 3. 课程进度\n\n" + "\n".join(sec3_lines),
            "## 4. 卡点与未解决笔记\n\n" + "\n".join(sec4_lines),
            "## 5. 下一步\n\n" + "\n".join(sec5_lines),
            "## 6. 教学口径与约束\n\n" + "\n".join(sec6_lines),
            "## 7. 术语表（已学范围）\n\n" + "\n".join(sec7_lines),
        ]
        return "\n\n".join(parts) + "\n"

    text = build_text()

    # 全文超限：先砍 §7 → 再砍 §2 → 再砍 §4 笔记条数；§1/§3/§5/§6 保留。
    if len(text) > MAX_DOC_CHARS and sec7_lines != [_NO_ITEMS]:
        original_terms = list(sec7_lines)
        for count in range(len(original_terms) - 1, 0, -1):
            sec7_lines = original_terms[:count]
            text = build_text()
            if len(text) <= MAX_DOC_CHARS:
                break
        if len(text) > MAX_DOC_CHARS:
            sec7_lines = [_NO_ITEMS]
            text = build_text()

    if len(text) > MAX_DOC_CHARS and sec2_body:
        original_body = sec2_body
        best: str | None = None
        low, high = 0, len(original_body)
        while low <= high:
            middle = (low + high) // 2
            candidate = (
                _truncate(original_body, middle) if middle < len(original_body) else original_body
            )
            sec2_body = candidate
            text = build_text()
            if len(text) <= MAX_DOC_CHARS:
                best = candidate
                low = middle + 1
            else:
                high = middle - 1
        sec2_body = best if best is not None else ""
        text = build_text()

    while len(text) > MAX_DOC_CHARS and notes:
        notes = notes[:-1]
        text = build_text()

    if len(text) > MAX_DOC_CHARS:
        text = text[: MAX_DOC_CHARS - 1] + "…"

    snap.notes = notes
    snap.glossary = sec7_lines
    return text


def _build(ws: Path) -> tuple[str, _Snapshot]:
    snap = _snapshot(ws)
    return _render(ws, snap), snap


def build_handoff(ws: Path) -> str:
    """按工作区现有文件生成 `handoff.md` 全文（确定性，除生成时间行）。"""
    text, _ = _build(Path(ws))
    return text


def handoff_summary(ws: Path) -> dict[str, object]:
    """返回 `--json` 摘要：path / schema / chars / lessons_total / done / next / notes。"""
    text, snap = _build(Path(ws))
    next_number = str(snap.next_lesson["number"]) if snap.next_lesson is not None else None
    return {
        "path": "handoff.md",
        "schema": SCHEMA,
        "chars": len(text),
        "lessons_total": len(snap.lessons),
        "done": len(snap.completed),
        "next": next_number,
        "notes": len(snap.notes),
    }
