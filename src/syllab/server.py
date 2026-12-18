"""课谱 · 本地笔记服务（标准库 HTTP 服务，P1-2a）。

只绑本机回环地址：静态托管 `<ws>/lessons/`、`<ws>/assets/`，并提供
`/api/health`、`/api/notes`（读写 `.notes/*.jsonl`）。规格见 `docs/notes.md` §3/§6。
"""

from __future__ import annotations

import contextlib
import json
import mimetypes
import os
import socket
from collections.abc import Callable, Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .notes_store import list_notes, merge_notes, read_notes

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_MAX_BODY_BYTES = 1024 * 1024
_STATIC_MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css",
    ".js": "text/javascript",
    ".json": "application/json",
}


class _NotesHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    # Windows 下 SO_REUSEADDR 允许两进程同时绑同一端口，仅在 POSIX 启用。
    allow_reuse_address = os.name != "nt"


class _NotesHTTPServerV6(_NotesHTTPServer):
    address_family = socket.AF_INET6


def _lesson_names(ws: Path) -> list[str]:
    lessons_dir = ws / "lessons"
    if not lessons_dir.is_dir():
        return []
    return sorted(path.name for path in lessons_dir.glob("*.html") if path.is_file())


class _NotesHandler(BaseHTTPRequestHandler):
    workspace: Path

    # 静默请求日志，别刷屏。
    def log_message(self, format: str, *args: object) -> None:
        return

    def __getattr__(self, name: str) -> Callable[[], None]:
        if name.startswith("do_"):
            return self._method_not_allowed
        raise AttributeError(name)

    # ------------------------------------------------------------------
    # 响应辅助
    # ------------------------------------------------------------------

    def _is_api(self) -> bool:
        return urlsplit(self.path).path.startswith("/api/")

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if self._is_api():
            self._send_cors_headers()
        if headers:
            for key, value in headers.items():
                self.send_header(key, value)
        self.end_headers()
        if body:
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                self.wfile.write(body)

    def _send_json(
        self,
        status: int,
        payload: Any,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8", headers)

    def _send_text(
        self,
        status: int,
        text: str,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self._send_bytes(status, text.encode("utf-8"), "text/plain; charset=utf-8", headers)

    def _drain_body(self) -> None:
        """排空小请求体，避免 Windows 回环连接回 405 时因未读字节触发 TCP RST。"""
        if self.headers.get("Expect", "").lower() == "100-continue":
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return
        if not (0 < length <= _MAX_BODY_BYTES):
            return
        prev_timeout = self.connection.gettimeout()
        with contextlib.suppress(OSError):
            self.connection.settimeout(0.2)
            try:
                self.rfile.read(length)
            finally:
                self.connection.settimeout(prev_timeout)

    def _method_not_allowed(self) -> None:
        self._drain_body()
        if self._is_api():
            self._send_json(
                405,
                {"ok": False, "error": "方法不允许"},
                {"Allow": "GET, POST, OPTIONS"},
            )
        else:
            self._send_text(405, "405 方法不允许\n", {"Allow": "GET"})

    # ------------------------------------------------------------------
    # 路由
    # ------------------------------------------------------------------

    def do_GET(self) -> None:
        split = urlsplit(self.path)
        path = split.path
        if path == "/api/health":
            self._handle_health()
            return
        if path == "/api/notes":
            self._handle_get_notes(split.query)
            return
        if path.startswith("/api/"):
            self._send_json(404, {"ok": False, "error": "接口不存在"})
            return
        if path == "/":
            self._handle_root()
            return
        decoded = unquote(path)
        if decoded.startswith("/lessons/"):
            self._serve_static("lessons", decoded[len("/lessons/") :])
            return
        if decoded.startswith("/assets/"):
            self._serve_static("assets", decoded[len("/assets/") :])
            return
        self._send_text(404, "404 找不到页面\n")

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path == "/api/notes":
            self._handle_post_notes()
            return
        if path == "/api/health":
            self._method_not_allowed()
            return
        if path.startswith("/api/"):
            self._send_json(404, {"ok": False, "error": "接口不存在"})
            return
        decoded = unquote(path)
        if decoded == "/" or decoded.startswith("/lessons/") or decoded.startswith("/assets/"):
            self._method_not_allowed()
            return
        self._send_text(404, "404 找不到页面\n")

    def do_OPTIONS(self) -> None:
        path = urlsplit(self.path).path
        if path.startswith("/api/"):
            self.send_response(204)
            self._send_cors_headers()
            self.end_headers()
            return
        self._method_not_allowed()

    # ------------------------------------------------------------------
    # 各路由实现
    # ------------------------------------------------------------------

    def _handle_health(self) -> None:
        try:
            count = len(read_notes(self.workspace))
        except (ValueError, OSError) as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})
            return
        self._send_json(
            200,
            {
                "ok": True,
                "schema": 2,
                "workspace": self.workspace.name,
                "notes": count,
            },
        )

    def _handle_get_notes(self, query: str) -> None:
        params = parse_qs(query)
        values = params.get("lesson")
        lesson = values[0] if values else None
        try:
            notes = list_notes(self.workspace, lesson)
        except (ValueError, OSError) as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})
            return
        self._send_json(200, {"notes": notes, "total": len(notes)})

    def _handle_post_notes(self) -> None:
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length) if raw_length is not None else 0
        except ValueError:
            length = -1
        if length < 0:
            self._send_json(400, {"ok": False, "error": "Content-Length 不合法"})
            return
        if length > _MAX_BODY_BYTES:
            self._send_json(413, {"ok": False, "error": "请求体过大（超过 1 MB）"})
            return
        body = self.rfile.read(length) if length else b""
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"ok": False, "error": "请求体不是合法 JSON"})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"ok": False, "error": "请求体必须是 JSON 对象"})
            return

        if "notes" in payload:
            raw_items = payload["notes"]
            if not isinstance(raw_items, list):
                self._send_json(400, {"ok": False, "error": "notes 必须是数组"})
                return
        else:
            raw_items = [payload]

        notes: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                self._send_json(400, {"ok": False, "error": "每条笔记必须是 JSON 对象"})
                return
            notes.append(item)

        try:
            outcome = merge_notes(self.workspace, notes)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return
        except OSError as exc:
            self._send_json(500, {"ok": False, "error": f"保存笔记失败：{exc}"})
            return
        self._send_json(200, outcome)

    def _handle_root(self) -> None:
        names = _lesson_names(self.workspace)
        if not names:
            self._send_text(200, "还没有课节：请在 lessons/ 下放 NNNN-*.html。\n")
            return
        location = "/lessons/" + quote(names[0], safe="")
        self._send_bytes(302, b"", "text/plain; charset=utf-8", {"Location": location})

    def _serve_static(self, subdir: str, name: str) -> None:
        if not name or name in {".", ".."} or any(ch in name for ch in "/\\:\x00"):
            self._send_text(404, "404 找不到文件\n")
            return
        base = (self.workspace / subdir).resolve()
        candidate = (base / name).resolve()
        if not candidate.is_relative_to(base) or not candidate.is_file():
            self._send_text(404, "404 找不到文件\n")
            return
        try:
            body = candidate.read_bytes()
        except OSError:
            self._send_text(404, "404 找不到文件\n")
            return
        content_type = _STATIC_MIME.get(candidate.suffix.lower())
        if content_type is None:
            guessed, _ = mimetypes.guess_type(candidate.name)
            content_type = guessed or "application/octet-stream"
        self._send_bytes(200, body, content_type)


def build_server(ws: Path, host: str, port: int) -> ThreadingHTTPServer:
    """建本地笔记 HTTP 服务（测试可传 `port=0` 取随机端口）。"""
    if host not in _LOOPBACK_HOSTS:
        raise ValueError("只允许本机地址（127.0.0.1 / localhost）")
    workspace = Path(ws).resolve()
    workspace_ref = workspace

    class Handler(_NotesHandler):
        workspace = workspace_ref

    server_class = _NotesHTTPServerV6 if ":" in host else _NotesHTTPServer
    return server_class((host, port), Handler)


def run_server(ws: Path, host: str = "127.0.0.1", port: int = 8765) -> None:
    """启动本地笔记服务并阻塞；Ctrl+C 时关闭并正常返回。"""
    server = build_server(ws, host, port)
    bound_port = server.server_address[1]
    url_host = f"[{host}]" if ":" in host else host
    print(f"课谱 · 笔记服务已启动：http://{url_host}:{bound_port}/", flush=True)
    names = _lesson_names(Path(ws))
    if names:
        print(f"课节页：http://{url_host}:{bound_port}/lessons/{names[0]}", flush=True)
    print("按 Ctrl+C 停止", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
