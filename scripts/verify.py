"""课谱 · 一条命令留验证证据。

用法：`uv run python scripts/verify.py`（或 `just verify`）。
把每条断言的命令、退出码、期望行为、实际输出摘要写进 `verify-report/`（不入库）。
任何一条不符合预期，脚本以退出码 1 结束。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "verify-report"
COMMANDS = ["init", "plan", "check", "status", "export", "lesson", "notes", "review"]


@dataclass
class Step:
    name: str
    command: str
    exit_code: int | None
    passed: bool
    expected: str
    evidence: str


def run(
    args: list[str], cwd: Path = ROOT, stdin_text: str | None = None
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", COLUMNS="100")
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
    step, out = check("help 列出 8 个命令", ["--help"], 0, COMMANDS)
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

    # 10. 落地页与演示素材存在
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
