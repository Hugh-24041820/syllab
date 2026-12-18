"""课谱摄取适配器层（P0-2）。

对外接口：

- `detect(path) -> Detection`：扩展名初判 + 内容嗅探；冲突时以内容为准，
  并在 `Detection.warning` 记一条提醒。
- `convert(path, *, offline=False) -> Result`：按 kind 路由到各格式适配器；缺工具时返回
  `待处理` / `需 OCR` 加可复制的修复提示，不抛异常。`offline=True` 不调用模型与网络，
  扫描 PDF 不查也不跑 MinerU（直接 `需 OCR`）。
- `Result`：统一结果对象，字段 `status` / `tool` / `md_text` / `reason`。
- 状态词常量：`CONVERTED`（已转换）、`PENDING`（待处理）、`NEED_OCR`（需 OCR）。

重依赖全部懒加载：import 本包不要求安装 pymupdf / python-pptx / python-docx，
也不要求本机有 antiword 或 MinerU。
"""

from __future__ import annotations

from .convert import convert
from .detect import Detection, detect
from .result import CONVERTED, NEED_OCR, PENDING, Result

__all__ = [
    "CONVERTED",
    "NEED_OCR",
    "PENDING",
    "Detection",
    "Result",
    "convert",
    "detect",
]
