# 课谱 Syllab

> 一条命令，开一门课。把 AI 家教变成可检查、可复习、可带走的学习工程。

![CI](https://github.com/Hugh-24041820/syllab/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)

课谱是给「用 AI 学工科课程」的大学生做的课程学习工作流引擎。它把一次性的 AI 对话，变成有状态、可检查、可复习的学习工程。

## 它解决什么

- 课程资料散在课件、教材、聊天记录里，AI 讲完就丢。
- 笔记、错题、学习记录无法复用，换一个 AI 就要重新讲。
- 教学材料质量靠人肉判断，公式残留、术语未定义、前向引用没人拦。

## 一条命令

```bash
syllab init c51          # 建立课程工作区
syllab plan c51          # 按依赖顺序排课
syllab check c51         # 检查课件的教学规范
syllab status c51        # 今日学习台
syllab export c51        # 导出可分享的静态课程站
```

## 当前状态

已提交青空计划初赛 **v1**（系统赛道，2026-12-05）。已完成：产品定位、工作区规范、`check` 五条规则、`init` / `check` / `status` / `export` 四个命令、3 课课程样例、海报与效果图、GitHub Pages 演示站。正在做：真实 C51 课程样例、`plan` / `notes` / `review`、60–90 秒演示录屏。

## 快速开始

```bash
uv sync --python 3.11 --extra dev
uv run syllab --help
uv run syllab init c51
uv run syllab check examples/c51-course
```

## 目录

```
src/syllab/                 CLI 源码
src/syllab/templates/course 课程工作区模板
docs/                     产品文档 + GitHub Pages 演示站
docs/assets/              海报、效果图、截图
tests/                    pytest
handoff/                  两个 Agent 的交接单
memory/                   跨会话记忆三件套
```

## 开发

```bash
uv sync --python 3.11 --extra dev
uv run pre-commit install --hook-type pre-commit --hook-type pre-push
just check                 # ruff + pytest
just sync trae "任务名"     # 跑 pytest 并写入 handoff/STATE.md
```

- 两个 Agent 的同步协议：`handoff/PROTOCOL.md`。
- CI：GitHub Actions 跑 ruff + format check + pytest；`main` 必须绿。
- 不要用全局 `python3`（3.14）；统一 `uv run`。

## 链接

- 演示站：<https://hugh-24041820.github.io/syllab/>
- 社区帖：<https://forum.trae.cn/t/topic/609348>
- 青空计划作品页：<https://hackathon.xkosmos.cn/w/57abf8fc-7938-4185-92aa-1aad37d6c1f2>
- 赛事：青空计划 · 系统赛道

## 许可

MIT
