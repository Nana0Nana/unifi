# 查询 UniFi 已采纳设备（含在线状态），基于 UniFi Network API
# https://developer.ui.com/network/v10.1.68/getadopteddeviceoverviewpage

import os
from typing import Any

from pydantic import Field
from pydantic.dataclasses import dataclass

from astrbot.core.agent.run_context import ContextWrapper
from astrbot.core.agent.tool import FunctionTool, ToolExecResult
from astrbot.core.astr_agent_context import AstrAgentContext

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore

UNIFI_API_BASE = "https://api.ui.com"
CONNECTOR_DEVICES_PATH = "proxy/network/integration/v1/sites/{site_id}/devices"


def _get_api_key() -> str | None:
    return os.environ.get("UNIFI_API_KEY", "").strip() or None


def _get_console_id() -> str | None:
    return os.environ.get("UNIFI_CONSOLE_ID", "").strip() or None


def _get_site_id() -> str | None:
    return os.environ.get("UNIFI_SITE_ID", "").strip() or None


def _fetch_hosts(api_key: str) -> list[dict[str, Any]]:
    """GET /v1/hosts 获取主机（console）列表。"""
    if not httpx:
        return []
    r = httpx.get(
        f"{UNIFI_API_BASE}/v1/hosts",
        headers={"Accept": "application/json", "X-API-Key": api_key},
        timeout=30.0,
    )
    r.raise_for_status()
    data = r.json()
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "data" in data:
        return data["data"] if isinstance(data["data"], list) else []
    if isinstance(data, dict) and "hosts" in data:
        return data["hosts"] if isinstance(data["hosts"], list) else []
    return []


def _fetch_devices(api_key: str, console_id: str, site_id: str) -> dict[str, Any]:
    """通过 connector 获取站点下已采纳设备列表。"""
    if not httpx:
        return {}
    path = CONNECTOR_DEVICES_PATH.format(site_id=site_id)
    url = f"{UNIFI_API_BASE}/v1/connector/consoles/{console_id}/{path}"
    r = httpx.get(
        url,
        headers={"Accept": "application/json", "X-API-Key": api_key},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json()


def _summarize_devices(payload: dict[str, Any]) -> str:
    """将 devices 接口返回整理为可读的在线情况摘要。"""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        total = payload.get("totalCount", 0)
        return f"当前返回无 data 列表（totalCount={total}）。请确认 UNIFI_SITE_ID 与 UNIFI_CONSOLE_ID 正确。"
    online = 0
    lines = []
    for d in data:
        if not isinstance(d, dict):
            continue
        name = d.get("name") or d.get("macAddress") or d.get("id", "?")
        state = (d.get("state") or "UNKNOWN").upper()
        model = d.get("model") or ""
        if state == "ONLINE":
            online += 1
        lines.append(f"- {name} | {state} | {model}")
    total = len(data)
    head = f"UniFi 已采纳设备共 {total} 台，在线 {online} 台。\n"
    return head + "\n".join(lines) if lines else head + "（无设备记录）"


@dataclass
class UnifiDevicesTool(FunctionTool[AstrAgentContext]):
    """查询 UniFi 站点下已采纳设备的在线情况。"""

    name: str = "unifi_device_status"
    description: str = (
        "查询 UniFi 网络中已采纳设备的在线状态。"
        "当用户询问「UniFi 设备在线情况」「有多少设备在线」「路由器/AP 状态」等时调用此工具。"
    )
    parameters: dict = Field(
        default_factory=lambda: {
            "type": "object",
            "properties": {},
            "required": [],
        }
    )

    async def call(
        self, context: ContextWrapper[AstrAgentContext], **kwargs: Any
    ) -> ToolExecResult:
        api_key = _get_api_key()
        if not api_key:
            return "未配置 UniFi API Key。请在环境变量中设置 UNIFI_API_KEY。"

        if not httpx:
            return "缺少依赖：请安装 httpx（pip install httpx）后再使用本工具。"

        console_id = _get_console_id()
        site_id = _get_site_id()

        if not console_id:
            hosts = _fetch_hosts(api_key)
            if not hosts:
                return (
                    "无法获取 UniFi Console 列表（/v1/hosts 返回为空或格式不符）。"
                    "请设置环境变量 UNIFI_CONSOLE_ID 为你的 Console（主机）ID。"
                )
            first = hosts[0]
            if isinstance(first, dict):
                console_id = first.get("id") or first.get("host_id") or first.get("console_id")
            if not console_id and isinstance(first, dict):
                for k in ("_id", "uuid", "key"):
                    if first.get(k):
                        console_id = str(first[k])
                        break
            if not console_id:
                return "已获取到主机列表但无法解析 Console ID。请设置环境变量 UNIFI_CONSOLE_ID。"

        if not site_id:
            site_id = "default"

        try:
            payload = _fetch_devices(api_key, console_id, site_id)
        except httpx.HTTPStatusError as e:
            return f"UniFi API 请求失败: HTTP {e.response.status_code}。若为 404，请检查 UNIFI_CONSOLE_ID 与 UNIFI_SITE_ID。"
        except Exception as e:
            return f"请求 UniFi 设备列表时出错: {e!r}"

        return _summarize_devices(payload)
