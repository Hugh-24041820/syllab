#!/usr/bin/env python3
"""Lightweight ownership lock for the two agents sharing this workspace.

Usage:
    uv run python scripts/agent_gate.py start --agent trae --task "v2-core"
    uv run python scripts/agent_gate.py status
    uv run python scripts/agent_gate.py end --agent trae

The lock lives in handoff/OWNER.json (gitignored) and expires after --ttl hours
so a crashed agent cannot block the other one forever.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OWNER = ROOT / "handoff" / "OWNER.json"


def _now() -> datetime:
    return datetime.now().astimezone()


def _load() -> dict | None:
    if not OWNER.exists():
        return None
    try:
        return json.loads(OWNER.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _expired(data: dict) -> bool:
    try:
        return datetime.fromisoformat(data["expires_at"]) <= _now()
    except (KeyError, ValueError):
        return True


def start(agent: str, task: str, ttl_hours: float) -> int:
    current = _load()
    if current and not _expired(current) and current.get("agent") != agent:
        print(
            f"[blocked] {current.get('agent')} 正在工作：{current.get('task', '-')}，"
            f"到 {current.get('expires_at')} 过期。先等对方收工，或确认它已崩溃后删 handoff/OWNER.json。"
        )
        return 1
    now = _now()
    data = {
        "agent": agent,
        "task": task,
        "since": now.isoformat(timespec="seconds"),
        "expires_at": (now + timedelta(hours=ttl_hours)).isoformat(timespec="seconds"),
        "pid": os.getpid(),
    }
    OWNER.parent.mkdir(parents=True, exist_ok=True)
    OWNER.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[ok] {agent} 持有工作区锁：{task}（{ttl_hours:g} 小时后过期）")
    return 0


def end(agent: str) -> int:
    current = _load()
    if not current:
        print("[ok] 没有锁")
        return 0
    if current.get("agent") != agent:
        print(f"[warn] 锁属于 {current.get('agent')}，不是 {agent}；未释放")
        return 1
    OWNER.unlink()
    print(f"[ok] {agent} 已释放工作区锁")
    return 0


def status() -> int:
    current = _load()
    if not current:
        print("[free] 工作区没有锁")
        return 0
    state = "expired" if _expired(current) else "active"
    print(
        f"[{state}] {current.get('agent')}：{current.get('task', '-')}，"
        f"开始 {current.get('since')}，到 {current.get('expires_at')} 过期"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Two-agent workspace ownership lock")
    sub = parser.add_subparsers(dest="command", required=True)

    p_start = sub.add_parser("start")
    p_start.add_argument("--agent", required=True)
    p_start.add_argument("--task", default="")
    p_start.add_argument("--ttl", type=float, default=4.0, help="小时，默认 4")

    p_end = sub.add_parser("end")
    p_end.add_argument("--agent", required=True)

    sub.add_parser("status")

    args = parser.parse_args()
    if args.command == "start":
        return start(args.agent, args.task, args.ttl)
    if args.command == "end":
        return end(args.agent)
    return status()


if __name__ == "__main__":
    raise SystemExit(main())
