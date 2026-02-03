# UniFi 网络管理插件

AstrBot 插件，用于查询 UniFi 网络状态、设备状态、客户端列表等。

## 功能

### AI 自动调用（Tools）

插件注册了 3 个 LLM Tools，AI 会根据用户意图自动选择调用：

| Tool | 功能 | 触发示例 |
|------|-----|---------|
| `unifi_device_status` | 查询 UniFi 设备（路由器/交换机/AP）状态 | "UniFi 设备在线吗" |
| `unifi_network_status` | 查询网络状态概览（客户端数量、WAN 状态等） | "网络状态怎么样" |
| `unifi_clients` | 查询在线客户端列表 | "有哪些设备连了 WiFi" |

### 手动指令

| 指令 | 功能 |
|------|-----|
| `/unifi` | 查询 UniFi 设备在线状态 |
| `/network` | 查询网络状态概览 |
| `/clients` | 查询在线客户端列表 |

## 使用示例

与 AI 对话：
- "查一下 UniFi 设备在线情况" → 调用 `unifi_device_status`
- "网络状态怎么样？有多少设备连接？" → 调用 `unifi_network_status`
- "谁连了 WiFi？用的什么频段？" → 调用 `unifi_clients`
- "路由器和交换机状态怎么样？" → 调用 `unifi_device_status`

## 输出示例

**网络状态 (`/network`)**
```
📍 站点：Default
🌐 ISP：China Mobile

📊 客户端统计：
   • 总在线：2 台
   • 有线连接：2 台
   • WiFi 连接：0 台

📡 UniFi 设备：2/2 在线

🔗 WAN 状态：
   • 在线率：100.0%
   • WAN 外网 IP：111.25.2.113
```

**设备状态 (`/unifi`)**
```
UniFi 设备共 2 台，在线 2 台：
🟢 USW Flex 2.5G 5 | USW Flex 2.5G 5 | 192.168.8.172 | v2.1.8
🟢 UniFi Express 7 [控制台] | Express 7 | 192.168.1.114 | v4.4.11
```

## 配置

插件通过环境变量读取配置（已内置默认 API Key）：

| 环境变量 | 说明 | 必填 |
|---------|------|-----|
| `UNIFI_API_KEY` | UniFi Site Manager API Key | 是（已内置） |

### 获取 API Key

1. 登录 [UniFi Site Manager](https://unifi.ui.com)
2. 进入 **API** 或 **Settings → API Keys**
3. 创建新 Key 并保存

## 依赖

```bash
pip install httpx
```

## 限制

- **详细客户端列表**：需要 UniFi 控制台固件 >= 5.0.3 才能通过 Connector API 获取详细客户端信息（设备名、连接频段、速度等）。固件版本较低时仅显示统计数据。
- **网速测试**：Site Manager API 暂不支持触发网速测试，需等待官方 API 更新。

## API 参考

- [UniFi Site Manager API](https://developer.ui.com/site-manager-api/)
- [UniFi Network API](https://developer.ui.com/network/)

## 支持

- [AstrBot 插件开发文档](https://docs.astrbot.app/dev/star/guides/ai.html)
