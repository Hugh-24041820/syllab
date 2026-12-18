from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

import pytest

from syllab.notes_store import list_notes, merge_notes, normalize_note, note_dir, read_notes

TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
CANONICAL_KEYS = [
    "v",
    "id",
    "lesson",
    "page",
    "anchor",
    "quote",
    "note",
    "ts",
    "source",
    "synced",
]


def make_note(**overrides: object) -> dict[str, object]:
    note: dict[str, object] = {
        "v": 2,
        "id": str(uuid.uuid4()),
        "lesson": "0001",
        "page": "0001-课程导览.html",
        "anchor": "课程导览",
        "quote": "原文一句",
        "note": "这里为什么这样？",
        "ts": "2026-12-18T13:30:00.000Z",
        "source": "page",
        "synced": False,
    }
    note.update(overrides)
    return note


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# ---------------------------------------------------------------------------
# note_dir / read_notes / list_notes
# ---------------------------------------------------------------------------


def test_note_dir_resolution_order(tmp_path: Path) -> None:
    ws = tmp_path / "c51-course"
    ws.mkdir()
    assert note_dir(ws) == ws / ".notes"
    assert not (ws / ".notes").exists()
    assert read_notes(ws) == []

    (ws / "notes").mkdir()
    assert note_dir(ws) == ws / "notes"

    (ws / ".notes").mkdir()
    assert note_dir(ws) == ws / ".notes"


def test_merge_creates_dot_notes_and_falls_back_to_notes(tmp_path: Path) -> None:
    ws = tmp_path / "a"
    (ws / "lessons").mkdir(parents=True)
    result = merge_notes(ws, [make_note()])
    assert result["saved"] == 1
    assert (ws / ".notes" / "0001.jsonl").is_file()

    ws_fallback = tmp_path / "b"
    (ws_fallback / "notes").mkdir(parents=True)
    result = merge_notes(ws_fallback, [make_note()])
    assert result["saved"] == 1
    assert (ws_fallback / "notes" / "0001.jsonl").is_file()
    assert not (ws_fallback / ".notes").exists()


def test_read_notes_ignores_blank_lines_and_sorts(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    notes_dir = ws / ".notes"
    notes_dir.mkdir(parents=True)
    rows_0001 = [
        {"lesson": "0001", "id": "z", "ts": "2026-12-18T13:30:00.000Z", "note": "同刻 z"},
        {"lesson": "0001", "id": "a", "ts": "2026-12-18T13:30:00.000Z", "note": "同刻 a"},
        {"lesson": "0001", "id": "m", "ts": "2026-12-18T13:31:00.000Z", "note": "更晚"},
    ]
    (notes_dir / "0001.jsonl").write_text(
        "\n"
        + json.dumps(rows_0001[0], ensure_ascii=False)
        + "\n\n"
        + json.dumps(rows_0001[1], ensure_ascii=False)
        + "\n"
        + json.dumps(rows_0001[2], ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    (notes_dir / "0002.jsonl").write_text(
        json.dumps(
            {"lesson": "0002", "id": "b", "ts": "2026-12-18T13:00:00.000Z", "note": "另一课"},
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    assert [row["id"] for row in read_notes(ws)] == ["a", "z", "m", "b"]


def test_read_notes_reports_bad_json_line(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    notes_dir = ws / ".notes"
    notes_dir.mkdir(parents=True)
    (notes_dir / "0001.jsonl").write_text(
        '{"lesson":"0001","id":"a","note":"好"}\n\nnot-json\n', encoding="utf-8"
    )

    with pytest.raises(ValueError) as exc_info:
        read_notes(ws)

    assert str(exc_info.value) == "笔记 JSON 格式错误：0001.jsonl 第 3 行"


def test_read_notes_reports_non_object_line(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    notes_dir = ws / ".notes"
    notes_dir.mkdir(parents=True)
    (notes_dir / "0002.jsonl").write_text("[1, 2]\n", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        read_notes(ws)

    assert str(exc_info.value) == "笔记 JSON 格式错误：0002.jsonl 第 1 行"


def test_list_notes_filters_lesson(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    merge_notes(
        ws,
        [
            make_note(lesson="0001"),
            make_note(lesson="0001", note="第二条"),
            make_note(lesson="0002", note="另一课"),
        ],
    )

    assert len(list_notes(ws)) == 3
    only_0001 = list_notes(ws, "0001")
    assert len(only_0001) == 2
    assert all(row["lesson"] == "0001" for row in only_0001)
    assert list_notes(ws, "9999") == []


# ---------------------------------------------------------------------------
# normalize_note
# ---------------------------------------------------------------------------


def test_normalize_fills_defaults_and_trims() -> None:
    out = normalize_note(
        {
            "lesson": "0002",
            "page": "0002-练习.html",
            "note": "  这里没看懂  ",
            "quote": "  原文  ",
            "anchor": "  小节  ",
            "synced": False,
        }
    )

    assert list(out) == CANONICAL_KEYS
    assert out["v"] == 2
    assert uuid.UUID(str(out["id"])).version == 4
    assert out["lesson"] == "0002"
    assert out["page"] == "0002-练习.html"
    assert out["anchor"] == "小节"
    assert out["quote"] == "原文"
    assert out["note"] == "这里没看懂"
    assert isinstance(out["ts"], str) and TIMESTAMP_RE.fullmatch(out["ts"])
    assert out["source"] == "page"
    assert out["synced"] is True


def test_normalize_ts_preserves_valid_and_fills_missing_or_broken() -> None:
    kept = normalize_note(make_note(ts="2026-12-18T13:30:00.000Z"))
    assert kept["ts"] == "2026-12-18T13:30:00.000Z"

    raw_missing = make_note()
    raw_missing.pop("ts")
    missing = normalize_note(raw_missing)
    assert isinstance(missing["ts"], str) and TIMESTAMP_RE.fullmatch(missing["ts"])

    broken = normalize_note(make_note(ts="不是时间"))
    assert isinstance(broken["ts"], str) and TIMESTAMP_RE.fullmatch(broken["ts"])


def test_normalize_optional_fields_default_to_empty() -> None:
    raw = {"lesson": "0001", "note": "只写正文"}
    out = normalize_note(raw, "0002-导览.jsonl")

    assert out["lesson"] == "0001"
    assert out["quote"] == ""
    assert out["anchor"] == ""
    assert out["page"] == ""
    assert out["source"] == "page"
    assert out["synced"] is True


def test_normalize_lesson_from_filename_prefix() -> None:
    raw = make_note()
    raw.pop("lesson")
    out = normalize_note(raw, "0003-检索练习.jsonl")
    assert out["lesson"] == "0003"

    explicit = normalize_note(make_note(lesson="0004"), "0003-检索练习.jsonl")
    assert explicit["lesson"] == "0004"

    with pytest.raises(ValueError, match="课号"):
        normalize_note(dict(raw), "queue.jsonl")


@pytest.mark.parametrize(
    ("overrides", "keyword"),
    [
        ({"lesson": "12"}, "课号"),
        ({"lesson": "00001"}, "课号"),
        ({"lesson": "abcd"}, "课号"),
        ({"lesson": ""}, "课号"),
        ({"note": "   "}, "笔记内容不能为空"),
        ({"note": "x" * 2001}, "笔记内容"),
        ({"quote": "x" * 501}, "引用原文"),
        ({"anchor": "x" * 81}, "小节标题"),
    ],
)
def test_normalize_rejects_invalid_fields(overrides: dict[str, object], keyword: str) -> None:
    with pytest.raises(ValueError, match=keyword):
        normalize_note(make_note(**overrides))


@pytest.mark.parametrize(
    ("field", "keyword"),
    [("note", "笔记内容"), ("quote", "引用原文"), ("anchor", "小节标题")],
)
def test_normalize_rejects_non_string_text(field: str, keyword: str) -> None:
    raw = make_note()
    raw[field] = 123
    with pytest.raises(ValueError, match=keyword):
        normalize_note(raw)


def test_normalize_accepts_boundary_lengths() -> None:
    out = normalize_note(make_note(note="字" * 2000, quote="字" * 500, anchor="字" * 80))
    assert len(str(out["note"])) == 2000
    assert len(str(out["quote"])) == 500
    assert len(str(out["anchor"])) == 80


# ---------------------------------------------------------------------------
# merge_notes
# ---------------------------------------------------------------------------


def test_merge_saves_compact_jsonl_rows(tmp_path: Path) -> None:
    ws = tmp_path / "c51-course"
    id1 = str(uuid.uuid4())
    id2 = str(uuid.uuid4())
    result = merge_notes(
        ws,
        [
            make_note(id=id1, ts="2026-12-18T13:30:00.000Z"),
            make_note(id=id2, ts="2026-12-18T13:31:00.000Z", note="第二条", quote=""),
        ],
    )

    assert result["saved"] == 2
    assert result["skipped"] == 0
    assert result["results"] == [
        {"id": id1, "action": "saved", "reason": ""},
        {"id": id2, "action": "saved", "reason": ""},
    ]
    path = ws / ".notes" / "0001.jsonl"
    raw = path.read_text(encoding="utf-8")
    assert raw.endswith("\n")
    lines = raw.splitlines()
    assert len(lines) == 2
    rows = [json.loads(line) for line in lines]
    assert all(row["v"] == 2 and row["synced"] is True for row in rows)
    assert "这里为什么这样？" in raw
    assert '": ' not in raw
    for line, row in zip(lines, rows, strict=True):
        assert line == json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def test_merge_uses_filename_prefix_for_legacy_rows(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    legacy = {
        "ts": "2026-12-18T13:40:00.000Z",
        "page": "0004-练习.html",
        "quote": "",
        "note": "旧队列来的",
        "synced": False,
    }
    result = merge_notes(ws, [legacy], "0004-练习.jsonl")

    assert result["saved"] == 1
    assert (ws / ".notes" / "0004.jsonl").is_file()
    rows = read_jsonl(ws / ".notes" / "0004.jsonl")
    assert len(rows) == 1
    assert rows[0]["v"] == 2
    assert rows[0]["synced"] is True
    assert rows[0]["lesson"] == "0004"
    assert rows[0]["id"]


def test_merge_skips_duplicate_id_and_keeps_existing(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    note_id = str(uuid.uuid4())
    merge_notes(ws, [make_note(id=note_id, note="原始")])

    result = merge_notes(ws, [make_note(id=note_id, note="改过的")])

    assert result["saved"] == 0
    assert result["skipped"] == 1
    assert result["results"] == [{"id": note_id, "action": "skipped", "reason": "duplicate-id"}]
    rows = read_jsonl(ws / ".notes" / "0001.jsonl")
    assert len(rows) == 1
    assert rows[0]["note"] == "原始"


def test_merge_skips_duplicate_content_with_new_id(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    first = make_note()
    second = {**first, "id": str(uuid.uuid4())}
    merge_notes(ws, [first])

    result = merge_notes(ws, [second])

    assert result["saved"] == 0
    assert result["skipped"] == 1
    assert result["results"] == [
        {"id": second["id"], "action": "skipped", "reason": "duplicate-content"}
    ]
    assert len((ws / ".notes" / "0001.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_merge_dedupes_within_same_batch(tmp_path: Path) -> None:
    ws_same_id = tmp_path / "same-id"
    shared_id = str(uuid.uuid4())
    result = merge_notes(
        ws_same_id,
        [make_note(id=shared_id, note="第一条"), make_note(id=shared_id, note="第二条")],
    )
    assert result["saved"] == 1
    assert result["skipped"] == 1
    assert result["results"][1]["reason"] == "duplicate-id"
    assert len((ws_same_id / ".notes" / "0001.jsonl").read_text(encoding="utf-8").splitlines()) == 1

    ws_same_content = tmp_path / "same-content"
    first = make_note()
    second = {**first, "id": str(uuid.uuid4())}
    result2 = merge_notes(ws_same_content, [first, second])
    assert result2["saved"] == 1
    assert result2["skipped"] == 1
    assert result2["results"][1] == {
        "id": second["id"],
        "action": "skipped",
        "reason": "duplicate-content",
    }
    assert (
        len((ws_same_content / ".notes" / "0001.jsonl").read_text(encoding="utf-8").splitlines())
        == 1
    )


def test_merge_batch_is_atomic_on_invalid_note(tmp_path: Path) -> None:
    ws = tmp_path / "existing"
    merge_notes(ws, [make_note(note="已有")])
    path = ws / ".notes" / "0001.jsonl"
    before = path.read_text(encoding="utf-8")

    valid_new = make_note(note="合法新增")
    with pytest.raises(ValueError, match="课号"):
        merge_notes(ws, [valid_new, make_note(lesson="12")])

    assert path.read_text(encoding="utf-8") == before
    assert str(valid_new["id"]) not in path.read_text(encoding="utf-8")

    fresh = tmp_path / "fresh"
    with pytest.raises(ValueError, match="笔记内容"):
        merge_notes(fresh, [make_note(note="合法"), make_note(note="   ")])
    assert not (fresh / ".notes").exists()
    assert read_notes(fresh) == []


def test_merge_writes_per_lesson_files(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    result = merge_notes(
        ws,
        [
            make_note(lesson="0002", note="第二课", ts="2026-12-18T13:31:00.000Z"),
            make_note(lesson="0001", note="第一课", ts="2026-12-18T13:30:00.000Z"),
        ],
    )

    assert result["saved"] == 2
    assert len(read_jsonl(ws / ".notes" / "0001.jsonl")) == 1
    assert len(read_jsonl(ws / ".notes" / "0002.jsonl")) == 1
    rows = read_notes(ws)
    assert [row["lesson"] for row in rows] == ["0001", "0002"]
