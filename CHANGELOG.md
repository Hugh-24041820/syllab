# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的结构，版本号用语义化版本。

## [Unreleased]

### Added

- 工程化：`uv` 环境与锁文件、`ruff`、`pytest-cov`、`pre-commit`、GitHub Actions CI。
- 双 Agent 同步协议：`handoff/PROTOCOL.md`、`scripts/agent_gate.py`、`scripts/log_run.py`。
- 开发工具：`.editorconfig`、VS Code 推荐扩展与设置、`justfile`。

## [0.1.0] - 2026-12-05

### Added

- `syllab init` / `check` / `status` / `export` 四个可运行命令。
- `syllab check` 五条确定性规则：LaTeX 公式残留、笔记面板未挂载、quiz 数量不足、课号不连续、前向引用。
- 3 课课程样例（含一份故意写坏的样例，用于 before/after 演示）。
- GitHub Pages 演示站：<https://hugh-24041820.github.io/syllab/>
- 青空计划初赛 v1 作品页：<https://hackathon.xkosmos.cn/w/57abf8fc-7938-4185-92aa-1aad37d6c1f2>
