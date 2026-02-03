# 查询 UniFi 网络状态，基于 UniFi Site Manager API
# https://developer.ui.com/site-manager-api/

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
    """GET /v1/devices 获取所有 UniFi 设备列表。"""
    if not httpx:
        return {}
    r = httpx.get(
        f"{UNIFI_API_BASE}/v1/devices",
        headers={"Accept": "application/json", "X-API-Key": api_key},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json()


def _fetch_sites(api_key: str) -> dict[str, Any]:
    """GET /ea/sites 获取站点统计信息（含客户端数量、WAN 状态等）。"""
    if not httpx:
        return {}
    r = httpx.get(
        f"{UNIFI_API_BASE}/ea/sites",
        headers={"Accept": "application/json", "X-API-Key": api_key},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json()


def _fetch_hosts(api_key: str) -> dict[str, Any]:
    """GET /v1/hosts 获取主机列表。"""
    if not httpx:
        return {}
    r = httpx.get(
        f"{UNIFI_API_BASE}/v1/hosts",
        headers={"Accept": "application/json", "X-API-Key": api_key},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json()


def _try_fetch_clients_via_connector(api_key: str, host_id: str, site_id: str) -> dict[str, Any] | None:
    """尝试通过 Connector API 获取客户端列表（需固件 >= 5.0.3）。"""
    if not httpx:
        return None
    try:
        url = f"{UNIFI_API_BASE}/v1/connector/consoles/{host_id}/proxy/network/integration/v1/sites/{site_id}/clients"
        r = httpx.get(
            url,
            headers={"Accept": "application/json", "X-API-Key": api_key},
            timeout=30.0,
        )
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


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


def _summarize_network_status(sites_data: dict[str, Any], hosts_data: dict[str, Any] | None = None) -> str:
    """将 /ea/sites 返回整理为网络状态摘要。"""
    data = sites_data.get("data") if isinstance(sites_data, dict) else None
    if not isinstance(data, list) or not data:
        return "未获取到站点数据。请检查 API Key 是否正确。"

    lines = []
    for site in data:
        if not isinstance(site, dict):
            continue

        meta = site.get("meta", {})
        stats = site.get("statistics", {})
        counts = stats.get("counts", {})
        percentages = stats.get("percentages", {})
        isp_info = stats.get("ispInfo", {})
        wans = stats.get("wans", {})

        site_name = meta.get("desc") or meta.get("name") or "未知站点"
        
        # 客户端统计
        wifi_clients = counts.get("wifiClient", 0)
        wired_clients = counts.get("wiredClient", 0)
        guest_clients = counts.get("guestClient", 0)
        total_clients = wifi_clients + wired_clients
        
        # 设备统计
        total_devices = counts.get("totalDevice", 0)
        offline_devices = counts.get("offlineDevice", 0)
        online_devices = total_devices - offline_devices
        
        # WAN 状态
        wan_uptime = percentages.get("wanUptime", 0)
        tx_retry = percentages.get("txRetry", 0)
        
        # ISP 信息
        isp_name = isp_info.get("name", "未知")

        lines.append(f"📍 站点：{site_name}")
        lines.append(f"🌐 ISP：{isp_name}")
        lines.append(f"")
        lines.append(f"📊 客户端统计：")
        lines.append(f"   • 总在线：{total_clients} 台")
        lines.append(f"   • 有线连接：{wired_clients} 台")
        lines.append(f"   • WiFi 连接：{wifi_clients} 台")
        if guest_clients > 0:
            lines.append(f"   • 访客：{guest_clients} 台")
        lines.append(f"")
        lines.append(f"📡 UniFi 设备：{online_devices}/{total_devices} 在线")
        lines.append(f"")
        lines.append(f"🔗 WAN 状态：")
        lines.append(f"   • 在线率：{wan_uptime:.1f}%")
        if tx_retry > 0:
            lines.append(f"   • WiFi 重传率：{tx_retry:.2f}%")

        # WAN 详情
        for wan_name, wan_info in wans.items():
            if isinstance(wan_info, dict):
                ext_ip = wan_info.get("externalIp", "")
                if ext_ip:
                    lines.append(f"   • {wan_name} 外网 IP：{ext_ip}")

    return "\n".join(lines) if lines else "无站点数据"


def _summarize_clients(clients_data: dict[str, Any]) -> str:
    """将客户端列表整理为可读摘要。"""
    data = clients_data.get("data") if isinstance(clients_data, dict) else None
    if not isinstance(data, list):
        return "未获取到客户端数据。"

    if not data:
        return "当前无在线客户端。"

    lines = []
    wifi_clients = []
    wired_clients = []

    for client in data:
        if not isinstance(client, dict):
            continue

        name = client.get("name") or client.get("hostname") or client.get("mac", "未知设备")
        mac = client.get("mac", "")
        ip = client.get("ip", "")
        is_wired = client.get("isWired", False)
        
        # WiFi 信息
        wifi_band = ""
        if not is_wired:
            channel = client.get("channel", 0)
            radio = client.get("radio", "")
            if channel:
                if channel <= 14:
                    wifi_band = "2.4G"
                elif channel <= 64:
                    wifi_band = "5G"
                else:
                    wifi_band = "6G"
            if radio:
                if "ng" in radio.lower():
                    wifi_band += " (WiFi 4)"
                elif "na" in radio.lower() or "ac" in radio.lower():
                    wifi_band += " (WiFi 5)"
                elif "ax" in radio.lower():
                    wifi_band += " (WiFi 6)"
                elif "be" in radio.lower():
                    wifi_band += " (WiFi 7)"

        # 连接速度
        tx_rate = client.get("txRate", 0)
        rx_rate = client.get("rxRate", 0)
        
        # 流量
        tx_bytes = client.get("txBytes", 0)
        rx_bytes = client.get("rxBytes", 0)

        client_info = {
            "name": name,
            "mac": mac,
            "ip": ip,
            "is_wired": is_wired,
            "wifi_band": wifi_band,
            "tx_rate": tx_rate,
            "rx_rate": rx_rate,
            "tx_bytes": tx_bytes,
            "rx_bytes": rx_bytes,
        }

        if is_wired:
            wired_clients.append(client_info)
        else:
            wifi_clients.append(client_info)

    def format_bytes(b: int) -> str:
        if b < 1024:
            return f"{b} B"
        elif b < 1024 * 1024:
            return f"{b / 1024:.1f} KB"
        elif b < 1024 * 1024 * 1024:
            return f"{b / 1024 / 1024:.1f} MB"
        else:
            return f"{b / 1024 / 1024 / 1024:.2f} GB"

    def format_rate(r: int) -> str:
        if r < 1000:
            return f"{r} Kbps"
        else:
            return f"{r / 1000:.0f} Mbps"

    total = len(wifi_clients) + len(wired_clients)
    lines.append(f"📱 在线客户端共 {total} 台：")
    lines.append("")

    if wired_clients:
        lines.append(f"🔌 有线连接 ({len(wired_clients)} 台)：")
        for c in wired_clients:
            speed_info = ""
            if c["tx_rate"] or c["rx_rate"]:
                speed_info = f" | ↑{format_rate(c['tx_rate'])} ↓{format_rate(c['rx_rate'])}"
            lines.append(f"   • {c['name']} | {c['ip']}{speed_info}")

    if wifi_clients:
        if wired_clients:
            lines.append("")
        lines.append(f"📶 WiFi 连接 ({len(wifi_clients)} 台)：")
        for c in wifi_clients:
            band_info = f" | {c['wifi_band']}" if c["wifi_band"] else ""
            speed_info = ""
            if c["tx_rate"] or c["rx_rate"]:
                speed_info = f" | ↑{format_rate(c['tx_rate'])} ↓{format_rate(c['rx_rate'])}"
            lines.append(f"   • {c['name']} | {c['ip']}{band_info}{speed_info}")

    return "\n".join(lines)


@dataclass
class UnifiDevicesTool(FunctionTool[AstrAgentContext]):
    """查询 UniFi 站点下已采纳设备的在线情况。"""

    name: str = "unifi_device_status"
    description: str = (
        "查询 UniFi 网络中已采纳设备（路由器、交换机、AP）的在线状态。"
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


@dataclass
class UnifiNetworkStatusTool(FunctionTool[AstrAgentContext]):
    """查询 UniFi 网络状态概览（客户端数量、WAN 状态等）。"""

    name: str = "unifi_network_status"
    description: str = (
        "查询 UniFi 网络状态概览，包括在线客户端数量（有线/WiFi）、WAN 连接状态、ISP 信息等。"
        "当用户询问「网络状态」「有多少设备连接」「WiFi 有多少人」「网络在线情况」「WAN 状态」等时调用此工具。"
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
            sites_data = _fetch_sites(api_key)
        except httpx.HTTPStatusError as e:
            return f"UniFi API 请求失败: HTTP {e.response.status_code}。请检查 API Key 是否正确。"
        except Exception as e:
            return f"请求网络状态时出错: {e!r}"

        return _summarize_network_status(sites_data)


@dataclass
class UnifiClientsTool(FunctionTool[AstrAgentContext]):
    """查询 UniFi 网络中的在线客户端设备列表。"""

    name: str = "unifi_clients"
    description: str = (
        "查询 UniFi 网络中在线的客户端设备（手机、电脑等），显示设备名、IP、连接方式（有线/WiFi 2.4G/5G/6G）、连接速度等。"
        "当用户询问「有哪些设备在线」「谁连了 WiFi」「客户端列表」「连接的设备」等时调用此工具。"
        "注意：详细客户端列表需要 UniFi 控制台固件 >= 5.0.3。"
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

        # 首先获取站点信息
        try:
            sites_data = _fetch_sites(api_key)
        except Exception as e:
            return f"获取站点信息失败: {e!r}"

        sites = sites_data.get("data", [])
        if not sites:
            return "未找到 UniFi 站点。"

        site = sites[0]
        host_id = site.get("hostId", "")
        site_id = site.get("siteId", "")
        stats = site.get("statistics", {})
        counts = stats.get("counts", {})

        # 尝试通过 Connector API 获取详细客户端列表
        clients_data = None
        if host_id and site_id:
            clients_data = _try_fetch_clients_via_connector(api_key, host_id, site_id)

        if clients_data:
            return _summarize_clients(clients_data)
        else:
            # Connector API 不可用，返回统计摘要
            wifi_clients = counts.get("wifiClient", 0)
            wired_clients = counts.get("wiredClient", 0)
            guest_clients = counts.get("guestClient", 0)
            total = wifi_clients + wired_clients

            lines = [
                "📱 客户端统计概览：",
                f"   • 总在线：{total} 台",
                f"   • 有线连接：{wired_clients} 台",
                f"   • WiFi 连接：{wifi_clients} 台",
            ]
            if guest_clients > 0:
                lines.append(f"   • 访客：{guest_clients} 台")

            lines.append("")
            lines.append("⚠️ 详细客户端列表需要 UniFi 控制台固件 >= 5.0.3。")
            lines.append("当前固件版本较低，仅能显示统计数据。")

            return "\n".join(lines)
