# UniFi 设备管理插件

AstrBot 插件，用于查询 UniFi 网络设备的在线状态。

## 功能

- **AI 自动调用**：在与 AI 对话时，当用户询问 UniFi 设备状态、在线情况等，AI 会自动调用本工具查询并返回结果。
- **手动指令**：发送 `/unifi` 可手动查询设备状态。

## 配置

插件通过环境变量读取配置（也可在代码中设置默认值）：

| 环境变量 | 说明 | 必填 |
|---------|------|-----|
| `UNIFI_API_KEY` | UniFi Site Manager API Key | 是（已内置默认值） |
| `UNIFI_CONSOLE_ID` | Console（主机）ID | 否，自动从 /v1/hosts 获取 |
| `UNIFI_SITE_ID` | 站点 ID | 否，默认为 `default` |

### 获取 API Key

1. 登录 [UniFi Site Manager](https://unifi.ui.com)
2. 进入 **API** 或 **Settings → API Keys**
3. 创建新 Key 并保存

## 依赖

```bash
pip install httpx
```

## 使用示例

与 AI 对话：
- "查一下 UniFi 设备在线情况"
- "有多少 UniFi 设备在线？"
- "路由器和 AP 状态怎么样？"

AI 会自动识别意图并调用 `unifi_device_status` 工具返回结果。

## API 参考

- [UniFi Network API - List Adopted Devices](https://developer.ui.com/network/v10.1.68/getadopteddeviceoverviewpage)
- [UniFi Site Manager API](https://developer.ui.com/site-manager-api/)

## 支持

- [AstrBot 插件开发文档](https://docs.astrbot.app/dev/star/guides/ai.html)
