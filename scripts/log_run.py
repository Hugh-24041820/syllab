#!/usr/bin/env python3
"""Run a command, tee its output, and append a verification entry to handoff/ledger.jsonl.

Usage:
    uv run python scripts/log_run.py --agent hermes --task "env setup" -- pytest -q

The entry records: timestamp, agent, task, command, exit code, git branch/commit,
dirty-file count, parsed pytest counts/coverage, and the last 4000 chars of output.
It also regenerates handoff/STATE.md, the one file both agents should read first.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "handoff"
LEDGER = HANDOFF / "ledger.jsonl"
STATE = HANDOFF / "STATE.md"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _git(*args: str) -> str:
    try:
        out = subprocess.run(
            ["git", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return out.stdout.strip() if out.returncode == 0 else ""
    except OSError:
        return ""


def _dirty_count() -> int:
    status = _git("status", "--porcelain")
    return len([line for line in status.splitlines() if line.strip()])


def _parse_summary(text: str) -> dict[str, int | None]:
    clean = ANSI_RE.sub("", text)
    summary: dict[str, int | None] = {}
    for key in ("passed", "failed", "error", "errors", "skipped"):
        match = re.search(rf"(\d+) {key}\b", clean)
        if match:
            summary["error" if key == "errors" else key] = int(match.group(1))
    match = re.search(r"TOTAL\s+\d+\s+\d+\s+(\d+)%", clean)
    summary["coverage"] = int(match.group(1)) if match else None
    return summary


def _append(entry: dict) -> None:
    HANDOFF.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _write_state(entries: list[dict]) -> None:
    lines = [
        "# 最近验证记录（自动生成，勿手改）",
        "",
        "> 由 `scripts/log_run.py` 生成；每次运行测试/检查后自动更新。",
        "> 两个 Agent 开新会话先读本文件，再读 `memory/CONTEXT.md`。",
        "",
        "| 时间 | Agent | 命令 | 结果 | 测试 | 提交 |",
        "|---|---|---|---|---|---|",
    ]
    for entry in entries[-12:][::-1]:
        summary = entry.get("summary") or {}
        bits: list[str] = []
        if summary.get("passed") is not None:
            bits.append(f"{summary['passed']} passed")
        if summary.get("failed"):
            bits.append(f"{summary['failed']} failed")
        if summary.get("error"):
            bits.append(f"{summary['error']} error")
        if summary.get("coverage") is not None:
            bits.append(f"cov {summary['coverage']}%")
        test_text = ", ".join(bits) or "-"
        status = "PASS" if entry.get("exit_code") == 0 else "FAIL"
        command = (entry.get("command") or "").replace("|", "\\|")
        commit = entry.get("git", {}).get("commit", "")
        lines.append(
            f"| {entry.get('ts', '')} | {entry.get('agent', '')} | `{command}` | "
            f"{status} {entry.get('exit_code')} | {test_text} | `{commit}` |"
        )
    lines += ["", "## 最新一条输出（截断）", ""]
    if entries:
        latest = entries[-1]
        lines += [
            f"- 时间：{latest.get('ts', '')}",
            f"- Agent：{latest.get('agent', '')}",
            f"- 任务：{latest.get('task') or '-'}",
            f"- 命令：`{latest.get('command', '')}`",
            f"- 退出码：{latest.get('exit_code')}",
            "",
            "```text",
            (latest.get("output_tail") or "").strip(),
            "```",
        ]
    HANDOFF.mkdir(parents=True, exist_ok=True)
    STATE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a command and log it to handoff/ledger.jsonl")
    parser.add_argument("--agent", default=os.environ.get("AGENT_NAME", "unknown"))
    parser.add_argument("--task", default="")
    parser.add_argument("cmd", nargs=argparse.REMAINDER)
    args = parser.parse_args()

    command = args.cmd
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("缺少要运行的命令，例如：... -- pytest -q")

    started = time.time()
    process = subprocess.Popen(
        command,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    chunks: list[str] = []
    assert process.stdout is not None
    for line in process.stdout:
        print(line, end="")
        chunks.append(line)
    exit_code = process.wait()
    duration = round(time.time() - started, 2)
    output = ANSI_RE.sub("", "".join(chunks))

    entry = {
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
        "agent": args.agent,
        "task": args.task,
        "command": " ".join(command),
        "cwd": str(ROOT),
        "exit_code": exit_code,
        "duration_s": duration,
        "git": {
            "branch": _git("branch", "--show-current"),
            "commit": _git("rev-parse", "--short", "HEAD"),
            "dirty": _dirty_count(),
        },
        "summary": _parse_summary(output),
        "output_tail": output[-4000:],
    }
    _append(entry)

    entries: list[dict] = []
    if LEDGER.exists():
        for line in LEDGER.read_text(encoding="utf-8").splitlines():
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    _write_state(entries)
    print(f"\n[log_run] exit={exit_code} -> {LEDGER.relative_to(ROOT)}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
