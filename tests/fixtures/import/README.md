# 导入适配器 fixtures（`tests/fixtures/import/`）

> 对应规格：`docs/import.md` §8。全部为自造测试材料，不含教材原文、个人信息或第三方版权内容。

| 文件 | 内容 | 期望 |
|---|---|---|
| `text-layer.pdf` | 2 页自造文本层 PDF（中英文，pymupdf 内置字体） | `已转换`，md 含两页文本，工具 `pymupdf x.y` |
| `scanned.pdf` | 1 页只有图片、无文本层的 PDF（渐变底 + 位图化的中英两行文字，OCR 可识别） | 无 MinerU → `需 OCR`；有 MinerU → `已转换`，md 含识别文字 |
| `broken.pdf` | 截断的 PDF（只有 `%PDF-1.4` 头和残缺对象，无 xref） | `待处理`（解析失败原因） |
| `slides.pptx` | 2 页幻灯片，每页有标题、正文要点与备注 | `已转换`（正文 + 备注） |
| `notes.docx` | 标题（H1/H2）+ 段落 + 2×2 表格 + 结尾段落 | `已转换` |
| `legacy.doc` | Word 97-2003 二进制 `.doc`（OLE），自造三行中英文 | `已转换`（antiword） |
| `plain.md` | 小 Markdown（标题、列表、粗体） | `已转换`（内置） |
| `page.html` | 小 HTML（title、style、h1、p、ul、script） | `已转换`（内置，去标签、去脚本/样式） |
| `note.txt` | UTF-8 中文纯文本 | `已转换`（内置） |
| `image.png` | 96×64 渐变 PNG（标准库生成） | `待处理`（图片属次批） |

全部 fixture 合计约 200 KB，远低于 2 MB 上限。

## 重建

```bash
uv run python tests/fixtures/import/build_fixtures.py
```

- 需要安装 `import` extra：`uv sync --extra dev --extra import`。
- `legacy.doc` 用 Windows 上的 Microsoft Word COM 把自造 short docx 另存为 Word 97-2003 `.doc`（`SaveAs2(..., 0)`）。
  非 Windows 或无 Word 时脚本会保留仓库里已有的 `legacy.doc` 并打印警告；没有旧文件则退出报错。
- 产物可重复生成；文本内容改动后请同时检查 `tests/test_import_adapters.py` 的断言。
