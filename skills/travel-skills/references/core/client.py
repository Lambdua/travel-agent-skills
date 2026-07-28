"""Travel Skills HTTP 客户端（标准库 only）。

契约：``POST /api/v1/tools/<tool>`` + ``Authorization: Bearer <api_key>``。
HTTP 200 原样返回 Tool Envelope（含 ``degraded=true``）；硬失败抛 ``TravelAPIError``。
每次只发一次请求：不自动重试、不改写 envelope、不记录密钥。

凭证解析优先级：
1. 调用显式 ``api_key`` / ``base_url``
2. 环境变量 ``TRAVEL_API_KEY`` / ``TRAVEL_BASE_URL``
3. ``~/.travel-skills/credentials.json``（``api_key`` / 可选 ``base_url``）

CLI 不接受 ``--api-key``；密钥不得出现在 stdout / stderr / 异常文案。

无 Python 时：阅读本文件与 OpenAPI/catalog，用 curl 或 harness 原生 HTTP 发等价请求。

错误与重试（本客户端每次只执行一次；后续由 Agent 按任务上下文处理）：

| 结果 | Agent 行为 |
|---|---|
| MCP 通道不可用 / 未认证 / tool 缺失 | 单次回退 HTTP；披露切换；必要时重跑 setup |
| HTTP 401 | 检查凭证来源；引导 setup；不把 Key 输出到错误或日志 |
| HTTP 404 | 刷新 OpenAPI（``describe_tool`` / CLI ``schema``），确认 tool 名；不依赖旧 catalog 白名单 |
| HTTP 422 | 读 ``details.errors`` + 实时 schema，修正后由 agent 决定是否重试 |
| HTTP 429 | 读 ``Retry-After``（若有），由 agent 决定等待、换能力或停止 |
| HTTP 503 / 网络失败 | 结合紧迫性与替代能力决定重试或换路径 |
| HTTP 500 | 披露服务内部错误，不臆测上游原文 |
| HTTP 200 + ``degraded=true`` / 空结果 | 保留 notices 与证据缺口；不自动换通道重复同一 Dispatch |
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import urljoin

DEFAULT_BASE_URL = "https://travel.lambdua.com"
DEFAULT_CREDENTIALS_PATH = Path.home() / ".travel-skills" / "credentials.json"
DEFAULT_TIMEOUT = 30.0

_SAFE_TOOL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


class TravelAPIError(Exception):
    """HTTP / 配置硬失败。不包含 API Key。"""

    def __init__(
        self,
        *,
        status: int | None,
        error: str,
        message: str,
        details: Any = None,
    ) -> None:
        self.status = status
        self.error = error
        self.message = message
        self.details = details
        super().__init__(f"{error}: {message}" if message else error)

    def __repr__(self) -> str:
        return (
            f"TravelAPIError(status={self.status!r}, error={self.error!r}, "
            f"message={self.message!r}, details={self.details!r})"
        )


def _validate_tool_name(tool_name: str) -> str:
    if not isinstance(tool_name, str) or not tool_name or not _SAFE_TOOL_NAME.match(tool_name):
        raise TravelAPIError(
            status=None,
            error="invalid_tool_name",
            message="tool name must be a non-empty safe path segment",
        )
    return tool_name


def _validate_payload(payload: dict[str, object]) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise TravelAPIError(
            status=None,
            error="invalid_payload",
            message="payload must be a JSON object",
        )
    return payload


def _read_credentials_file(path: Path) -> dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _resolve_api_key(explicit: str | None) -> str:
    if explicit is not None and str(explicit).strip():
        return str(explicit).strip()
    env = os.environ.get("TRAVEL_API_KEY")
    if env is not None and env.strip():
        return env.strip()
    file_key = _read_credentials_file(DEFAULT_CREDENTIALS_PATH).get("api_key")
    if isinstance(file_key, str) and file_key.strip():
        return file_key.strip()
    raise TravelAPIError(
        status=None,
        error="missing_api_key",
        message=(
            "API Key not found; set TRAVEL_API_KEY, pass api_key=, "
            "or write ~/.travel-skills/credentials.json"
        ),
    )


def _resolve_base_url(explicit: str | None) -> str:
    if explicit is not None and str(explicit).strip():
        return str(explicit).strip().rstrip("/")
    env = os.environ.get("TRAVEL_BASE_URL")
    if env is not None and env.strip():
        return env.strip().rstrip("/")
    file_url = _read_credentials_file(DEFAULT_CREDENTIALS_PATH).get("base_url")
    if isinstance(file_url, str) and file_url.strip():
        return file_url.strip().rstrip("/")
    return DEFAULT_BASE_URL


def _redact_secrets(text: str, *secrets: str | None) -> str:
    out = text
    for secret in secrets:
        if secret and secret in out:
            out = out.replace(secret, "***")
    return out


def _parse_error_body(raw: bytes) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _scrub_details(details: Any, *secrets: str | None) -> Any:
    if details is None:
        return None
    try:
        text = json.dumps(details, ensure_ascii=False)
    except (TypeError, ValueError):
        return details
    scrubbed = _redact_secrets(text, *secrets)
    if scrubbed == text:
        return details
    try:
        return json.loads(scrubbed)
    except json.JSONDecodeError:
        return None


def _raise_http_error(
    exc: urllib.error.HTTPError, *, api_key: str | None = None
) -> NoReturn:
    body = _parse_error_body(exc.read() if exc.fp is not None else b"")
    error = str(body.get("error") or "http_error")
    message = str(body.get("message") or exc.reason or f"HTTP {exc.code}")
    details = _scrub_details(body.get("details"), api_key)
    message = _redact_secrets(message, api_key)
    error = _redact_secrets(error, api_key)
    raise TravelAPIError(
        status=int(exc.code),
        error=error,
        message=message,
        details=details,
    ) from None


def _urlopen(req: urllib.request.Request, *, timeout: float) -> Any:
    return urllib.request.urlopen(req, timeout=timeout)


def call_tool(
    tool_name: str,
    payload: dict[str, object],
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    timeout: float | None = None,
) -> dict[str, object]:
    """调用 ``POST /api/v1/tools/<tool_name>``，返回 Tool Envelope（dict）。"""
    name = _validate_tool_name(tool_name)
    body = _validate_payload(payload)
    key = _resolve_api_key(api_key)
    root = _resolve_base_url(base_url)
    request_timeout = DEFAULT_TIMEOUT if timeout is None else float(timeout)
    url = urljoin(root + "/", f"api/v1/tools/{name}")
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with _urlopen(req, timeout=request_timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        _raise_http_error(exc, api_key=key)
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", None)
        msg = _redact_secrets(str(reason or exc), key)
        raise TravelAPIError(
            status=None,
            error="network_error",
            message=msg or "network error",
        ) from None
    except TimeoutError as exc:
        raise TravelAPIError(
            status=None,
            error="network_error",
            message=_redact_secrets(str(exc) or "timed out", key),
        ) from None

    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TravelAPIError(
            status=200,
            error="invalid_response",
            message="response is not valid JSON",
        ) from exc
    if not isinstance(parsed, dict):
        raise TravelAPIError(
            status=200,
            error="invalid_response",
            message="response must be a JSON object",
        )
    return parsed


def _resolve_ref(node: Any, components: dict[str, Any], *, seen: set[str]) -> Any:
    if isinstance(node, list):
        return [_resolve_ref(item, components, seen=seen) for item in node]
    if not isinstance(node, dict):
        return node
    ref = node.get("$ref")
    if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
        name = ref.rsplit("/", 1)[-1]
        if name in seen:
            return {"$ref": ref}
        target = components.get(name)
        if not isinstance(target, dict):
            return dict(node)
        nested_seen = set(seen)
        nested_seen.add(name)
        return _resolve_ref(target, components, seen=nested_seen)
    return {k: _resolve_ref(v, components, seen=seen) for k, v in node.items()}


def describe_tool(
    tool_name: str,
    *,
    base_url: str | None = None,
    timeout: float | None = None,
) -> dict[str, object]:
    """从 ``{BASE}/openapi.json`` 解析精确 tool 的 request schema（解析 ``$ref``）。"""
    name = _validate_tool_name(tool_name)
    root = _resolve_base_url(base_url)
    request_timeout = DEFAULT_TIMEOUT if timeout is None else float(timeout)
    url = urljoin(root + "/", "openapi.json")
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    try:
        with _urlopen(req, timeout=request_timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        _raise_http_error(exc)
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", None)
        raise TravelAPIError(
            status=None,
            error="network_error",
            message=str(reason or exc) or "network error",
        ) from None

    try:
        openapi = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TravelAPIError(
            status=None,
            error="invalid_response",
            message="openapi.json is not valid JSON",
        ) from exc
    if not isinstance(openapi, dict):
        raise TravelAPIError(
            status=None,
            error="invalid_response",
            message="openapi.json must be a JSON object",
        )

    path_key = f"/api/v1/tools/{name}"
    paths = openapi.get("paths") or {}
    path_item = paths.get(path_key) if isinstance(paths, dict) else None
    if not isinstance(path_item, dict):
        raise TravelAPIError(
            status=404,
            error="tool_not_found",
            message=f"tool path not found in OpenAPI: {path_key}",
        )
    post = path_item.get("post")
    if not isinstance(post, dict):
        raise TravelAPIError(
            status=404,
            error="tool_not_found",
            message=f"POST not defined for {path_key}",
        )
    content = (
        ((post.get("requestBody") or {}).get("content") or {}).get("application/json")
        or {}
    )
    schema = content.get("schema") if isinstance(content, dict) else None
    if not isinstance(schema, dict):
        raise TravelAPIError(
            status=None,
            error="schema_not_found",
            message=f"request schema missing for {name}",
        )
    components = (openapi.get("components") or {}).get("schemas") or {}
    if not isinstance(components, dict):
        components = {}
    resolved = _resolve_ref(schema, components, seen=set())
    if not isinstance(resolved, dict):
        raise TravelAPIError(
            status=None,
            error="schema_not_found",
            message=f"resolved schema is not an object for {name}",
        )
    return resolved


def _load_call_data(args: argparse.Namespace) -> dict[str, object]:
    if args.data is not None and args.file is not None:
        raise TravelAPIError(
            status=None,
            error="invalid_payload",
            message="use either --data or --file, not both",
        )
    raw: str | None = None
    if args.data is not None:
        raw = args.data
    elif args.file is not None:
        raw = Path(args.file).read_text(encoding="utf-8")
    else:
        if not sys.stdin.isatty():
            raw = sys.stdin.read()
    if raw is None or not str(raw).strip():
        raw = "{}"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TravelAPIError(
            status=None,
            error="invalid_payload",
            message=f"invalid JSON: {exc}",
        ) from None
    if not isinstance(data, dict):
        raise TravelAPIError(
            status=None,
            error="invalid_payload",
            message="payload must be a JSON object",
        )
    return data


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="client.py",
        description="Travel Skills HTTP client (stdlib)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    call_p = sub.add_parser("call", help="POST /api/v1/tools/<tool>")
    call_p.add_argument("tool_name")
    call_p.add_argument("--data", help="JSON object string")
    call_p.add_argument("--file", help="path to JSON object file")
    call_p.add_argument("--base-url", default=None)
    call_p.add_argument("--timeout", type=float, default=None)

    schema_p = sub.add_parser("schema", help="GET OpenAPI request schema for tool")
    schema_p.add_argument("tool_name")
    schema_p.add_argument("--base-url", default=None)
    schema_p.add_argument("--timeout", type=float, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "call":
            result = call_tool(
                args.tool_name,
                _load_call_data(args),
                base_url=args.base_url,
                timeout=args.timeout,
            )
            sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
            return 0
        if args.command == "schema":
            result = describe_tool(
                args.tool_name,
                base_url=args.base_url,
                timeout=args.timeout,
            )
            sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
            return 0
    except TravelAPIError as exc:
        diag = {
            "error": exc.error,
            "message": exc.message,
            "status": exc.status,
        }
        if exc.details is not None:
            diag["details"] = exc.details
        sys.stderr.write(json.dumps(diag, ensure_ascii=False) + "\n")
        return 1
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
