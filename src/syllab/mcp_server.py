"""MCP 服务（stdio，标准库 JSON-RPC 2.0，规格见 `docs/mcp.md`）。

只暴露 4 个只读/等价 CLI 工具与 4 个只读资源；stdout 只走 JSON-RPC，
不写任何工作区文件，不引第三方依赖。
"""

from __future__ import annotations

import copy
import errno
import importlib.metadata
import json
import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO, TextIO

DEFAULT_PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
SERVER_NAME = "syllab"
RESOURCE_PREFIX = "syllab://workspace/"
RESOURCE_MIME = "text/markdown"

_RESOURCES: tuple[tuple[str, str], ...] = (
    ("AGENTS.md", "工作区代理入口与约定"),
    ("MISSION.md", "课程使命与边界"),
    ("syllabus.md", "课节计划与前置关系"),
    ("handoff.md", "零上下文新会话交接包（已生成时）"),
)
_RESOURCE_NAMES = frozenset(name for name, _ in _RESOURCES)


@dataclass(frozen=True)
class _ToolSpec:
    name: str
    description: str
    build_args: Callable[[Path, dict[str, Any]], list[str]]
    properties: dict[str, Any] = field(default_factory=dict)
    required: tuple[str, ...] = ()
    validate: Callable[[dict[str, Any]], tuple[dict[str, Any] | None, str | None]] | None = None

    def to_definition(self) -> dict[str, Any]:
        schema: dict[str, Any] = {
            "type": "object",
            "properties": copy.deepcopy(self.properties),
            "additionalProperties": False,
        }
        if self.required:
            schema["required"] = list(self.required)
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": schema,
        }


def _validate_lesson_args(arguments: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    if "lesson" not in arguments:
        return None, "缺少必填参数 lesson（4 位课号，例如 0002）。"
    number = arguments["lesson"]
    if not isinstance(number, str) or not number.strip():
        return None, "参数 lesson 必须是非空字符串（4 位课号，例如 0002）。"
    if not re.fullmatch(r"[0-9]{4}", number):
        return None, "课号必须是 4 位数字，例如 0002。"
    return {"lesson": number}, None


_TOOL_SPECS: tuple[_ToolSpec, ...] = (
    _ToolSpec(
        name="syllab_check",
        description="检查课程工作区（文件、约束、测验、资源登记），等价 CLI syllab check",
        build_args=lambda ws, _args: ["check", str(ws)],
    ),
    _ToolSpec(
        name="syllab_status",
        description="查看课程学习进度、下一课与最近记录，等价 CLI syllab status",
        build_args=lambda ws, _args: ["status", str(ws)],
    ),
    _ToolSpec(
        name="syllab_lesson",
        description="输出指定课号的教学提示词与验收标准（不写文件），等价 CLI syllab lesson",
        properties={
            "lesson": {
                "type": "string",
                "description": "4 位课号，例如 0002",
            }
        },
        required=("lesson",),
        validate=_validate_lesson_args,
        build_args=lambda ws, args: ["lesson", str(args["lesson"]), str(ws)],
    ),
    _ToolSpec(
        name="syllab_handoff",
        description="生成交接包 handoff.md 全文（不写盘），等价 CLI syllab handoff --stdout",
        build_args=lambda ws, _args: ["handoff", str(ws), "--stdout"],
    ),
)
_TOOL_INDEX: dict[str, _ToolSpec] = {spec.name: spec for spec in _TOOL_SPECS}


def _tool_definitions() -> list[dict[str, Any]]:
    return [spec.to_definition() for spec in _TOOL_SPECS]


def _package_version() -> str:
    try:
        return importlib.metadata.version("syllab")
    except importlib.metadata.PackageNotFoundError:
        from . import __version__

        return __version__


def _error_response(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _result_response(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _tool_result(text: str, is_error: bool) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def _reject_json_constant(value: str) -> Any:
    raise ValueError(f"Unsupported JSON constant: {value}")


def _parse_id(message: dict[str, Any]) -> tuple[bool, Any]:
    if "id" not in message:
        return True, None
    raw = message["id"]
    if raw is None or isinstance(raw, str):
        return True, raw
    if isinstance(raw, bool):
        return False, None
    if isinstance(raw, int):
        return True, raw
    if isinstance(raw, float) and math.isfinite(raw):
        return True, raw
    return False, None


def _valid_id(message: dict[str, Any]) -> Any:
    _, request_id = _parse_id(message)
    return request_id


def _run_cli_command(args: Sequence[str]) -> tuple[int, str]:
    """用 CliRunner 跑现有 CLI 命令并捕获 (exit_code, stdout+stderr)。"""
    from typer.testing import CliRunner

    from .cli import app

    result = CliRunner().invoke(app, list(args), catch_exceptions=False)
    stdout_text = getattr(result, "stdout", None)
    if stdout_text is None:
        stdout_text = result.output
    stderr_text = getattr(result, "stderr", "") or ""
    text = stdout_text
    if stderr_text:
        if text and not text.endswith("\n"):
            text += "\n"
        text += stderr_text
    return int(result.exit_code), text


def _validate_arguments(
    spec: _ToolSpec, arguments: Any
) -> tuple[dict[str, Any] | None, str | None]:
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return None, "参数必须是 JSON 对象。"
    extra = sorted(str(key) for key in arguments if key not in spec.properties)
    if extra:
        return None, f"参数错误：{spec.name} 不接受字段 {'、'.join(extra)}。"
    if spec.validate is not None:
        return spec.validate(arguments)
    return {}, None


def _call_tool(ws: Path, name: str, arguments: Any) -> dict[str, Any]:
    spec = _TOOL_INDEX.get(name)
    if spec is None:
        return _tool_result(f"未知工具：{name}", True)
    validated, error_text = _validate_arguments(spec, arguments)
    if validated is None:
        return _tool_result(error_text or "参数错误。", True)
    args = spec.build_args(ws, validated)
    try:
        exit_code, text = _run_cli_command(args)
    except Exception as exc:  # noqa: BLE001 - 服务不能因 handler 异常退出
        return _tool_result(f"工具执行失败：{exc}", True)
    return _tool_result(text, exit_code != 0)


def _resolve_resource_path(ws: Path, name: str) -> Path | None:
    if name not in _RESOURCE_NAMES:
        return None
    ws_root = ws.resolve()
    candidate = (ws_root / name).resolve()
    if not candidate.is_relative_to(ws_root):
        return None
    return candidate if candidate.is_file() else None


def _resource_entries(ws: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for name, description in _RESOURCES:
        if _resolve_resource_path(ws, name) is not None:
            entries.append(
                {
                    "uri": f"{RESOURCE_PREFIX}{name}",
                    "name": name,
                    "description": description,
                    "mimeType": RESOURCE_MIME,
                }
            )
    return entries


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="gb18030", errors="ignore")


def _handle_initialize(message: dict[str, Any]) -> dict[str, Any]:
    params = message.get("params")
    requested = params.get("protocolVersion") if isinstance(params, dict) else None
    version = (
        requested
        if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS
        else DEFAULT_PROTOCOL_VERSION
    )
    result = {
        "protocolVersion": version,
        "capabilities": {
            "tools": {"listChanged": False},
            "resources": {"subscribe": False, "listChanged": False},
        },
        "serverInfo": {"name": SERVER_NAME, "version": _package_version()},
    }
    return _result_response(_valid_id(message), result)


def _handle_tools_call(ws: Path, message: dict[str, Any]) -> dict[str, Any]:
    params = message.get("params")
    request_id = _valid_id(message)
    name = params.get("name") if isinstance(params, dict) else None
    if not isinstance(name, str) or name not in _TOOL_INDEX:
        display = name if isinstance(name, str) else ""
        return _error_response(request_id, -32602, f"未知工具：{display}")
    arguments = params.get("arguments") if isinstance(params, dict) else None
    return _result_response(request_id, _call_tool(ws, name, arguments))


def _handle_resources_read(ws: Path, message: dict[str, Any]) -> dict[str, Any]:
    params = message.get("params")
    request_id = _valid_id(message)
    uri = params.get("uri") if isinstance(params, dict) else None
    display = uri if isinstance(uri, str) else ""
    name = (
        uri[len(RESOURCE_PREFIX) :]
        if isinstance(uri, str) and uri.startswith(RESOURCE_PREFIX)
        else ""
    )
    path = _resolve_resource_path(ws, name)
    if path is None:
        return _error_response(request_id, -32602, f"未知资源：{display}")
    content = {
        "uri": uri,
        "mimeType": RESOURCE_MIME,
        "text": _read_text(path),
    }
    return _result_response(request_id, {"contents": [content]})


def handle_message(ws: Path, message: Any) -> dict[str, Any] | None:
    """分发单条 JSON-RPC 消息；通知（无 id）返回 None。"""
    if not isinstance(message, dict):
        return _error_response(None, -32600, "Invalid Request")
    id_ok, request_id = _parse_id(message)
    if not id_ok:
        return _error_response(None, -32600, "Invalid Request")
    if message.get("jsonrpc") != "2.0":
        return _error_response(request_id, -32600, "Invalid Request")
    method = message.get("method")
    if not isinstance(method, str) or not method:
        return _error_response(request_id, -32600, "Invalid Request")
    if "id" not in message:
        return None
    if (
        "params" in message
        and message["params"] is not None
        and not isinstance(message["params"], dict)
    ):
        return _error_response(request_id, -32602, "Invalid params")

    if method == "initialize":
        return _handle_initialize(message)
    if method == "ping":
        return _result_response(request_id, {})
    if method == "tools/list":
        return _result_response(request_id, {"tools": _tool_definitions()})
    if method == "tools/call":
        try:
            return _handle_tools_call(ws, message)
        except Exception as exc:  # noqa: BLE001 - 服务不退出
            return _result_response(request_id, _tool_result(f"工具执行失败：{exc}", True))
    if method == "resources/list":
        return _result_response(request_id, {"resources": _resource_entries(ws)})
    if method == "resources/read":
        try:
            return _handle_resources_read(ws, message)
        except Exception as exc:  # noqa: BLE001 - 服务不退出
            return _error_response(request_id, -32603, f"读取资源失败：{exc}")
    return _error_response(request_id, -32601, f"Method not found: {method}")


def handle_line(ws: Path, line: str) -> dict[str, Any] | None:
    """处理一行输入：空行跳过、坏 JSON → -32700、其余交给 handle_message。"""
    text = line.lstrip("\ufeff")
    if not text.strip():
        return None
    try:
        message = json.loads(text, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, ValueError):
        return _error_response(None, -32700, "Parse error")
    return handle_message(ws, message)


def handle_raw_line(ws: Path, raw_line: bytes) -> dict[str, Any] | None:
    """处理一行 UTF-8 字节流：解码失败返回 -32700，服务不退出。"""
    try:
        line = raw_line.decode("utf-8")
    except UnicodeDecodeError:
        return _error_response(None, -32700, "Parse error")
    return handle_line(ws, line)


def _write_response(stdout: TextIO, response: dict[str, Any]) -> bool:
    payload = json.dumps(response, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    try:
        stdout.write(payload + "\n")
        stdout.flush()
    except BrokenPipeError:
        return False
    except OSError as exc:
        if exc.errno in (errno.EPIPE, errno.EINVAL):
            return False
        raise
    return True


def serve_stdio(ws: Path, raw_in: BinaryIO, stdout: TextIO) -> int:
    """从二进制 stdin 逐行读取 UTF-8 JSON-RPC，响应以 LF 写回并 flush。"""
    try:
        while True:
            raw_line = raw_in.readline()
            if not raw_line:
                break
            response = handle_raw_line(ws, raw_line)
            if response is None:
                continue
            if not _write_response(stdout, response):
                return 0
    except KeyboardInterrupt:
        return 0
    return 0


def serve(ws: Path, stdin: TextIO, stdout: TextIO) -> int:
    """逐行读 JSON-RPC，响应逐行写回并 flush；EOF / Ctrl+C 返回 0。"""
    try:
        for raw_line in stdin:
            response = handle_line(ws, raw_line)
            if response is None:
                continue
            if not _write_response(stdout, response):
                return 0
    except KeyboardInterrupt:
        return 0
    return 0
