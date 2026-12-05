# 当前状态（memory/CONTEXT.md）

> 覆盖式：状态变就整段重写；≤60 行。最后更新：2026-12-05 23:15（北京时间）。

## 阶段

初赛已提交 v1（**系统赛道**）。初赛截止 12-06 23:59；当前目标：明天补真实 C51 课程样例、60–90 秒录屏和 README，改帖后回系统重新提交 v2。

## 名称与链接

- 产品：**课谱 · Syllab**；命令 `syllab`；Python 包 `syllab`。
- 本地：`tasks/03-作品开发/课谱/`
- GitHub：<https://github.com/Hugh-24041820/syllab>
- Pages：<https://hugh-24041820.github.io/syllab/>
- 社区帖：<https://forum.trae.cn/t/topic/609348>
- 作品页：<https://hackathon.xkosmos.cn/w/57abf8fc-7938-4185-92aa-1aad37d6c1f2>
- 作品 ID：`57abf8fc-7938-4185-92aa-1aad37d6c1f2`

## 已决策

- 赛道：系统赛道（提交前从学习赛道切换；系统页面允许在截止前更换）。
- 形态：CLI 内核 + HTML 产物 + 单屏 TUI + Agent 适配；不做桌面应用、不做纯 Web。
- v0.1：`init` / `check` / `status` / `export` 可运行；`plan` / `lesson` / `notes` / `review` 先占位，不接 LLM API。

## 已完成

- v0.1 CLI：6 个测试通过；`check` 对坏样例报 4 条错误。
- 新品牌海报、终端效果图、学习页截图、学习台效果图（`docs/assets/`）。
- 初赛帖 v1 已发布并审核通过；赛事系统“提交并提取”成功，生成 v1 作品页。
- GitHub Pages 站点上线，二维码已指向新域名。

## 下一步

1. TRAE 按 `handoff/to-trae.md` 补 `plan` / `notes` / `review` 和真实 C51 课程样例。
2. 12-06 录 60–90 秒 demo，补 README 快速开始与命令示例。
3. 改帖后回赛事系统“重新提交作品”，验证 v2 解析。

## 卡点

- 单人开发，12-06 前只能保核心命令；不要接 LLM API、不要做全屏 TUI。
- 系统赛道评委可能把“学习工具”看成应用层作品；路演用官方描述回答：命令行工具 + 开发提效。
