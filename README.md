# 课谱 Syllab

> 一条命令，开一门课。把 AI 家教变成可检查、可复习、可带走的学习工程。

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

v0.1 开发中（2026-12-05）。已完成：产品定位、工作区规范、`check` 规则设计、CLI 骨架。正在做：课程模板、`init` / `check` / `status` / `export` 四个命令、真实 C51 课程样例。

## 快速开始

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows Git Bash
pip install -e ".[dev]"
python -m syllab --help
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

## 链接

- 演示站：<https://hugh-24041820.github.io/syllab/>（发布后）
- 赛事：青空计划 · 系统赛道
- 社区帖：发布后回填

## 许可

MIT
