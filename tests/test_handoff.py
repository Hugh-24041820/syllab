"""`syllab handoff` 交接包测试（P2-2，规格 docs/handoff.md）。"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from syllab.cli import app
from syllab.handoff import build_handoff, handoff_summary

runner = CliRunner()
SECTION_TITLES = [
    "## 1. 四问速答",
    "## 2. 使命（MISSION.md）",
    "## 3. 课程进度",
    "## 4. 卡点与未解决笔记",
    "## 5. 下一步",
    "## 6. 教学口径与约束",
    "## 7. 术语表（已学范围）",
]


def make_course(tmp_path: Path, name: str = "c51-course") -> Path:
    ws = tmp_path / name
    (ws / "lessons").mkdir(parents=True)
    return ws


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_syllabus(ws: Path, rows: list[tuple[str, str, str]]) -> None:
    lines = ["# 课节计划 · 测试", "", "| 课号 | 主题 | 前置 | 学完证据 |", "|---|---|---|---|"]
    lines += [f"| {number} | {title} | {prereq} | 证据 |" for number, title, prereq in rows]
    write(ws / "syllabus.md", "\n".join(lines) + "\n")


def write_record(ws: Path, name: str, body: str) -> None:
    write(ws / "records" / name, body)


def write_mission(ws: Path, body: str) -> None:
    write(ws / "MISSION.md", f"# MISSION · 测试\n\n{body}")


def write_glossary(ws: Path, lines: list[str]) -> None:
    header = [
        "# 术语表 · 测试",
        "",
        "| 术语 | 英文/缩写 | 一句话解释 | 首次出现 |",
        "|---|---|---|---|",
    ]
    write(ws / "reference" / "glossary.md", "\n".join([*header, *lines]) + "\n")


def make_rich_course(tmp_path: Path) -> Path:
    ws = make_course(tmp_path)
    write_mission(
        ws,
        "## 为什么学\n\n把机制讲清楚。\n\n## 不做什么\n\n不覆盖 RTOS 或原理图布线。\n",
    )
    write_syllabus(
        ws,
        [
            ("0001", "定时器中断与 LED 跑马灯", "无"),
            ("0002", "六位数码管动态扫描", "0001 的 10 ms 节拍"),
            ("0003", "串口方式 1 与帧格式", "0001 的定时器基础"),
        ],
    )
    write_record(
        ws,
        "0001-开课.md",
        "# 0001 开课\n\n- 日期：2026-12-05\n"
        "- 卡点：TMOD 高 4 位与低 4 位排布\n- 下一步：做 0002 的消隐实验\n",
    )
    write(
        ws / ".notes" / "0002.jsonl",
        json.dumps(
            {
                "lesson": "0002",
                "ts": "2026-12-18T13:00:00.000Z",
                "quote": "P0 上拉",
                "note": "为什么位码要反相",
            },
            ensure_ascii=False,
        )
        + "\n",
    )
    write_glossary(
        ws,
        [
            "| 机器周期 | machine cycle | 12 个振荡周期 | 0001 |",
            "| 段码 | segment code | 显示数字的字节 | 0002 |",
        ],
    )
    return ws


def section(text: str, title: str, next_title: str | None) -> str:
    body = text.split(title, 1)[1]
    if next_title is not None:
        body = body.split(next_title, 1)[0]
    return body


def test_handoff_has_seven_sections_and_quick_answers(tmp_path: Path) -> None:
    ws = make_rich_course(tmp_path)

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    out = result.output
    assert "# 交接包 · c51-course" in out
    assert "｜ schema: 1 ｜ 由 `syllab handoff` 生成" in out
    for title in SECTION_TITLES:
        assert title in out
    positions = [out.index(title) for title in SECTION_TITLES]
    assert positions == sorted(positions)
    quick = section(out, SECTION_TITLES[0], SECTION_TITLES[1])
    quick_lines = [line for line in quick.splitlines() if line.startswith("- ")]
    assert len(quick_lines) == 4
    assert all(line.split("：", 1)[1].strip() for line in quick_lines)
    assert "- 学到哪：已完成 1/3 课，最近记录：0001 定时器中断与 LED 跑马灯" in quick
    assert "- 卡在什么概念：TMOD 高 4 位与低 4 位排布" in quick
    assert "- 下一课：0002 六位数码管动态扫描（前置：0001）" in quick
    assert "- 教学口径：术语以 glossary.md 为准；先概念后公式、不编造来源/数据；" in quick


@pytest.mark.parametrize("notes_dir", [".notes", "notes"])
def test_handoff_progress_statuses(tmp_path: Path, notes_dir: str) -> None:
    ws = make_rich_course(tmp_path)
    if notes_dir == "notes":
        shutil.move(str(ws / ".notes"), str(ws / "notes"))

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    progress = section(result.output, SECTION_TITLES[2], SECTION_TITLES[3])
    assert "- [x] 0001 定时器中断与 LED 跑马灯（记录：0001-开课.md）" in progress
    assert "- [~] 0002 六位数码管动态扫描" in progress
    assert "- [ ] 0003 串口方式 1 与帧格式" in progress
    assert "共 3 课：1 已完成 · 1 在学 · 1 未开始" in progress
    assert "最近记录：0001-开课.md（2026-12-05）" in progress


def test_handoff_next_lesson_and_prerequisites(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    write_syllabus(ws, [("0002", "进阶课", "0001"), ("0001", "基础课", "无")])

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])
    assert result.exit_code == 0, result.output
    assert "- 下一课：0002 进阶课（先补前置：0001）" in result.output

    write_record(ws, "0001-基础.md", "- 日期：2026-12-05\n")
    write_record(ws, "0002-进阶.md", "- 日期：2026-12-06\n")
    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])
    assert result.exit_code == 0, result.output
    next_section = section(result.output, SECTION_TITLES[4], SECTION_TITLES[5])
    assert "- 已列课节全部完成。" in next_section
    assert "- 下一课：已列课节全部完成" in result.output
    assert "共 2 课：2 已完成 · 0 在学 · 0 未开始" in result.output


def test_handoff_cards_latest_three_and_truncated(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    write_syllabus(ws, [("0001", "基础课", "无")])
    long_card = "卡" * 130
    write_record(ws, "0001-a.md", "- 卡点：最旧卡点\n")
    write_record(ws, "0002-b.md", f"- 卡点：{long_card}\n")
    write_record(ws, "0003-c.md", "- 卡点：第三卡点\n")
    write_record(ws, "0004-d.md", "- 卡点：最新卡点\n")

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    out = result.output
    cards = section(out, "### 卡点", "### 未解决笔记")
    card_lines = [line for line in cards.splitlines() if line.startswith("- ")]
    assert len(card_lines) == 3
    assert "最旧卡点" not in out
    assert f"- {'卡' * 120}…（来自 0002-b.md）" in cards
    assert "- 第三卡点（来自 0003-c.md）" in cards
    assert "- 最新卡点（来自 0004-d.md）" in cards
    assert "- 卡在什么概念：最新卡点" in out
    assert cards.index("最新卡点") < cards.index("第三卡点") < cards.index("卡" * 120)


def test_handoff_next_steps_latest_two_and_truncated(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    write_syllabus(ws, [("0001", "基础课", "无")])
    write_record(ws, "0001-a.md", "- 下一步：最旧步骤\n")
    write_record(ws, "0002-b.md", "- 下一步：第二步骤\n")
    write_record(ws, "0003-c.md", f"- 下一步：{'做' * 130}\n")
    write_record(ws, "0004-d.md", "- 下一步：最新步骤\n")

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    next_section = section(result.output, SECTION_TITLES[4], SECTION_TITLES[5])
    assert "最旧步骤" not in next_section
    assert "第二步骤" not in next_section
    assert f"- {'做' * 120}…（来自 0003-c.md）" in next_section
    assert "- 最新步骤（来自 0004-d.md）" in next_section
    assert next_section.index("最新步骤") < next_section.index("做" * 120)


def test_handoff_notes_sorted_limited_and_truncated(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    rows = [
        {"lesson": "0001", "ts": "2026-12-18T13:09:00.000Z", "quote": "引" * 40, "note": "记" * 80},
        {"lesson": "0001", "ts": "2026-12-18T13:08:00.000Z", "quote": "", "note": "只有正文"},
    ]
    rows += [
        {
            "lesson": "0001",
            "ts": f"2026-12-18T13:0{7 - i}:00.000Z",
            "quote": f"引{i}",
            "note": f"记{i}",
        }
        for i in range(6)
    ]
    rows += [
        {"lesson": "0001", "ts": "2026-12-18T13:00:30.000Z", "quote": "旧", "note": "最早被截掉"},
        {"lesson": "0001", "ts": "2026-12-18T13:00:00.000Z", "quote": "旧2", "note": "最早被截掉2"},
    ]
    write(
        ws / ".notes" / "0001.jsonl",
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
    )

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    notes = section(result.output, "### 未解决笔记", SECTION_TITLES[4])
    note_lines = [line for line in notes.splitlines() if line.startswith("- [")]
    assert len(note_lines) == 8
    assert f"- [0001] “{'引' * 30}…” → {'记' * 60}…" in notes
    assert "- [0001] → 只有正文" in notes
    assert "最早被截掉" not in result.output
    assert notes.index("“") < notes.index("只有正文")


def test_handoff_notes_sort_by_lesson_then_ts_desc(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    rows = [
        {"lesson": "0001", "ts": "2026-12-18T12:00:00.000Z", "quote": "", "note": "课1晚"},
        {"lesson": "0002", "ts": "2026-12-18T11:00:00.000Z", "quote": "", "note": "课2早"},
        {"lesson": "0002", "ts": "2026-12-18T12:00:00.000Z", "quote": "", "note": "课2晚"},
    ]
    write(
        ws / ".notes" / "0002.jsonl",
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
    )

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    notes = section(result.output, "### 未解决笔记", SECTION_TITLES[4])
    assert notes.index("课2晚") < notes.index("课2早") < notes.index("课1晚")


def test_handoff_empty_workspace_placeholders(tmp_path: Path) -> None:
    ws = make_course(tmp_path)

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    out = result.output
    assert "（缺 MISSION.md）" in out
    assert "（缺 syllabus.md）" in out
    assert "- 学到哪：syllabus.md 里还没有课节" in out
    assert "- 卡在什么概念：暂无卡点记录" in out
    assert "- 下一课：syllabus.md 里还没有课节" in out
    progress = section(out, SECTION_TITLES[2], SECTION_TITLES[3])
    assert "（缺 syllabus.md）" in progress
    sec7 = section(out, SECTION_TITLES[6], None)
    assert "- 暂无。" in sec7


def test_handoff_stdout_does_not_write_file(tmp_path: Path) -> None:
    ws = make_rich_course(tmp_path)
    before = sorted(path.relative_to(ws).as_posix() for path in ws.rglob("*"))

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    assert not (ws / "handoff.md").exists()
    after = sorted(path.relative_to(ws).as_posix() for path in ws.rglob("*"))
    assert before == after


def test_handoff_default_writes_file_and_json_fields(tmp_path: Path) -> None:
    ws = make_rich_course(tmp_path)

    result = runner.invoke(app, ["handoff", str(ws), "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    text = (ws / "handoff.md").read_text(encoding="utf-8")
    assert list(payload) == ["path", "schema", "chars", "lessons_total", "done", "next", "notes"]
    assert payload["path"] == "handoff.md"
    assert payload["schema"] == 1
    assert payload["chars"] == len(text)
    assert payload["lessons_total"] == 3
    assert payload["done"] == 1
    assert payload["next"] == "0002"
    assert payload["notes"] == 1
    assert build_handoff(ws) is not None

    human = runner.invoke(app, ["handoff", str(ws)])
    assert human.exit_code == 0, human.output
    assert "handoff.md" in human.output
    assert f"（{len(text)} 字）" in human.output


def test_handoff_custom_out_and_stdout_json(tmp_path: Path) -> None:
    ws = make_rich_course(tmp_path)

    result = runner.invoke(app, ["handoff", str(ws), "--out", "custom.md", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["path"] == "custom.md"
    assert (ws / "custom.md").is_file()
    assert not (ws / "handoff.md").exists()

    stdout_json = runner.invoke(app, ["handoff", str(ws), "--stdout", "--json"])
    assert stdout_json.exit_code == 0, stdout_json.output
    assert json.loads(stdout_json.output)["path"] == "handoff.md"
    assert not (ws / "handoff.md").exists()


def test_handoff_rerun_differs_only_in_generated_time(tmp_path: Path) -> None:
    ws = make_rich_course(tmp_path)

    first = runner.invoke(app, ["handoff", str(ws)])
    assert first.exit_code == 0, first.output
    text_a = (ws / "handoff.md").read_text(encoding="utf-8")
    second = runner.invoke(app, ["handoff", str(ws)])
    assert second.exit_code == 0, second.output
    text_b = (ws / "handoff.md").read_text(encoding="utf-8")

    def normalize(text: str) -> str:
        return re.sub(r"^> 生成时间：.*$", "> 生成时间：<TS>", text, flags=re.M)

    assert normalize(text_a) == normalize(text_b)
    assert re.search(
        r"^> 生成时间：\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2} ｜ schema: 1",
        text_a,
        re.M,
    )
    summary = handoff_summary(ws)
    assert summary["chars"] == len(build_handoff(ws))


def test_import_skips_handoff_md(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    handoff_result = runner.invoke(app, ["handoff", str(ws)])
    assert handoff_result.exit_code == 0, handoff_result.output
    assert (ws / "handoff.md").is_file()
    fixture = Path(__file__).parent / "fixtures" / "import" / "plain.md"
    shutil.copy2(fixture, ws / "plain.md")

    result = runner.invoke(app, ["import", str(ws), "--workspace", str(ws), "--offline", "--json"])

    assert result.exit_code == 0, result.output
    resources = (ws / "RESOURCES.md").read_text(encoding="utf-8")
    assert "plain.md" in resources
    assert "handoff.md" not in resources
    raw_names = sorted(
        path.name for path in (ws / "resources" / "raw").iterdir() if path.name != ".gitkeep"
    )
    assert raw_names == ["plain.md"]


def test_handoff_invalid_workspace_exits_2(tmp_path: Path) -> None:
    result = runner.invoke(app, ["handoff", str(tmp_path / "missing"), "--stdout"])

    assert result.exit_code == 2, result.output
    assert "找不到课程工作区" in result.output


def test_handoff_corrupt_notes_exits_2(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    write(ws / ".notes" / "0001.jsonl", "not-json\n")

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 2, result.output
    assert "笔记 JSON 格式错误" in result.output


def test_handoff_mission_body_boundary_and_truncation(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    long_body = "正" * 700
    boundary = "界" * 230
    write(
        ws / "MISSION.md",
        "# MISSION · 测试\n\n\n## 为什么学\n\n"
        f"{long_body}\n\n\n## 不做什么\n\n{boundary}\n\n## 学完的证据\n\n- 证据\n",
    )
    write_syllabus(ws, [("0001", "基础课", "无")])
    write_record(ws, "0001-开课.md", "- 日期：2026-12-05\n- 卡点：x\n")

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    out = result.output
    mission_section = section(out, SECTION_TITLES[1], SECTION_TITLES[2])
    assert "# MISSION · 测试" not in mission_section
    assert "## 为什么学" in mission_section
    prefix = "## 为什么学\n\n"
    assert f"{prefix}{'正' * (600 - len(prefix))}…" in mission_section
    assert "\n\n\n" not in mission_section.strip()
    rules = section(out, SECTION_TITLES[5], SECTION_TITLES[6])
    assert f"- 本课程边界：{'界' * 200}…" in rules


def test_handoff_glossary_only_up_to_highest_completed_lesson(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    write_syllabus(
        ws, [("0001", "基础课", "无"), ("0002", "进阶课", "0001"), ("0003", "高阶课", "0002")]
    )
    write_glossary(
        ws,
        [
            "| 机器周期 | machine cycle | 12 个振荡周期 | 0001 |",
            "| 段码 | segment code | 显示数字的字节 | 0002 |",
            "| UART | UART | 异步串口 | 0003 |",
        ],
    )

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])
    assert result.exit_code == 0, result.output
    assert "- 暂无。" in section(result.output, SECTION_TITLES[6], None)

    write_record(ws, "0001-基础.md", "- 日期：2026-12-05\n")
    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])
    assert result.exit_code == 0, result.output
    terms = section(result.output, SECTION_TITLES[6], None)
    assert "- 机器周期：12 个振荡周期" in terms
    assert "machine cycle" not in terms
    assert "段码" not in terms

    write_record(ws, "0003-高阶.md", "- 日期：2026-12-07\n")
    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])
    assert result.exit_code == 0, result.output
    terms = section(result.output, SECTION_TITLES[6], None)
    assert "- 机器周期：12 个振荡周期" in terms
    assert "- 段码：显示数字的字节" in terms
    assert "- UART：异步串口" in terms


def test_handoff_glossary_limited_to_20_terms(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    write_syllabus(ws, [("0001", "基础课", "无")])
    write_record(ws, "0001-基础.md", "- 日期：2026-12-05\n")
    rows = [f"| 术语{i:02d} | t{i} | 解释{i} | 0001 |" for i in range(25)]
    write_glossary(ws, rows)

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    terms = section(result.output, SECTION_TITLES[6], None)
    lines = [line for line in terms.splitlines() if line.startswith("- ")]
    assert len(lines) == 20
    assert "- 术语00：解释0" in lines
    assert "- 术语19：解释19" in lines
    assert "- 术语20：解释20" not in lines


def test_handoff_full_document_limit_and_trim_order(tmp_path: Path) -> None:
    ws = make_course(tmp_path)
    write_syllabus(ws, [("0001", "基础课", "无")])
    write_record(ws, "0001-开课.md", "- 日期：2026-12-05\n- 卡点：基础卡点\n")
    mission_text = "使" * 500
    write_mission(ws, f"## 为什么学\n\n{mission_text}\n")
    write_glossary(
        ws,
        [f"| 术语{i:02d} | t{i} | {'解' * 200} | 0001 |" for i in range(20)],
    )

    result = runner.invoke(app, ["handoff", "--stdout", str(ws)])

    assert result.exit_code == 0, result.output
    out = result.output
    assert len(out) <= 4000
    assert mission_text in out
    for title in ("## 1.", "## 3.", "## 5.", "## 6."):
        assert title in out
    terms = section(out, SECTION_TITLES[6], None)
    assert "术语19" not in terms
