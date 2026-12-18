from __future__ import annotations

import http.client
import json
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import pytest

from syllab.server import build_server

LESSON_NAME = "0001-课程导览.html"
LESSON_PATH = "/lessons/" + quote(LESSON_NAME)
MAX_BODY = 1024 * 1024


def make_note(**overrides: object) -> dict[str, object]:
    note: dict[str, object] = {
        "v": 2,
        "id": str(uuid.uuid4()),
        "lesson": "0001",
        "page": LESSON_NAME,
        "anchor": "课程导览",
        "quote": "原文一句",
        "note": "这里为什么这样？",
        "ts": "2026-12-18T13:30:00.000Z",
        "source": "page",
        "synced": False,
    }
    note.update(overrides)
    return note


def request(
    port: int,
    method: str,
    path: str,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        data = resp.read()
        lowered = {key.lower(): value for key, value in resp.getheaders()}
        return resp.status, lowered, data
    finally:
        conn.close()


def post_json(port: int, path: str, payload: object) -> tuple[int, dict[str, str], dict]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    status, headers, data = request(port, "POST", path, body, {"Content-Type": "application/json"})
    return status, headers, json.loads(data.decode("utf-8"))


@contextmanager
def serving(ws: Path) -> Iterator[int]:
    server = build_server(ws, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield int(server.server_address[1])
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture()
def running(tmp_path: Path) -> Iterator[tuple[Path, int]]:
    ws = tmp_path / "c51-course"
    (ws / "lessons").mkdir(parents=True)
    (ws / "assets").mkdir()
    (ws / "lessons" / LESSON_NAME).write_text(
        "<!doctype html><title>课程导览</title><p>你好</p>", encoding="utf-8"
    )
    (ws / "assets" / "notes-panel.js").write_text("console.log('notes');\n", encoding="utf-8")
    (ws / "assets" / "lesson.css").write_text("body { color: #fff; }\n", encoding="utf-8")
    (ws / "assets" / "data.json").write_text('{"ok": true}\n', encoding="utf-8")
    (ws / "assets" / "pixel.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (ws / "MISSION.md").write_text("机密目标", encoding="utf-8")
    with serving(ws) as port:
        yield ws, port


# ---------------------------------------------------------------------------
# health / 静态托管
# ---------------------------------------------------------------------------


def test_health_and_root_redirect(running: tuple[Path, int]) -> None:
    ws, port = running

    status, headers, data = request(port, "GET", "/api/health")
    assert status == 200
    assert headers["content-type"].startswith("application/json")
    assert headers["access-control-allow-origin"] == "*"
    assert json.loads(data) == {
        "ok": True,
        "schema": 2,
        "workspace": ws.name,
        "notes": 0,
    }

    status, headers, _ = request(port, "GET", "/")
    assert status == 302
    assert headers["location"] == LESSON_PATH
    assert headers["location"].isascii()

    status, headers, data = request(port, "GET", headers["location"])
    assert status == 200
    assert headers["content-type"] == "text/html; charset=utf-8"
    assert "你好".encode() in data


def test_root_without_lessons_and_empty_notes(tmp_path: Path) -> None:
    ws = tmp_path / "empty-course"
    (ws / "lessons").mkdir(parents=True)

    with serving(ws) as port:
        status, headers, data = request(port, "GET", "/")
        assert status == 200
        assert headers["content-type"] == "text/plain; charset=utf-8"
        assert "还没有课节" in data.decode("utf-8")

        status, headers, data = request(port, "GET", "/api/notes")
        assert status == 200
        assert headers["access-control-allow-origin"] == "*"
        assert json.loads(data) == {"notes": [], "total": 0}


def test_static_assets_and_mime(running: tuple[Path, int]) -> None:
    _, port = running
    cases = [
        ("/assets/notes-panel.js", "text/javascript", b"console.log"),
        ("/assets/lesson.css", "text/css", b"body"),
        ("/assets/data.json", "application/json", b'"ok"'),
        ("/assets/pixel.png", "image/png", b"\x89PNG"),
    ]
    for path, content_type, expected in cases:
        status, headers, data = request(port, "GET", path)
        assert status == 200, path
        assert headers["content-type"].startswith(content_type), path
        assert expected in data, path


@pytest.mark.parametrize(
    "path",
    [
        "/assets/../MISSION.md",
        "/assets/%2e%2e/MISSION.md",
        "/assets/..%2fMISSION.md",
        "/assets/%2e%2e%5cMISSION.md",
        "/lessons/../MISSION.md",
        "/lessons/%2e%2e%2fMISSION.md",
        "/lessons/",
        "/assets/",
        "/lessons/missing.html",
        "/assets/missing.js",
    ],
)
def test_static_rejects_traversal_and_missing(running: tuple[Path, int], path: str) -> None:
    _, port = running
    status, _, data = request(port, "GET", path)
    assert status == 404
    assert "机密目标" not in data.decode("utf-8", errors="replace")


def test_unknown_path_returns_404(running: tuple[Path, int]) -> None:
    _, port = running
    status, _, _ = request(port, "GET", "/nope")
    assert status == 404


# ---------------------------------------------------------------------------
# /api/notes
# ---------------------------------------------------------------------------


def test_post_notes_saves_and_lists(running: tuple[Path, int]) -> None:
    ws, port = running
    first = make_note(id=str(uuid.uuid4()), ts="2026-12-18T13:30:00.000Z")
    second = make_note(id=str(uuid.uuid4()), ts="2026-12-18T13:31:00.000Z", note="第二条")

    status, headers, payload = post_json(port, "/api/notes", {"notes": [second, first]})
    assert status == 200
    assert headers["access-control-allow-origin"] == "*"
    assert payload["saved"] == 2
    assert payload["skipped"] == 0
    assert len(payload["results"]) == 2
    assert all(item["action"] == "saved" for item in payload["results"])

    jsonl = ws / ".notes" / "0001.jsonl"
    raw = jsonl.read_text(encoding="utf-8")
    assert raw.endswith("\n")
    lines = raw.splitlines()
    assert len(lines) == 2
    rows = [json.loads(line) for line in lines]
    assert all(row["v"] == 2 and row["synced"] is True and row["id"] for row in rows)
    assert [row["note"] for row in rows] == ["第二条", "这里为什么这样？"]

    status, headers, data = request(port, "GET", "/api/notes?lesson=0001")
    assert status == 200
    assert headers["access-control-allow-origin"] == "*"
    body = json.loads(data)
    assert body["total"] == 2
    assert [row["id"] for row in body["notes"]] == [first["id"], second["id"]]

    status, _, data = request(port, "GET", "/api/notes")
    assert json.loads(data)["total"] == 2

    status, _, data = request(port, "GET", "/api/notes?lesson=0002")
    assert json.loads(data) == {"notes": [], "total": 0}

    status, _, data = request(port, "GET", "/api/health")
    assert json.loads(data)["notes"] == 2


def test_post_notes_is_idempotent_and_dedupes_content(running: tuple[Path, int]) -> None:
    ws, port = running
    first = make_note()

    status, _, payload = post_json(port, "/api/notes", {"notes": [first]})
    assert status == 200
    assert payload["saved"] == 1

    status, _, payload = post_json(port, "/api/notes", {"notes": [first]})
    assert status == 200
    assert payload["saved"] == 0
    assert payload["skipped"] == 1
    assert payload["results"] == [
        {"id": first["id"], "action": "skipped", "reason": "duplicate-id"}
    ]

    same_content = {**first, "id": str(uuid.uuid4())}
    status, _, payload = post_json(port, "/api/notes", {"notes": [same_content]})
    assert status == 200
    assert payload["saved"] == 0
    assert payload["skipped"] == 1
    assert payload["results"][0]["reason"] == "duplicate-content"

    jsonl = ws / ".notes" / "0001.jsonl"
    assert len(jsonl.read_text(encoding="utf-8").splitlines()) == 1


def test_post_single_note_object_and_invalid_batch_writes_nothing(
    running: tuple[Path, int],
) -> None:
    ws, port = running
    single = make_note()

    status, _, payload = post_json(port, "/api/notes", single)
    assert status == 200
    assert payload["saved"] == 1

    jsonl = ws / ".notes" / "0001.jsonl"
    before = jsonl.read_text(encoding="utf-8")

    valid_new = make_note(note="合法但同批有坏条目")
    status, headers, payload = post_json(
        port, "/api/notes", {"notes": [valid_new, make_note(lesson="12")]}
    )
    assert status == 400
    assert headers["access-control-allow-origin"] == "*"
    assert payload["ok"] is False
    assert "课号" in str(payload["error"])
    assert jsonl.read_text(encoding="utf-8") == before

    status, _, payload = post_json(port, "/api/notes", {"notes": [make_note(note="   ")]})
    assert status == 400
    assert payload["ok"] is False
    assert "笔记内容" in str(payload["error"])
    assert jsonl.read_text(encoding="utf-8") == before


@pytest.mark.parametrize(
    "body",
    [
        b"{",
        b"[]",
        b'{"notes": "x"}',
        b'{"notes": [1]}',
        b"{}",
        "不是 JSON".encode(),
    ],
)
def test_post_malformed_body_returns_400(running: tuple[Path, int], body: bytes) -> None:
    ws, port = running
    status, headers, data = request(
        port, "POST", "/api/notes", body, {"Content-Type": "application/json"}
    )
    assert status == 400
    assert headers["content-type"].startswith("application/json")
    assert headers["access-control-allow-origin"] == "*"
    payload = json.loads(data)
    assert payload["ok"] is False
    assert payload["error"]
    assert not (ws / ".notes").exists()


def test_post_body_over_1mb_returns_413(running: tuple[Path, int]) -> None:
    _, port = running
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.putrequest("POST", "/api/notes")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(MAX_BODY + 1))
        conn.endheaders()
        resp = conn.getresponse()
        data = resp.read()
        assert resp.status == 413
        assert resp.getheader("Access-Control-Allow-Origin") == "*"
        payload = json.loads(data.decode("utf-8"))
        assert payload["ok"] is False
    finally:
        conn.close()


def test_get_notes_with_corrupt_jsonl_returns_500(running: tuple[Path, int]) -> None:
    ws, port = running
    notes_dir = ws / ".notes"
    notes_dir.mkdir()
    (notes_dir / "0001.jsonl").write_text("not-json\n", encoding="utf-8")

    status, headers, data = request(port, "GET", "/api/notes")
    assert status == 500
    assert headers["access-control-allow-origin"] == "*"
    payload = json.loads(data)
    assert payload["ok"] is False
    assert "笔记 JSON 格式错误：0001.jsonl 第 1 行" in payload["error"]

    status, _, data = request(port, "GET", "/api/health")
    assert status == 500
    assert json.loads(data)["ok"] is False


# ---------------------------------------------------------------------------
# 方法 / CORS / 主机限制
# ---------------------------------------------------------------------------


def test_options_and_method_not_allowed(running: tuple[Path, int]) -> None:
    _, port = running

    status, headers, data = request(port, "OPTIONS", "/api/notes")
    assert status == 204
    assert data == b""
    assert headers["access-control-allow-origin"] == "*"
    assert headers["access-control-allow-headers"] == "Content-Type"
    assert headers["access-control-allow-methods"] == "GET, POST, OPTIONS"

    status, headers, data = request(port, "DELETE", "/api/notes")
    assert status == 405
    assert headers["allow"] == "GET, POST, OPTIONS"
    assert headers["access-control-allow-origin"] == "*"
    assert json.loads(data)["ok"] is False

    status, headers, _ = request(port, "PUT", "/api/health")
    assert status == 405
    assert headers["allow"]

    status, headers, _ = request(port, "POST", "/api/health")
    assert status == 405
    assert headers["allow"]

    status, headers, _ = request(port, "PATCH", LESSON_PATH)
    assert status == 405
    assert headers["allow"] == "GET"

    status, _, _ = request(port, "POST", LESSON_PATH, b"x", {"Content-Type": "text/plain"})
    assert status in (404, 405)

    status, headers, data = request(port, "GET", "/api/nope")
    assert status == 404
    assert headers["access-control-allow-origin"] == "*"
    assert json.loads(data)["ok"] is False


def test_build_server_rejects_non_loopback(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="只允许本机地址"):
        build_server(tmp_path, "0.0.0.0", 0)
    with pytest.raises(ValueError, match="只允许本机地址"):
        build_server(tmp_path, "192.168.1.10", 0)


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_build_server_accepts_loopback_hosts(tmp_path: Path, host: str) -> None:
    server = build_server(tmp_path, host, 0)
    try:
        assert isinstance(server.server_address[1], int)
        assert server.server_address[1] > 0
    finally:
        server.server_close()


def test_build_server_rejects_port_in_use(tmp_path: Path) -> None:
    first = build_server(tmp_path, "127.0.0.1", 0)
    try:
        port = int(first.server_address[1])
        with pytest.raises(OSError):
            build_server(tmp_path, "127.0.0.1", port)
    finally:
        first.server_close()


def test_method_not_allowed_drains_small_body(running: tuple[Path, int]) -> None:
    _, port = running
    payload = b"x" * 65536
    for _ in range(20):
        status, headers, _ = request(
            port, "POST", LESSON_PATH, payload, {"Content-Type": "text/plain"}
        )
        assert status == 405
        assert headers["allow"] == "GET"
