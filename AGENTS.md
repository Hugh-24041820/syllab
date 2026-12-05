# 课序 CourseSeq · 代理入口

本目录是「课序」产品的唯一开发工作区。任何会话开始，先按顺序读完这三份，再动手：

1. `memory/AGENT.md` — 长期规则（目录、写作、Git、验收）
2. `memory/CONTEXT.md` — 当前状态（阶段、已完成、下一步、卡点）
3. `memory/NOTES.md` — 经验与坑（读最近 20 条）

## 产品一句话

课序把「用 AI 学一门课」变成可初始化、可检查、可复习、可带走的学习工程：CLI 管状态，AI 管内容，HTML 管呈现。

## 两个 Agent 的分工

| Agent | 负责 | 不负责 |
|---|---|---|
| TRAE CN | 写代码、跑测试、改 UI、生成页面、提交 | 赛事规则、事实核验、对外文案定稿 |
| Hermes | 产品 spec、规范、素材、代码审查、赛事提交 | 不抢 TRAE 正在改的文件 |

- 交接写 `handoff/to-trae.md` / `handoff/to-hermes.md`，每条带日期、目标、验收标准。
- 同一时间只允许一个 Agent 写 `memory/CONTEXT.md`；写完在文件顶部标时间。
- 聊天记录不算记忆，结论必须落到 `memory/` 或 `docs/`。

## 硬约束

- 不提交 `.env`、密钥、个人信息；作品页不出现手机号/学号/宿舍号。
- 不编造命令输出、测试结果、用户数据；跑不通就写「未验证」。
- 提交前至少跑：`python -m kexu --help`、`python -m pytest`（有测试时）。
- Git：`main` 稳定；功能分支 `trae/<name>`；提交信息 `feat|fix|docs|test|chore: ...`。
- 课程样例用真实材料，脱敏后入库；没有来源的数字不写。
