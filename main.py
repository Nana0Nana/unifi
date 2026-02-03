import os
from astrbot.api.event import filter, AstrMessageEvent, MessageEventResult
from astrbot.api.star import Context, Star, register
from astrbot.api import logger

from .unifi_tool import UnifiDevicesTool, UnifiNetworkStatusTool, UnifiClientsTool

# 设置默认 API Key（也可通过环境变量 UNIFI_API_KEY 覆盖）
DEFAULT_UNIFI_API_KEY = "qRFbghzaAeiZDT5lt3RtpSpI0QNAfitW"


@register("unifi_manager", "YourName", "UniFi 网络管理插件，支持 AI 对话查询设备状态、网络状态、客户端列表", "1.1.0")
class UnifiPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        # 若环境变量未设置，则使用默认 API Key
        if not os.environ.get("UNIFI_API_KEY"):
            os.environ["UNIFI_API_KEY"] = DEFAULT_UNIFI_API_KEY
        # 注册所有 Tools 到 AstrBot，AI 对话时可自动调用
        self.context.add_llm_tools(
            UnifiDevicesTool(),
            UnifiNetworkStatusTool(),
            UnifiClientsTool(),
        )

    async def initialize(self):
        """插件初始化"""
        logger.info("UniFi Manager 插件已加载，3 个 Tools 已注册到 LLM。")

    @filter.command("unifi")
    async def unifi_status(self, event: AstrMessageEvent):
        """查询 UniFi 设备在线状态"""
        from .unifi_tool import _get_api_key, _fetch_devices, _summarize_devices

        try:
            import httpx
        except ImportError:
            yield event.plain_result("缺少依赖 httpx，请先安装：pip install httpx")
            return

        api_key = _get_api_key()
        if not api_key:
            yield event.plain_result("未配置 UNIFI_API_KEY 环境变量。")
            return

        try:
            payload = _fetch_devices(api_key)
        except httpx.HTTPStatusError as e:
            yield event.plain_result(f"API 请求失败: HTTP {e.response.status_code}")
            return
        except Exception as e:
            yield event.plain_result(f"请求出错: {e!r}")
            return

        result = _summarize_devices(payload)
        yield event.plain_result(result)

    @filter.command("network")
    async def network_status(self, event: AstrMessageEvent):
        """查询网络状态概览"""
        from .unifi_tool import _get_api_key, _fetch_sites, _summarize_network_status

        try:
            import httpx
        except ImportError:
            yield event.plain_result("缺少依赖 httpx，请先安装：pip install httpx")
            return

        api_key = _get_api_key()
        if not api_key:
            yield event.plain_result("未配置 UNIFI_API_KEY 环境变量。")
            return

        try:
            payload = _fetch_sites(api_key)
        except httpx.HTTPStatusError as e:
            yield event.plain_result(f"API 请求失败: HTTP {e.response.status_code}")
            return
        except Exception as e:
            yield event.plain_result(f"请求出错: {e!r}")
            return

        result = _summarize_network_status(payload)
        yield event.plain_result(result)

    @filter.command("clients")
    async def clients_list(self, event: AstrMessageEvent):
        """查询在线客户端列表"""
        from .unifi_tool import (
            _get_api_key,
            _fetch_sites,
            _try_fetch_clients_via_connector,
            _summarize_clients,
        )

        try:
            import httpx
        except ImportError:
            yield event.plain_result("缺少依赖 httpx，请先安装：pip install httpx")
            return

        api_key = _get_api_key()
        if not api_key:
            yield event.plain_result("未配置 UNIFI_API_KEY 环境变量。")
            return

        try:
            sites_data = _fetch_sites(api_key)
        except httpx.HTTPStatusError as e:
            yield event.plain_result(f"API 请求失败: HTTP {e.response.status_code}")
            return
        except Exception as e:
            yield event.plain_result(f"请求出错: {e!r}")
            return

        sites = sites_data.get("data", [])
        if not sites:
            yield event.plain_result("未找到 UniFi 站点。")
            return

        site = sites[0]
        host_id = site.get("hostId", "")
        site_id = site.get("siteId", "")
        stats = site.get("statistics", {})
        counts = stats.get("counts", {})

        # 尝试获取详细客户端列表
        clients_data = None
        if host_id and site_id:
            clients_data = _try_fetch_clients_via_connector(api_key, host_id, site_id)

        if clients_data:
            result = _summarize_clients(clients_data)
        else:
            # 返回统计摘要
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
            result = "\n".join(lines)

        yield event.plain_result(result)

    async def terminate(self):
        """插件卸载"""
        logger.info("UniFi Manager 插件已卸载。")
