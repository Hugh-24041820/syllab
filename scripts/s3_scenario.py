"""课谱 · S3 笔记闭环场景脚本（P1 验收，对照 `docs/notes.md` §8）。

用法：`uv run python scripts/s3_scenario.py`

流程（临时工作区，不污染仓库）：
  1. `syllab init c51 --path <tmp>` 建工作区
  2. 起 `syllab serve`（随机空闲端口）→ `/api/health` 正常、`/` 302 到课节页、课节页 200、`assets/notes-panel.js` 200
  3. 模拟课节页 `POST /api/notes` 记 2 条 → 200 `saved: 2`
  4. `<ws>/.notes/0001.jsonl` 2 行（`v==2`、`synced is True`、`id` 非空）；`GET /api/notes?lesson=0001` → `total: 2`
  5. 停服务 → `syllab notes --json` → `total:2`、`0001` 2 条
  6. `syllab review` → `review.md` 含 `## 笔记` 且两条文字都在
  7. `syllab export --out site` → `site/review.html` 含两条文字、`site/index.html` 有 `review.html` 链接
  8. 幂等/合并：重复 POST 同 2 条 → `saved:0, skipped:2`（仍 2 行）；`syllab notes import` 旧式队列 jsonl（无 id、`synced:false`）→ `saved:1` 后 3 行（新行 `v==2`、有 `id`、`synced:true`）；再导一次 → `saved:0, duplicate:1`，仍 3 行
全过打印 `S3 通过 8/8` 并 exit 0；任一条失败打印中文原因并 exit 1。
"""

from __future__ import annotations

import http.client
import json
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "127.0.0.1"
STEP_NAMES = [
    "1 init 建工作区",
    "2 serve 启动与静态托管",
    "3 页面 POST 记 2 条",
    "4 jsonl 落盘与 /api/notes 列出",
    "5 notes --json 汇总 2 条",
    "6 review.md 含 ## 笔记 并引用 2 条",
    "7 export 生成 review.html 与首页链接",
    "8 幂等去重与旧式队列合并",
]


def _run(args: list[str], cwd: Path = ROOT) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "syllab", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, 0))
        return int(s.getsockname()[1])


class Server:
    def __init__(self, ws: Path, port: int) -> None:
        self.port = port
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "syllab", "serve", "--workspace", str(ws), "--port", str(port)],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def wait_health(self, timeout: float = 20.0) -> dict | None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.proc.poll() is not None:
                return None
            try:
                status, _, body = self.request("GET", "/api/health")
                if status == 200:
                    return json.loads(body)
            except Exception:
                pass
            time.sleep(0.25)
        return None

    def request(
        self, method: str, path: str, payload: dict | None = None
    ) -> tuple[int, dict[str, str], str]:
        conn = http.client.HTTPConnection(HOST, self.port, timeout=10)
        try:
            headers = {}
            data = None
            if payload is not None:
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                headers["Content-Type"] = "application/json"
            conn.request(method, path, body=data, headers=headers)
            resp = conn.getresponse()
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, dict(resp.getheaders()), body
        finally:
            conn.close()

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=6)

    def output(self) -> str:
        try:
            if self.proc.stdout is None:
                return ""
            return self.proc.stdout.read() or ""
        except Exception:
            return ""


def _notes_payload(notes: list[dict]) -> dict:
    return {"notes": notes}


def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, ok, detail))
        print(
            ("PASS  " if ok else "FAIL  ") + name + (f" —— {detail}" if detail and not ok else "")
        )

    with tempfile.TemporaryDirectory(prefix="syllab-s3-") as tmp:
        tmp_path = Path(tmp)
        ws = tmp_path / "c51-course"

        # 1. init
        rc, out = _run(["init", "c51", "--path", str(tmp_path)])
        ok = rc == 0 and ws.is_dir()
        check(STEP_NAMES[0], ok, f"rc={rc} out={out.strip()[:200]}")

        serve: Server | None = None
        health: dict | None = None
        jsonl: Path | None = None
        dup_ok = False
        rows_after_dup = -1
        try:
            # 2. serve 起服务 + 静态托管
            port = _free_port()
            serve = Server(ws, port)
            health = serve.wait_health()
            if health is None:
                detail = "serve 未在 20 秒内就绪；输出：" + serve.output().strip()[:300]
                check(STEP_NAMES[1], False, detail)
            else:
                st_root, hdr_root, _ = serve.request("GET", "/")
                loc = hdr_root.get("Location") or hdr_root.get("location") or ""
                st_lesson, hdr_lesson, body_lesson = serve.request("GET", loc or "/lessons/")
                st_asset, _, _ = serve.request("GET", "/assets/notes-panel.js")
                ok = (
                    health.get("ok") is True
                    and health.get("schema") == 2
                    and st_root == 302
                    and loc.startswith("/lessons/0001")
                    and st_lesson == 200
                    and "text/html" in (hdr_lesson.get("Content-Type") or "").lower()
                    and st_asset == 200
                )
                check(
                    "2 serve 启动与静态托管",
                    ok,
                    f"health={health} root={st_root} loc={loc} lesson={st_lesson} asset={st_asset}",
                )

            if serve is not None and health is not None:
                # 3. 页面 POST 2 条
                note1 = {
                    "v": 2,
                    "id": str(uuid.uuid4()),
                    "lesson": "0001",
                    "page": "0001-课程导览.html",
                    "anchor": "课程导览",
                    "quote": "课谱把一次性的对话留在本地",
                    "note": "为什么说对话留不住？",
                    "ts": "2026-12-18T13:30:00.000Z",
                    "source": "page",
                    "synced": False,
                }
                note2 = {
                    "v": 2,
                    "id": str(uuid.uuid4()),
                    "lesson": "0001",
                    "page": "0001-课程导览.html",
                    "anchor": "三条规则",
                    "quote": "五条代码规则把关",
                    "note": "规则 R1 到 R5 分别管什么？",
                    "ts": "2026-12-18T13:31:00.000Z",
                    "source": "page",
                    "synced": False,
                }
                st, _, body = serve.request("POST", "/api/notes", _notes_payload([note1, note2]))
                try:
                    resp = json.loads(body)
                except json.JSONDecodeError:
                    resp = {}
                check(
                    STEP_NAMES[2],
                    st == 200 and resp.get("saved") == 2,
                    f"status={st} body={body[:200]}",
                )

                # 4. jsonl 落盘 + GET /api/notes
                jsonl = ws / ".notes" / "0001.jsonl"
                if not jsonl.is_file():
                    alt = ws / "notes" / "0001.jsonl"
                    jsonl = alt if alt.is_file() else jsonl
                rows = _read_jsonl(jsonl) if jsonl.is_file() else []
                rows_ok = len(rows) == 2 and all(
                    r.get("v") == 2 and r.get("synced") is True and r.get("id") for r in rows
                )
                st_g, _, body_g = serve.request("GET", "/api/notes?lesson=0001")
                try:
                    resp_g = json.loads(body_g)
                except json.JSONDecodeError:
                    resp_g = {}
                check(
                    STEP_NAMES[3],
                    rows_ok and st_g == 200 and resp_g.get("total") == 2,
                    f"jsonl={jsonl} rows={len(rows)} get={st_g} total={resp_g.get('total')}",
                )

                # 7 的前半：重复 POST 同 2 条
                st_dup, _, body_dup = serve.request(
                    "POST", "/api/notes", _notes_payload([note1, note2])
                )
                try:
                    resp_dup = json.loads(body_dup)
                except json.JSONDecodeError:
                    resp_dup = {}
                dup_ok = (
                    st_dup == 200 and resp_dup.get("saved") == 0 and resp_dup.get("skipped") == 2
                )
                rows_after_dup = len(_read_jsonl(jsonl)) if jsonl.is_file() else -1

            serve.stop()
            serve = None

            # 5. syllab notes --json
            rc, out = _run(["notes", str(ws), "--json"])
            try:
                data = json.loads(out[out.find("{") : out.rfind("}") + 1])
            except Exception:
                data = {}
            ok5 = (
                rc == 0
                and data.get("total") == 2
                and data.get("lessons") == [{"number": "0001", "count": 2}]
            )
            check(STEP_NAMES[4], ok5, f"rc={rc} out={out.strip()[:200]}")

            # 6. review.md 引用
            rc, out = _run(["review", str(ws)])
            review_md = ws / "review.md"
            text = review_md.read_text(encoding="utf-8") if review_md.is_file() else ""
            ok6 = (
                rc == 0
                and "## 笔记" in text
                and "课谱把一次性的对话留在本地" in text
                and "为什么说对话留不住？" in text
                and "规则 R1 到 R5 分别管什么？" in text
            )
            check(STEP_NAMES[5], ok6, f"rc={rc} len={len(text)}")

            # 7. export 静态站
            rc, out = _run(["export", str(ws), "--out", "site"])
            review_html = ws / "site" / "review.html"
            index_html = ws / "site" / "index.html"
            html = review_html.read_text(encoding="utf-8") if review_html.is_file() else ""
            idx = index_html.read_text(encoding="utf-8") if index_html.is_file() else ""
            ok7 = (
                rc == 0
                and review_html.is_file()
                and "为什么说对话留不住？" in html
                and "规则 R1 到 R5 分别管什么？" in html
                and "review.html" in idx
            )
            check(STEP_NAMES[6], ok7, f"rc={rc} review={review_html.is_file()}")

            # 8. 幂等/合并（后半：notes import 旧式队列）
            if jsonl is not None:
                queue_path = tmp_path / "queue.jsonl"
                queue_entry = {
                    "ts": "2026-12-18T13:40:00.000Z",
                    "lesson": "0001",
                    "page": "0001-课程导览.html",
                    "anchor": "离线",
                    "quote": "",
                    "note": "离线暂存的第三条：连上再合并",
                    "synced": False,
                }
                queue_path.write_text(
                    json.dumps(queue_entry, ensure_ascii=False) + "\n", encoding="utf-8"
                )

                def _run_import() -> tuple[int, str]:
                    rc_a, out_a = _run(
                        ["notes", "import", str(queue_path), "--workspace", str(ws), "--json"]
                    )
                    if rc_a == 2 and ("No such command" in out_a or "No such option" in out_a):
                        rc_a, out_a = _run(
                            ["notes-import", str(queue_path), "--workspace", str(ws), "--json"]
                        )
                    return rc_a, out_a

                rc_i1, out_i1 = _run_import()
                rows3 = _read_jsonl(jsonl) if jsonl.is_file() else []
                new_row = rows3[-1] if len(rows3) == 3 else {}
                rc_i2, out_i2 = _run_import()
                rows_final = _read_jsonl(jsonl) if jsonl.is_file() else []
                ok8 = (
                    dup_ok
                    and rows_after_dup == 2
                    and rc_i1 == 0
                    and len(rows3) == 3
                    and new_row.get("v") == 2
                    and bool(new_row.get("id"))
                    and new_row.get("synced") is True
                    and rc_i2 == 0
                    and len(rows_final) == 3
                )
                check(
                    "8 幂等去重与旧式队列合并",
                    ok8,
                    f"dup_ok={dup_ok} after_dup={rows_after_dup} import1={rc_i1} "
                    f"n={len(rows3)} import2={rc_i2} n={len(rows_final)} "
                    f"out1={out_i1.strip()[:120]} out2={out_i2.strip()[:120]}",
                )
            else:
                check(STEP_NAMES[7], False, "前置步骤未产出 jsonl")
        finally:
            if serve is not None:
                serve.stop()

    done = {name for name, _, _ in results}
    for name in STEP_NAMES:
        if name not in done:
            results.append((name, False, "前置步骤未完成，未执行"))
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    if passed == total:
        print(f"S3 通过 {passed}/{total}")
        return 0
    print(f"S3 未通过：{passed}/{total}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
