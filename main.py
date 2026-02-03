import os
from astrbot.api.event import filter, AstrMessageEvent, MessageEventResult
from astrbot.api.star import Context, Star, register
from astrbot.api import logger

from .unifi_tool import UnifiDevicesTool

# 设置默认 API Key（也可通过环境变量 UNIFI_API_KEY 覆盖）
DEFAULT_UNIFI_API_KEY = "qRFbghzaAeiZDT5lt3RtpSpI0QNAfitW"


@register("unifi_manager", "YourName", "UniFi 网络设备管理插件，支持 AI 对话查询设备在线状态", "1.0.0")
class UnifiPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        # 若环境变量未设置，则使用默认 API Key
        if not os.environ.get("UNIFI_API_KEY"):
            os.environ["UNIFI_API_KEY"] = DEFAULT_UNIFI_API_KEY
        # 注册 Tool 到 AstrBot，AI 对话时可自动调用
        self.context.add_llm_tools(UnifiDevicesTool())

    async def initialize(self):
        """插件初始化"""
        logger.info("UniFi Manager 插件已加载，Tool 已注册到 LLM。")

    @filter.command("unifi")
    async def unifi_status(self, event: AstrMessageEvent):
        """手动查询 UniFi 设备在线状态"""
        from .unifi_tool import (
            _get_api_key,
            _get_console_id,
            _get_site_id,
            _fetch_hosts,
            _fetch_devices,
            _summarize_devices,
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

        console_id = _get_console_id()
        site_id = _get_site_id()

        if not console_id:
            hosts = _fetch_hosts(api_key)
            if not hosts:
                yield event.plain_result("无法获取 Console 列表，请设置 UNIFI_CONSOLE_ID。")
                return
            first = hosts[0]
            console_id = first.get("id") or first.get("host_id") or first.get("console_id")
            if not console_id:
                yield event.plain_result("无法解析 Console ID，请手动设置 UNIFI_CONSOLE_ID。")
                return

        if not site_id:
            site_id = "default"

        try:
            payload = _fetch_devices(api_key, console_id, site_id)
        except httpx.HTTPStatusError as e:
            yield event.plain_result(f"API 请求失败: HTTP {e.response.status_code}")
            return
        except Exception as e:
            yield event.plain_result(f"请求出错: {e!r}")
            return

        result = _summarize_devices(payload)
        yield event.plain_result(result)

    async def terminate(self):
        """插件卸载"""
        logger.info("UniFi Manager 插件已卸载。")
