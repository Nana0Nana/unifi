# 查询 UniFi 已采纳设备（含在线状态），基于 UniFi Site Manager API
# https://developer.ui.com/site-manager-api/list-devices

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


def _get_api_key() -> str | None:
    return os.environ.get("UNIFI_API_KEY", "").strip() or None


def _fetch_devices(api_key: str) -> dict[str, Any]:
    """GET /v1/devices 获取所有设备列表（Site Manager API）。"""
    if not httpx:
        return {}
    r = httpx.get(
        f"{UNIFI_API_BASE}/v1/devices",
        headers={"Accept": "application/json", "X-API-Key": api_key},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json()


def _summarize_devices(payload: dict[str, Any]) -> str:
    """将 /v1/devices 返回整理为可读的在线情况摘要。"""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list) or not data:
        return "未获取到设备数据。请检查 API Key 是否正确。"

    all_devices = []
    for host in data:
        if not isinstance(host, dict):
            continue
        host_name = host.get("hostName", "Unknown Host")
        devices = host.get("devices", [])
        for d in devices:
            if not isinstance(d, dict):
                continue
            all_devices.append({
                "host": host_name,
                "name": d.get("name") or d.get("mac") or d.get("id", "?"),
                "model": d.get("model") or d.get("shortname") or "",
                "ip": d.get("ip") or "",
                "status": (d.get("status") or "unknown").upper(),
                "version": d.get("version") or "",
                "is_console": d.get("isConsole", False),
            })

    online = sum(1 for d in all_devices if d["status"] == "ONLINE")
    total = len(all_devices)

    lines = []
    for d in all_devices:
        status_icon = "🟢" if d["status"] == "ONLINE" else "🔴"
        console_tag = " [控制台]" if d["is_console"] else ""
        lines.append(f"{status_icon} {d['name']}{console_tag} | {d['model']} | {d['ip']} | v{d['version']}")

    head = f"UniFi 设备共 {total} 台，在线 {online} 台：\n"
    return head + "\n".join(lines) if lines else head + "（无设备记录）"


@dataclass
class UnifiDevicesTool(FunctionTool[AstrAgentContext]):
    """查询 UniFi 站点下已采纳设备的在线情况。"""

    name: str = "unifi_device_status"
    description: str = (
        "查询 UniFi 网络中已采纳设备的在线状态。"
        "当用户询问「UniFi 设备在线情况」「有多少设备在线」「路由器/AP 状态」「交换机状态」等时调用此工具。"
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

        try:
            payload = _fetch_devices(api_key)
        except httpx.HTTPStatusError as e:
            return f"UniFi API 请求失败: HTTP {e.response.status_code}。请检查 API Key 是否正确。"
        except Exception as e:
            return f"请求 UniFi 设备列表时出错: {e!r}"

        return _summarize_devices(payload)
