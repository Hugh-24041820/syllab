from __future__ import annotations

import re
import shutil
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

app = typer.Typer(
    help="课谱 Syllab — 把 AI 家教变成可检查、可复习的学习工程",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates" / "course"
LESSON_RE = re.compile(r"^(\d{4})-.+\.html$")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _resolve_workspace(path: Path) -> Path:
    """Accept either the course dir or its parent; always return the course dir."""
    path = path.expanduser().resolve()
    if (path / "lessons").is_dir():
        return path
    children = (
        [p for p in path.iterdir() if p.is_dir() and (p / "lessons").is_dir()]
        if path.is_dir()
        else []
    )
    if len(children) == 1:
        return children[0]
    raise typer.BadParameter(f"找不到课程工作区：{path}（需要包含 lessons/ 目录）")


def _lesson_files(workspace: Path) -> list[Path]:
    return sorted((workspace / "lessons").glob("*.html"))


def _lesson_number(path: Path) -> int | None:
    m = LESSON_RE.match(path.name)
    return int(m.group(1)) if m else None


def _record_files(workspace: Path) -> list[Path]:
    return sorted((workspace / "records").glob("*.md"))


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="gb18030", errors="ignore")


def _count_notes(workspace: Path) -> int:
    notes_dir = workspace / "notes"
    total = 0
    if notes_dir.is_dir():
        for p in notes_dir.glob("*.jsonl"):
            total += sum(1 for line in _read(p).splitlines() if line.strip())
    return total


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------


@app.command()
def init(
    course: str = typer.Argument(..., help="课程短名，例如 c51"),
    path: Path = typer.Option(Path("."), "--path", "-p", help="工作区父目录"),
) -> None:
    """建立课程工作区。"""
    target = path.expanduser().resolve() / f"{course}-course"
    if target.exists():
        console.print(f"[red]目录已存在：[/red]{target}")
        raise typer.Exit(2)
    shutil.copytree(TEMPLATE_DIR, target)
    for p in target.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".md", ".html", ".css", ".js", ".json"}:
            text = _read(p)
            p.write_text(text.replace("{{COURSE}}", course), encoding="utf-8")
    console.print(
        Panel(
            f"课程工作区已建立：[bold]{target}[/bold]\n\n"
            f"下一步：\n"
            f"  1. 编辑 MISSION.md，写清为什么学\n"
            f"  2. 编辑 syllabus.md，排课节\n"
            f"  3. 运行 [cyan]syllab check {target.name}[/cyan]",
            title="课谱 · init",
            border_style="cyan",
        )
    )


@app.command()
def plan(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """按依赖顺序列出课节。"""
    ws = _resolve_workspace(workspace)
    syllabus = ws / "syllabus.md"
    if not syllabus.is_file():
        console.print("[red]缺少 syllabus.md[/red]")
        raise typer.Exit(2)
    table = Table(title=f"课节计划 · {ws.name}")
    table.add_column("课号", style="cyan", no_wrap=True)
    table.add_column("主题")
    table.add_column("前置", style="dim")
    for line in _read(syllabus).splitlines():
        m = re.match(r"^\s*[-*]\s*(\d{4})\s+(.+)$", line)
        if not m:
            continue
        number, rest = m.group(1), m.group(2)
        prereq = ""
        if "（前置：" in rest:
            rest, prereq = rest.split("（前置：", 1)
            prereq = prereq.rstrip("）")
        table.add_row(number, rest.strip(), prereq or "—")
    console.print(table)


@app.command()
def check(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """检查课件的教学规范（确定性规则，不调用模型）。"""
    ws = _resolve_workspace(workspace)
    lessons = _lesson_files(ws)
    if not lessons:
        console.print(f"[red]没有找到 lessons/*.html：[/red]{ws}")
        raise typer.Exit(2)

    rows: list[tuple[str, str, str, str]] = []
    errors = 0
    warnings = 0

    for index, path in enumerate(lessons, start=1):
        html = _read(path)
        number = _lesson_number(path)
        current = number if number is not None else index

        if re.search(r"\$[^$\n]{1,200}\$", html):
            rows.append(
                (path.name, "R1 公式残留", "错误", "正文里有 $...$ LaTeX 源码，纯文件打开不会渲染")
            )
            errors += 1

        if "notes-panel.css" not in html or "notes-panel.js" not in html:
            rows.append((path.name, "R2 笔记面板", "错误", "缺少 notes-panel.css / notes-panel.js"))
            errors += 1

        if not re.search(r"class=[\"'][^\"']*\bquiz\b", html):
            rows.append((path.name, "R3 练习", "错误", "没有 .quiz 练习块"))
            errors += 1

        if number is None:
            rows.append((path.name, "R4 课号", "错误", "文件名必须是 NNNN-*.html"))
            errors += 1
        elif number != index:
            rows.append((path.name, "R4 课号", "错误", f"课号不连续，期望 {index:04d}"))
            errors += 1

        for ref in re.findall(r"(?:第\s*|lesson-)(\d{4})", html):
            if int(ref) > current:
                rows.append((path.name, "R5 前向引用", "错误", f"引用了第 {ref} 课，学生还没学到"))
                errors += 1

        if "前置" not in html:
            rows.append((path.name, "前置清单", "提醒", "没有写“前置概念”，学生不知道需要先会什么"))
            warnings += 1

    table = Table(title=f"课谱 · 教学规范检查 · {ws.name}")
    table.add_column("课节", style="cyan", no_wrap=True)
    table.add_column("规则", no_wrap=True)
    table.add_column("级别", no_wrap=True)
    table.add_column("说明")
    for row in rows:
        style = "red" if row[2] == "错误" else "yellow"
        table.add_row(row[0], row[1], f"[{style}]{row[2]}[/{style}]", row[3])

    if rows:
        console.print(table)
    else:
        console.print(
            Panel("全部通过：没有发现规范问题。", title="课谱 · check", border_style="green")
        )

    console.print(f"\n共 {len(lessons)} 课：{errors} 个错误，{warnings} 个提醒。")
    if errors:
        console.print("[red]有错误，先修完再继续。[/red]")
        raise typer.Exit(1)


@app.command()
def status(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """一屏学习台：进度、下一课、最近记录。"""
    ws = _resolve_workspace(workspace)
    lessons = _lesson_files(ws)
    records = _record_files(ws)
    notes = _count_notes(ws)
    recorded = {p.name[:4] for p in records if re.match(r"^\d{4}-", p.name)}
    done = sum(1 for p in lessons if (p.name[:4] in recorded))
    total = len(lessons) or 1
    ratio = int(done / total * 20)
    bar = "█" * ratio + "░" * (20 - ratio)

    next_lesson = "—"
    for p in lessons:
        if p.name[:4] not in recorded:
            next_lesson = p.stem
            break

    recent = "还没有学习记录。"
    if records:
        lines = [
            ln.strip()
            for ln in _read(records[-1]).splitlines()
            if ln.strip() and not ln.startswith("#")
        ]
        recent = "\n".join(lines[:3]) or "（记录为空）"

    body = Text()
    body.append(f"{ws.name}\n\n", style="bold cyan")
    body.append(f"进度  {bar}  {done}/{len(lessons)} 课\n", style="green")
    body.append(f"下一课  {next_lesson}\n", style="bold")
    body.append(f"记录  {len(records)} 份 · 笔记 {notes} 条\n\n", style="dim")
    body.append("最近记录\n", style="bold")
    body.append(recent + "\n", style="dim")
    body.append("\n下一步：syllab check / syllab export", style="cyan")
    console.print(Panel(body, title="课谱 · 今日学习台", border_style="cyan"))


@app.command()
def export(
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
    out: Path = typer.Option(Path("site"), "--out", "-o", help="输出目录"),
) -> None:
    """导出可分享的静态课程站。"""
    ws = _resolve_workspace(workspace)
    lessons = _lesson_files(ws)
    target = (ws / out).resolve() if not out.is_absolute() else out
    if target.exists():
        shutil.rmtree(target)
    (target / "lessons").mkdir(parents=True)
    (target / "assets").mkdir(parents=True)

    for p in lessons:
        shutil.copy2(p, target / "lessons" / p.name)
    assets = ws / "assets"
    if assets.is_dir():
        for p in assets.iterdir():
            if p.is_file():
                shutil.copy2(p, target / "assets" / p.name)

    items = []
    for p in lessons:
        title = p.stem
        m = re.search(r"<title>(.*?)</title>", _read(p), re.S | re.I)
        if m:
            title = re.sub(r"\s+", " ", m.group(1)).strip()
        items.append(f'<li><a href="lessons/{p.name}">{title}</a></li>')

    html = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>课谱 · {ws.name}</title>
<style>
:root {{ color-scheme: dark; }}
body {{ margin:0; font-family:"Segoe UI","Microsoft YaHei",sans-serif; background:#0b1020; color:#e8eefc; }}
main {{ max-width:860px; margin:0 auto; padding:56px 24px 80px; }}
h1 {{ font-size:38px; margin:0 0 8px; }}
p.lead {{ color:#9fb0d0; margin:0 0 32px; }}
ul {{ list-style:none; padding:0; }}
li {{ background:#141b32; border:1px solid #24304f; border-radius:12px; margin:10px 0; }}
a {{ display:block; padding:16px 18px; color:#e8eefc; text-decoration:none; }}
a:hover {{ background:#1a2340; }}
footer {{ color:#6f7f9f; margin-top:40px; font-size:13px; }}
</style>
<main>
<h1>课谱 · {ws.name}</h1>
<p class="lead">一条命令开一门课。把 AI 家教变成可检查、可复习的学习工程。</p>
<ul>{"".join(items)}</ul>
<footer>由 <code>syllab export</code> 生成 · {len(lessons)} 课</footer>
</main></html>"""
    (target / "index.html").write_text(html, encoding="utf-8")
    console.print(
        Panel(
            f"已导出：[bold]{target}[/bold]\n打开 {target / 'index.html'}",
            title="课谱 · export",
            border_style="green",
        )
    )


@app.command()
def lesson(
    number: str = typer.Argument(..., help="课号，例如 0003"),
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
) -> None:
    """输出一课的生成提示词，交给 TRAE / Hermes 生成。"""
    ws = _resolve_workspace(workspace)
    prompt = f"""你在课程工作区 {ws} 中生成第 {number} 课。

先读：
- MISSION.md
- syllabus.md
- reference/glossary.md
- 已存在的 lessons/ 与 records/

要求：
1. 课号 {number}，文件名 {number}-<dash-case>.html。
2. 开头写“前置概念”清单；只引用更低课号的内容。
3. 公式用 HTML 的 <sup>/<sub>，不写 $...$。
4. 至少 1 个 .quiz；引入 ../assets/notes-panel.css 和 notes-panel.js。
5. 结尾给一个可验证的小任务。
6. 不编造来源；引用资料写进 RESOURCES.md。
"""
    console.print(Panel(prompt, title=f"课谱 · lesson {number}", border_style="cyan"))


@app.command()
def notes(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """汇总笔记服务写入的 .notes/*.jsonl。"""
    ws = _resolve_workspace(workspace)
    notes_dir = ws / "notes"
    files = sorted(notes_dir.glob("*.jsonl")) if notes_dir.is_dir() else []
    if not files:
        console.print("还没有笔记。启动笔记服务后，在课程页里标注疑问，会写入 notes/*.jsonl。")
        return
    table = Table(title="课谱 · 笔记")
    table.add_column("文件")
    table.add_column("条数", justify="right")
    for p in files:
        n = sum(1 for line in _read(p).splitlines() if line.strip())
        table.add_row(p.name, str(n))
    console.print(table)


@app.command()
def review(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """生成复习清单（Markdown）。"""
    ws = _resolve_workspace(workspace)
    records = _record_files(ws)
    out = ws / "review.md"
    lines = [f"# 复习清单 · {ws.name}", ""]
    if not records:
        lines.append("还没有学习记录。")
    for p in records:
        lines.append(f"## {p.stem}")
        for ln in _read(p).splitlines():
            if ln.strip() and not ln.startswith("#"):
                lines.append(f"- {ln.strip()}")
        lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    console.print(Panel(f"已生成：[bold]{out}[/bold]", title="课谱 · review", border_style="green"))


if __name__ == "__main__":
    app()
