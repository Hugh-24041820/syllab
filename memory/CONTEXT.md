# 当前状态（memory/CONTEXT.md）

> 覆盖式：状态变就整段重写；≤60 行。最后更新：2026-12-06 22:05（北京时间）。

## 阶段

**v2 已发帖**。A/B/C/D 四份交付已合并；23 个测试通过、覆盖率 73%；落地页/海报/README/演示脚本已更新；社区原帖已更新为 v2（460 字、标签 `南航黑客松初赛`、海报 + 4 张效果图）。下一步：回赛事系统“重新提交作品”并验证 v2 解析；**v2 不做演示视频**。

## 名称与链接

- 产品：**课谱 · Syllab**；命令 `syllab`；Python 包 `syllab`；版本 `0.2.0`。
- 本地：`tasks/03-作品开发/课谱/`
- GitHub：<https://github.com/Hugh-24041820/syllab>
- Pages：<https://hugh-24041820.github.io/syllab/>
- 社区帖：<https://forum.trae.cn/t/topic/609348>
- 作品页 v1：<https://hackathon.xkosmos.cn/w/57abf8fc-7938-4185-92aa-1aad37d6c1f2>
- 作品 ID：`57abf8fc-7938-4185-92aa-1aad37d6c1f2`
- 同步协议：`handoff/PROTOCOL.md`；最近验证：`handoff/STATE.md`。

## 已决策

- 赛道：系统赛道；形态：CLI + HTML + 单屏 TUI + Agent 适配。
- v2：真实 C51 三课（T0 跑马灯 / 六位数码管 / 串口帧）+ 8 个命令 + 模板/落地页/海报 + README。
- 海报：丝印版定稿；红绿版保留备选；Logo A（提示符+课页）定稿；视频方案保留，但 **v2 不做视频**。

## 已完成

- v2 CLI：8 个命令全部可运行；`check` 好样例 0 错、坏样例 4 错；23 tests、73%。
- 真实 C51 三课 + `examples/broken-course`；3 张 1920×1080 课节截图。
- 课节模板 v2、落地页 v2、两套海报 HTML + PNG。
- README / CHANGELOG / 演示脚本；CI/pre-commit/uv lock 全绿。
- 集成修复：`plan`/`lesson` 兼容表格式 `syllabus.md`。
- 社区帖 v2：2026-12-06 22:05 更新原帖；标签 `南航黑客松初赛`；媒体 5 个（海报 + 01/02/03/04）；05 因论坛新用户 5 media 限制未上传。

## 下一步

1. 赛事系统：登录后回“我的作品”点“重新提交作品”，确认 v2 解析出 3 课、8 命令、5 media；保留 v1 兜底。
2. 若系统不认新内容：检查帖子链接、标签与图片是否公开；必要时找主办方。
3. 决赛前再考虑视频/路演（如入围）。

## 卡点

- v2 不做演示视频；**赛事系统未重提**（需登录）。
- 05 宣传图未上传：论坛新用户限 5 media（海报+4 已占满）；图仍在仓库/Pages。
- 模板与 `examples/**` 是两套课节样式；笔记面板仅 localStorage；不接 LLM API。
- 距离初赛截止约 2 小时（23:59），以系统重提成功为准。
