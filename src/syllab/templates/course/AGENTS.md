# 课程工作区规则 · {{COURSE}}

本目录是一门的课程学习工作区。任何 AI 会话开始，先读：

1. `MISSION.md` — 为什么学、学完的证据
2. `syllabus.md` — 课节与依赖
3. `reference/glossary.md` — 术语表
4. `records/` — 之前的学习记录

## 生成课节的硬规则

- 课号 `NNNN-<dash-case>.html`，按依赖顺序编号；不按老师讲课顺序编号。
- 每课开头写“前置概念”，只引用更低课号的内容；不写“第 0005 课”这种前向引用。
- 公式用 `<sup>`/`<sub>`/HTML 实体，不写 `$...$`。
- 至少一个 `.quiz`；每个选项字数接近，正确答案位置打散。
- 引入 `../assets/notes-panel.css` 和 `../assets/notes-panel.js`。
- 结尾给一个可验证的小任务，并推荐一个可信来源。

## 记录

- 每学完一课，在 `records/` 写一份 `NNNN-<主题>.md`：学会了什么、卡在哪里、下一步。
- 阅读时的疑问通过笔记面板记录：运行 `syllab serve` 时直接写入 `notes/*.jsonl`（无 `notes/` 时用 `.notes/*.jsonl`）；连不上服务或 `file://` 打开时暂存浏览器 localStorage 队列，可「导出 JSONL」后用 `syllab notes import <文件>` 合并。选中课节里的句子点「记下这句」会带上原文。不要在课节 HTML 里手写笔记。
- 不编造来源、不编造实验数据。
