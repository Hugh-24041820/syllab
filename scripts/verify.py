"""课谱 · 一条命令留验证证据。

用法：`uv run python scripts/verify.py`（或 `just verify`）。
把每条断言的命令、退出码、期望行为、实际输出摘要写进 `verify-report/`（不入库）。
任何一条不符合预期，脚本以退出码 1 结束。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "verify-report"
COMMANDS = [
    "init",
    "plan",
    "check",
    "status",
    "export",
    "lesson",
    "notes",
    "review",
    "handoff",
    "chat",
    "import",
    "serve",
    "setup",
    "doctor",
    "mcp",
]
IMPORT_HEADER = ["资料", "类型", "来源", "转换工具+版本", "状态", "用途", "SHA-256"]
IMPORT_STATUSES = {"已转换", "待处理", "需 OCR"}
HANDOFF_SECTIONS = [
    "## 1. 四问速答",
    "## 2. 使命（MISSION.md）",
    "## 3. 课程进度",
    "## 4. 卡点与未解决笔记",
    "## 5. 下一步",
    "## 6. 教学口径与约束",
    "## 7. 术语表（已学范围）",
]
HANDOFF_QUICK_LABELS = ("- 学到哪：", "- 卡在什么概念：", "- 下一课：", "- 教学口径：")
CHAT_ENV = ("SYLLAB_API_BASE", "SYLLAB_API_KEY", "SYLLAB_MODEL", "SYLLAB_TIMEOUT")


@dataclass
class Step:
    name: str
    command: str
    exit_code: int | None
    passed: bool
    expected: str
    evidence: str


def run(
    args: list[str],
    cwd: Path = ROOT,
    stdin_text: str | None = None,
    env_overrides: dict[str, str | None] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", COLUMNS="100")
    for name, value in (env_overrides or {}).items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return subprocess.run(
        args,
        cwd=str(cwd),
        env=env,
        input=stdin_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )


def tail(text: str, lines: int = 6, width: int = 120) -> str:
    picked = [ln.rstrip() for ln in (text or "").strip().splitlines() if ln.strip()][-lines:]
    return "\n".join(ln[:width] for ln in picked)


def parse_import_rows(workspace: Path) -> list[list[str]]:
    text = (workspace / "RESOURCES.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    if "## 导入资料" not in [line.strip() for line in lines]:
        return []
    start = [line.strip() for line in lines].index("## 导入资料")
    rows: list[list[str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("## "):
            break
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells == IMPORT_HEADER or all(cell and set(cell) <= {"-", ":"} for cell in cells):
            continue
        rows.append(cells)
    return rows


def check(
    name: str, args: list[str], expected_exit: int, must: list[str], *, cwd: Path = ROOT
) -> tuple[Step, str]:
    proc = run([sys.executable, "-m", "syllab", *args], cwd=cwd)
    out = proc.stdout + proc.stderr
    missing = [m for m in must if m not in out]
    passed = proc.returncode == expected_exit and not missing
    expected = f"exit {expected_exit}" + (f"，输出含 {'、'.join(must)}" if must else "")
    step = Step(name, " ".join(["syllab", *args]), proc.returncode, passed, expected, tail(out))
    return step, out


def main() -> int:
    python = sys.executable
    steps: list[Step] = []

    # 1. CLI 入口与命令表
    step, out = check("help 列出 15 个命令", ["--help"], 0, COMMANDS)
    steps.append(step)

    # 2. 单元测试
    proc = run([python, "-m", "pytest", "-q"])
    out = proc.stdout + proc.stderr
    last = tail(out, 2)
    steps.append(
        Step(
            "pytest 全绿",
            "pytest -q",
            proc.returncode,
            proc.returncode == 0,
            "exit 0，无 failed",
            last,
        )
    )

    # 3. 静态检查（ruff 缺失时跳过，不算失败）
    ruff = shutil.which("ruff")
    if ruff:
        proc = run([ruff, "check", "."])
        steps.append(
            Step(
                "ruff 无告警",
                "ruff check .",
                proc.returncode,
                proc.returncode == 0,
                "exit 0",
                tail(proc.stdout + proc.stderr, 3),
            )
        )
    else:
        steps.append(
            Step(
                "ruff 无告警",
                "ruff check .",
                None,
                True,
                "已跳过（PATH 无 ruff，先 uv sync）",
                "skipped",
            )
        )

    # 4. 好样例：0 错、0 提醒
    step, _ = check(
        "check 好样例 0 错", ["check", "examples/c51-course"], 0, ["全部通过", "0 个错误"]
    )
    steps.append(step)

    # 5. 坏样例：恰好 4 个错误，四条规则都在
    step, _ = check(
        "check 坏样例 4 错",
        ["check", "examples/broken-course"],
        1,
        ["4 个错误", "R1", "R2", "R3", "R5"],
    )
    steps.append(step)

    # 6. 计划书
    step, _ = check("plan 列出 3 课", ["plan", "examples/c51-course"], 0, ["0001", "0002", "0003"])
    steps.append(step)

    # 7. lesson 只打印提示词，不写文件
    before = sorted(p.name for p in (ROOT / "examples/c51-course").rglob("*"))
    step, _ = check("lesson 输出提示词", ["lesson", "0001", "examples/c51-course"], 0, ["0001"])
    after = sorted(p.name for p in (ROOT / "examples/c51-course").rglob("*"))
    if before != after:
        step.passed = False
        step.expected += "，且不写任何文件"
        step.evidence = "工作区文件列表变了"
    steps.append(step)

    # 8. status / notes 在真实样例上可运行
    step, _ = check("status 学习台", ["status", "examples/c51-course"], 0, ["今日学习台"])
    steps.append(step)
    step, _ = check("notes 可运行", ["notes", "examples/c51-course"], 0, [])
    steps.append(step)

    # 8b. handoff S2：7 节齐全、四问速答 4 行非空、含 0001/0002，且不写文件
    handoff_file = ROOT / "examples/c51-course/handoff.md"
    had_handoff = handoff_file.exists()
    proc = run([python, "-m", "syllab", "handoff", "--stdout", "examples/c51-course"])
    out = proc.stdout + proc.stderr
    problems = []
    missing_sections = [title for title in HANDOFF_SECTIONS if title not in out]
    if missing_sections:
        problems.append("缺节标题：" + "、".join(missing_sections))
    quick_block = (
        out.split("## 1. 四问速答", 1)[1].split("## 2.", 1)[0] if "## 1. 四问速答" in out else ""
    )
    quick_lines = [
        line.strip() for line in quick_block.splitlines() if line.strip().startswith("- ")
    ]
    for label in HANDOFF_QUICK_LABELS:
        matched = next((line for line in quick_lines if line.startswith(label)), None)
        if matched is None or not matched[len(label) :].strip():
            problems.append(f"四问速答缺内容：{label}")
    for needle in ("0001", "0002"):
        if needle not in out:
            problems.append(f"输出不含 {needle}")
    if not had_handoff and handoff_file.exists():
        problems.append("--stdout 不应写出 examples/c51-course/handoff.md")
    steps.append(
        Step(
            "handoff 交接包 S2 四问",
            "syllab handoff --stdout examples/c51-course",
            proc.returncode,
            proc.returncode == 0 and not problems,
            "exit 0；7 个节标题齐全；四问速答 4 行非空；含 0001 与 0002；不写文件",
            "; ".join(problems) if problems else tail(out, 8),
        )
    )

    # 8c. chat 未配置：清掉 SYLLAB_API_* 后 exit 2 且输出含「未配置」，不进 REPL
    proc = run(
        [python, "-m", "syllab", "chat", "examples/c51-course"],
        stdin_text="",
        env_overrides={name: None for name in CHAT_ENV},
    )
    out = proc.stdout + proc.stderr
    configured = "未配置" in out
    steps.append(
        Step(
            "chat 未配置 exit 2",
            "清掉 SYLLAB_API_* 后 syllab chat examples/c51-course",
            proc.returncode,
            proc.returncode == 2 and configured,
            "exit 2，输出含「未配置」与缺的变量名，不进入 REPL",
            tail(out, 4),
        )
    )

    # 9. 在临时目录走一遍 init → check → review → export（不污染仓库）
    with tempfile.TemporaryDirectory(prefix="syllab-verify-") as tmp:
        tmp_path = Path(tmp)
        proc = run([python, "-m", "syllab", "init", "c51", "--path", str(tmp_path)])
        workspace = tmp_path / "c51-course"
        ok = (
            proc.returncode == 0
            and (workspace / "MISSION.md").exists()
            and (workspace / "syllabus.md").exists()
        )
        steps.append(
            Step(
                "init 生成工作区",
                "syllab init c51 --path <tmp>",
                proc.returncode,
                ok,
                "exit 0，生成 MISSION.md / syllabus.md / lessons/",
                tail(proc.stdout + proc.stderr, 3),
            )
        )

        mcp_json = workspace / ".mcp.json"
        mcp_problem = ""
        server: object = None
        try:
            payload = json.loads(mcp_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            mcp_problem = f"读不到合法 JSON：{exc}"
            payload = None
        if isinstance(payload, dict):
            servers = payload.get("mcpServers")
            server = servers.get("syllab") if isinstance(servers, dict) else None
        if server is None and not mcp_problem:
            mcp_problem = "缺 mcpServers.syllab"
        elif isinstance(server, dict) and server.get("args") != ["mcp", "."]:
            mcp_problem = f"args = {server.get('args')!r}"
        steps.append(
            Step(
                "init 生成 .mcp.json",
                "init 后检查 <tmp>/c51-course/.mcp.json",
                proc.returncode,
                not mcp_problem,
                '文件存在，JSON 的 mcpServers.syllab.args == ["mcp", "."]',
                mcp_problem or "ok",
            )
        )

        proc = run([python, "-m", "syllab", "check", str(workspace)])
        out = proc.stdout + proc.stderr
        steps.append(
            Step(
                "init 模板故意留 4 错",
                "syllab check <tmp>/c51-course",
                proc.returncode,
                proc.returncode == 1 and "4 个错误" in out,
                "exit 1，4 个错误（0002 待修示例是故意的）",
                tail(out, 3),
            )
        )

        proc = run([python, "-m", "syllab", "review", str(workspace)])
        review = workspace / "review.md"
        steps.append(
            Step(
                "review 生成 review.md",
                "syllab review <tmp>/c51-course",
                proc.returncode,
                proc.returncode == 0 and review.exists(),
                "exit 0，写出 review.md",
                tail(proc.stdout + proc.stderr, 3),
            )
        )

        proc = run([python, "-m", "syllab", "export", str(workspace)])
        site = workspace / "site"
        lessons = sorted(site.glob("lessons/*.html")) if site.exists() else []
        steps.append(
            Step(
                "export 导出静态站",
                "syllab export <tmp>/c51-course",
                proc.returncode,
                proc.returncode == 0 and (site / "index.html").exists() and len(lessons) >= 3,
                "exit 0，site/index.html 存在，lessons/ 至少 3 页",
                tail(proc.stdout + proc.stderr, 3),
            )
        )

    # 10. import S1：坏文件不中断、RESOURCES 行完整、幂等、--offline、模板
    fixtures_import = ROOT / "tests" / "fixtures" / "import"
    with tempfile.TemporaryDirectory(prefix="syllab-verify-import-") as tmp:
        tmp_path = Path(tmp)
        init_proc = run([python, "-m", "syllab", "init", "c51", "--path", str(tmp_path)])
        workspace = tmp_path / "c51-course"
        template_text = (workspace / "RESOURCES.md").read_text(encoding="utf-8")
        template_ok = (
            init_proc.returncode == 0
            and (workspace / "resources" / "raw" / ".gitkeep").is_file()
            and (workspace / "resources" / "md" / ".gitkeep").is_file()
            and "> schema: 2" in template_text
        )

        inbox = tmp_path / "inbox"
        inbox.mkdir()
        for name in ("scanned.pdf", "slides.pptx", "legacy.doc", "broken.pdf"):
            shutil.copy2(fixtures_import / name, inbox / name)
        proc = run([python, "-m", "syllab", "import", str(inbox), "--workspace", str(workspace)])
        out = proc.stdout + proc.stderr
        resources_text = (workspace / "RESOURCES.md").read_text(encoding="utf-8")
        rows = parse_import_rows(workspace)
        raw_names = sorted(
            p.name for p in (workspace / "resources" / "raw").iterdir() if p.name != ".gitkeep"
        )
        problems: list[str] = []
        if proc.returncode != 1:
            problems.append(f"exit {proc.returncode} != 1")
        if raw_names != ["broken.pdf", "legacy.doc", "scanned.pdf", "slides.pptx"]:
            problems.append(f"raw 原件不对：{raw_names}")
        if "> schema: 2" not in resources_text:
            problems.append("RESOURCES.md 缺 > schema: 2")
        if len(rows) != 4:
            problems.append(f"导入资料行数 {len(rows)} != 4")
        for row in rows:
            if len(row) != 7 or not all(row):
                problems.append(f"行不完整：{row}")
                continue
            if row[4] not in IMPORT_STATUSES:
                problems.append(f"状态词非法：{row[4]}")
            if not re.fullmatch(r"[0-9a-f]{64}", row[6]):
                problems.append(f"SHA-256 非法：{row[6]}")
            if row[4] == "已转换" and not re.search(r"\d", row[3]):
                problems.append(f"工具+版本缺版本号：{row[3]}")
        broken_rows = [r for r in rows if r[2].endswith("/broken.pdf")]
        if not broken_rows or broken_rows[0][4] != "待处理":
            problems.append("broken.pdf 未标待处理")
        slides_rows = [r for r in rows if r[2].endswith("/slides.pptx")]
        if not slides_rows or slides_rows[0][4] != "已转换":
            problems.append("slides.pptx 未转换")
        for row in rows:
            if len(row) == 7 and row[4] == "已转换":
                md = workspace / "resources" / "md" / f"{row[0]}.md"
                if not md.is_file():
                    problems.append(f"已转换但缺 md：{row[0]}")
                    continue
                md_text = md.read_text(encoding="utf-8")
                if not md_text.startswith("<!-- syllab:import "):
                    problems.append(f"md 首行缺溯源注释：{row[0]}")
                if not md_text.strip():
                    problems.append(f"md 为空：{row[0]}")
        steps.append(
            Step(
                "import 坏文件不中断且行完整",
                "syllab import <inbox> --workspace <tmp>/c51-course",
                proc.returncode,
                not problems,
                "exit 1；raw 4 件；RESOURCES 4 行齐全；broken=待处理；已转换项有可读 md",
                "; ".join(problems) if problems else tail(out, 3),
            )
        )

        (inbox / "broken.pdf").unlink()
        proc2 = run([python, "-m", "syllab", "import", str(inbox), "--workspace", str(workspace)])
        out2 = proc2.stdout + proc2.stderr
        rows2 = parse_import_rows(workspace)
        remaining = [r for r in rows2 if len(r) == 7 and not r[2].endswith("/broken.pdf")]
        all_converted = bool(remaining) and all(r[4] == "已转换" for r in remaining)
        expected_exit = 0 if all_converted else 1
        idempotent = (
            proc2.returncode == expected_exit and "跳过" in out2 and len(rows2) == len(rows)
        )
        steps.append(
            Step(
                "import 幂等重跑",
                "去掉 broken.pdf 后再跑 syllab import <inbox> --workspace <tmp>/c51-course",
                proc2.returncode,
                idempotent,
                "行数不增、输出含「跳过」；其余全已转换时 exit 0（缺 OCR/antiword 工具时 exit 1）",
                tail(out2, 3),
            )
        )

        offline_inbox = tmp_path / "offline-inbox"
        offline_inbox.mkdir()
        shutil.copy2(fixtures_import / "plain.md", offline_inbox / "plain.md")
        proc3 = run(
            [
                python,
                "-m",
                "syllab",
                "import",
                str(offline_inbox),
                "--workspace",
                str(workspace),
                "--offline",
            ]
        )
        offline_md = workspace / "resources" / "md" / "plain.md"
        steps.append(
            Step(
                "import --offline 可运行",
                "syllab import <offline-inbox> --workspace <tmp>/c51-course --offline",
                proc3.returncode,
                proc3.returncode == 0 and offline_md.is_file(),
                "exit 0，不调用模型，产出 resources/md/plain.md",
                tail(proc3.stdout + proc3.stderr, 3),
            )
        )

        steps.append(
            Step(
                "init 模板含导入目录与 schema v2",
                "init 后检查 resources/raw、resources/md、RESOURCES.md",
                init_proc.returncode,
                template_ok,
                "resources/raw/.gitkeep、resources/md/.gitkeep 存在，RESOURCES.md 含 > schema: 2",
                "ok" if template_ok else "缺导入目录或 schema 标记",
            )
        )

    # 11. S3 笔记闭环：serve + 落盘 + 汇总 + review + export + 幂等导入
    proc = run([python, "scripts/s3_scenario.py"])
    out = proc.stdout + proc.stderr
    steps.append(
        Step(
            "S3 笔记闭环 8/8",
            "python scripts/s3_scenario.py",
            proc.returncode,
            proc.returncode == 0 and "S3 通过 8/8" in out,
            "exit 0，输出「S3 通过 8/8」",
            tail(out, 8),
        )
    )

    # 12. setup / doctor（P1-3）：体检样例工作区、列工具组、只打印安装计划
    step, _ = check("doctor 体检样例工作区", ["doctor", "examples/c51-course"], 0, ["ok"])
    steps.append(step)
    step, _ = check("setup 列出工具组", ["setup", "--list"], 0, ["core", "ocr", "legacy-doc"])
    steps.append(step)
    step, _ = check("setup 只打印计划", ["setup", "--dry-run", "--group", "core"], 0, ["pip"])
    steps.append(step)

    # 12b. mcp（P3-1）：stdio 喂 initialize + tools/list + tools/call syllab_handoff
    mcp_requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "verify", "version": "0"},
            },
        },
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "syllab_handoff", "arguments": {}},
        },
    ]
    stdin_text = "\n".join(json.dumps(item, ensure_ascii=False) for item in mcp_requests) + "\n"
    proc = run([python, "-m", "syllab", "mcp", "examples/c51-course"], stdin_text=stdin_text)
    mcp_problems: list[str] = []
    responses: list[dict[str, object]] = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            mcp_problems.append(f"stdout 非 JSON 行：{line[:80]}")
            continue
        if not isinstance(parsed, dict) or parsed.get("jsonrpc") != "2.0":
            mcp_problems.append(f"stdout 非 JSON-RPC 对象：{line[:80]}")
            continue
        responses.append(parsed)
    if proc.returncode != 0:
        mcp_problems.append(f"exit {proc.returncode} != 0")
    if len(responses) != 3:
        mcp_problems.append(f"响应行数 {len(responses)} != 3")
    else:
        init_result = responses[0].get("result")
        server_info = init_result.get("serverInfo") if isinstance(init_result, dict) else None
        server_name = server_info.get("name") if isinstance(server_info, dict) else None
        if server_name != "syllab":
            mcp_problems.append(f"serverInfo.name = {server_name!r}")
        tools_result = responses[1].get("result")
        tools = tools_result.get("tools") if isinstance(tools_result, dict) else None
        tool_names = (
            [item.get("name") for item in tools if isinstance(item, dict)]
            if isinstance(tools, list)
            else []
        )
        expected_tools = ["syllab_check", "syllab_status", "syllab_lesson", "syllab_handoff"]
        if tool_names != expected_tools:
            mcp_problems.append(f"tools/list = {tool_names!r}")
        call_result = responses[2].get("result")
        content = call_result.get("content") if isinstance(call_result, dict) else None
        call_text = (
            "".join(str(item.get("text", "")) for item in content if isinstance(item, dict))
            if isinstance(content, list)
            else ""
        )
        if "# 交接包" not in call_text:
            mcp_problems.append("syllab_handoff 文本缺「# 交接包」")
        if isinstance(call_result, dict) and call_result.get("isError") is not False:
            mcp_problems.append("syllab_handoff isError 不是 false")
    steps.append(
        Step(
            "mcp stdio 三连调用",
            "syllab mcp examples/c51-course（initialize + tools/list + tools/call syllab_handoff）",
            proc.returncode,
            not mcp_problems,
            "exit 0；stdout 三行 JSON-RPC；serverInfo.name==syllab；4 个工具；handoff 文本含「# 交接包」",
            "; ".join(mcp_problems) if mcp_problems else tail(proc.stdout, 3),
        )
    )

    # 13. 落地页与演示素材存在
    pages = ROOT / "docs" / "index.html"
    assets = [
        ROOT / "docs" / "assets" / name for name in ("poster.png", "lesson.png", "status.png")
    ]
    missing_assets = [p.name for p in [pages, *assets] if not p.exists()]
    steps.append(
        Step(
            "演示站素材齐全",
            "test -f docs/index.html docs/assets/{poster,lesson,status}.png",
            None,
            not missing_assets,
            "落地页 + 海报 + 两张截图存在",
            "缺失：" + ", ".join(missing_assets) if missing_assets else "ok",
        )
    )

    failed = [s for s in steps if not s.passed]
    REPORT_DIR.mkdir(exist_ok=True)
    payload = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "passed": len(steps) - len(failed),
        "total": len(steps),
        "steps": [asdict(s) for s in steps],
    }
    (REPORT_DIR / "report.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        f"# 验证报告（{payload['generated_at']}）",
        "",
        f"通过 {payload['passed']}/{payload['total']} 项。"
        + ("全部通过。" if not failed else f"失败 {len(failed)} 项。"),
        "",
        "| 步骤 | 命令 | 退出码 | 期望 | 结果 |",
        "|---|---|---|---|---|",
    ]
    for s in steps:
        code = "—" if s.exit_code is None else str(s.exit_code)
        lines.append(
            f"| {s.name} | `{s.command}` | {code} | {s.expected} | {'PASS' if s.passed else 'FAIL'} |"
        )
    if failed:
        lines += ["", "## 失败明细", ""]
        for s in failed:
            lines += [f"### {s.name}", "```text", s.evidence, "```", ""]
    (REPORT_DIR / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"验证 {payload['passed']}/{payload['total']} 通过 → {REPORT_DIR / 'report.md'}")
    for s in steps:
        print(f"{'PASS' if s.passed else 'FAIL'}  {s.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
