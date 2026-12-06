from __future__ import annotations

import json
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


def _plan_lessons(workspace: Path) -> list[dict[str, object]]:
    syllabus = workspace / "syllabus.md"
    if not syllabus.is_file():
        console.print(f"[red]缺少 syllabus.md：[/red]{syllabus}")
        raise typer.Exit(2)

    lessons: list[dict[str, object]] = []
    for line in _read(syllabus).splitlines():
        stripped = line.strip()
        # 兼容 syllabus.md 的表格写法：| 0001 | 主题 | 前置 | 学完证据 |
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
        prerequisites: list[str] = []
        if prerequisite_match:
            title = rest[: prerequisite_match.start()].strip()
            prerequisites = re.findall(r"\d{4}", prerequisite_match.group(1))
        else:
            title = rest.strip()
        lessons.append({"number": number, "title": title, "prerequisites": prerequisites})
    return lessons


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="gb18030", errors="ignore")


def _note_files(workspace: Path) -> list[Path]:
    notes_dir = workspace / ".notes"
    if not notes_dir.is_dir():
        notes_dir = workspace / "notes"
    return sorted(notes_dir.glob("*.jsonl")) if notes_dir.is_dir() else []


def _count_notes(workspace: Path) -> int:
    return sum(
        1 for path in _note_files(workspace) for line in _read(path).splitlines() if line.strip()
    )


def _glossary_terms(workspace: Path, number: str) -> list[str]:
    glossary = workspace / "reference" / "glossary.md"
    if not glossary.is_file():
        console.print(f"[red]缺少术语表：[/red]{glossary}")
        raise typer.Exit(2)

    terms: list[str] = []
    first_seen_index: int | None = None
    explanation_index: int | None = None
    for line in _read(glossary).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if "首次出现" in cells:
            first_seen_index = cells.index("首次出现")
            explanation_index = cells.index("一句话解释") if "一句话解释" in cells else None
            continue
        if first_seen_index is None or len(cells) <= first_seen_index:
            continue
        first_seen = cells[first_seen_index]
        if not re.fullmatch(r"\d{4}", first_seen) or int(first_seen) > int(number):
            continue
        term = cells[1] if len(cells) > 1 else first_seen
        explanation = (
            cells[explanation_index]
            if explanation_index is not None and len(cells) > explanation_index
            else ""
        )
        terms.append(f"{term}：{explanation}" if explanation else term)
    return terms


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
def plan(
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
    json_output: bool = typer.Option(False, "--json", help="输出 JSON"),
) -> None:
    """按依赖顺序列出课节。"""
    ws = _resolve_workspace(workspace)
    lessons = _plan_lessons(ws)
    if not lessons:
        console.print("[red]syllabus.md 中没有找到课节。[/red]")
        raise typer.Exit(2)
    if json_output:
        console.print_json(json.dumps({"course": ws.name, "lessons": lessons}, ensure_ascii=False))
        return

    table = Table(title=f"课节计划 · {ws.name}")
    table.add_column("课号", style="cyan", no_wrap=True)
    table.add_column("主题")
    table.add_column("前置", style="dim")
    for item in lessons:
        prerequisites = item["prerequisites"]
        assert isinstance(prerequisites, list)
        table.add_row(
            str(item["number"]),
            str(item["title"]),
            "、".join(prerequisites) if prerequisites else "—",
        )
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
    """输出一课的生成提示词，不写入任何文件。"""
    if not re.fullmatch(r"\d{4}", number):
        console.print("[red]课号必须是 4 位数字，例如 0002。[/red]")
        raise typer.Exit(2)
    ws = _resolve_workspace(workspace)
    lessons = _plan_lessons(ws)
    selected = next((item for item in lessons if item["number"] == number), None)
    if selected is None:
        console.print(f"[red]syllabus.md 中找不到第 {number} 课。[/red]")
        raise typer.Exit(2)
    terms = _glossary_terms(ws, number)
    prerequisites = selected["prerequisites"]
    assert isinstance(prerequisites, list)
    prerequisite_text = "、".join(prerequisites) if prerequisites else "无"
    terms_text = "\n".join(f"- {term}" for term in terms) or "- 暂无本课之前的术语。"
    prompt = f"""你在课程工作区 {ws} 中生成第 {number} 课。

课程信息：
- 课号：{number}
- 标题：{selected["title"]}
- 前置：{prerequisite_text}
- 术语：
{terms_text}

先读：
- MISSION.md
- syllabus.md
- reference/glossary.md
- 已存在的 lessons/ 与 records/

生成要求：
1. 文件名为 {number}-<dash-case>.html，只生成本课，不修改其他课节。
2. 开头写“前置概念”清单；只引用更低课号的内容。
3. 结论先行，机制讲解用自己的话，并给出一个可验证实验。
4. 公式用 HTML 的 <sup>/<sub>，不写 $...$。
5. 至少 3 个 .quiz，选项字数接近，正确答案位置打散。
6. 引入 ../assets/notes-panel.css 和 ../assets/notes-panel.js。
7. 结尾给“出错时怎么查”和可信来源；不编造来源或实验数据。

验收标准：
- 文件名以 {number}- 开头，页面包含标题、前置概念、术语、机制讲解、实验、quiz、自测与来源。
- 没有前向引用、LaTeX 残留或缺失的笔记面板资源。
- 学生能独立完成实验，并通过 quiz 检验理解。
"""
    console.print(Panel(prompt, title=f"课谱 · lesson {number}", border_style="cyan"))


@app.command()
def notes(
    workspace: Path = typer.Argument(Path("."), help="课程工作区"),
    json_output: bool = typer.Option(False, "--json", help="输出 JSON"),
) -> None:
    """按课号汇总笔记服务写入的 .notes/*.jsonl。"""
    ws = _resolve_workspace(workspace)
    files = _note_files(ws)
    counts: dict[str, int] = {}
    for path in files:
        for line_number, line in enumerate(_read(path).splitlines(), start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                console.print(f"[red]笔记 JSON 格式错误：[/red]{path.name} 第 {line_number} 行")
                raise typer.Exit(2) from exc
            if not isinstance(row, dict):
                console.print(f"[red]笔记 JSON 必须是对象：[/red]{path.name} 第 {line_number} 行")
                raise typer.Exit(2)
            number = next(
                (
                    row[key]
                    for key in ("lesson", "lesson_id", "lesson_number", "number")
                    if key in row
                ),
                None,
            )
            if number is None:
                match = re.match(r"^(\d{4})", path.name)
                number = match.group(1) if match else None
            number = str(number)
            if not re.fullmatch(r"\d{4}", number):
                console.print(f"[red]无法识别笔记课号：[/red]{path.name} 第 {line_number} 行")
                raise typer.Exit(2)
            counts[number] = counts.get(number, 0) + 1

    lessons = [{"number": number, "count": counts[number]} for number in sorted(counts)]
    if json_output:
        console.print_json(
            json.dumps(
                {"course": ws.name, "total": sum(counts.values()), "lessons": lessons},
                ensure_ascii=False,
            )
        )
        return
    if not lessons:
        console.print("还没有笔记。在课程页里标注疑问后，会写入 .notes/*.jsonl。")
        return

    table = Table(title="课谱 · 笔记")
    table.add_column("课号", style="cyan", no_wrap=True)
    table.add_column("笔记条数", justify="right")
    for item in lessons:
        table.add_row(str(item["number"]), str(item["count"]))
    console.print(table)
    console.print(f"共 {sum(counts.values())} 条笔记。")


@app.command()
def review(workspace: Path = typer.Argument(Path("."), help="课程工作区")) -> None:
    """按“学会了 / 卡点 / 下一步”生成复习清单。"""
    ws = _resolve_workspace(workspace)
    records = _record_files(ws)
    sections: dict[str, list[str]] = {"学会了": [], "卡点": [], "下一步": []}
    for path in records:
        for line in _read(path).splitlines():
            match = re.match(r"^\s*(?:[-*]\s*)?(学会了|卡点|下一步)\s*[:：]\s*(.+)$", line)
            if match:
                category, content = match.group(1), match.group(2).strip()
                sections[category].append(f"- {content}（{path.stem}）")

    lines = [f"# 复习清单 · {ws.name}", ""]
    if not records:
        lines.extend(["还没有学习记录。", ""])
    for category, items in sections.items():
        lines.append(f"## {category}")
        lines.extend(items or ["- 暂无。"])
        lines.append("")

    out = ws / "review.md"
    try:
        out.write_text("\n".join(lines), encoding="utf-8")
    except OSError as exc:
        console.print(f"[red]无法写入 review.md：[/red]{out}（{exc}）")
        raise typer.Exit(2) from exc
    console.print(Panel(f"已生成：[bold]{out}[/bold]", title="课谱 · review", border_style="green"))


if __name__ == "__main__":
    app()
