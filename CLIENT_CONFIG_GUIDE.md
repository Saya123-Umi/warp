# Warp2API 客户端配置指南

## 📍 服务地址
- **OpenAI兼容API**: http://localhost:8010
- **完整Base URL**: http://localhost:8010/v1

## 🔑 配置信息

### 1. **NextChat / ChatGPT-Next-Web**
```
接口地址: http://localhost:8010
API Key: sk-warp (随便填)
模型: auto 或其他可用模型
```

### 2. **OpenAI Python SDK**
```python
from openai import OpenAI

client = OpenAI(
    api_key="sk-warp",  # 随便填
    base_url="http://localhost:8010/v1"
)

response = client.chat.completions.create(
    model="auto",
    messages=[
        {"role": "user", "content": "你好"}
    ]
)

print(response.choices[0].message.content)
```

### 3. **Cursor / Continue / 其他IDE插件**
```json
{
  "provider": "openai",
  "model": "auto",
  "api_base": "http://localhost:8010/v1",
  "api_key": "sk-warp"
}
```

### 4. **ChatBox / Lobe Chat 等桌面应用**
```
API提供商: OpenAI
API地址: http://localhost:8010/v1
API密钥: sk-warp
模型: auto
```

### 5. **curl 测试**
```bash
curl http://localhost:8010/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer sk-warp" \
  -d '{
    "model": "auto",
    "messages": [
      {"role": "user", "content": "你好"}
    ]
  }'
```

## 📋 可用模型列表

运行以下命令查看所有可用模型：
```bash
curl http://localhost:8010/v1/models
```

常用模型：
- `auto` - 自动选择（推荐）
- `claude-4-sonnet` - Claude 4 Sonnet
- `o1` - OpenAI o1系列
- `gemini-flash` - Google Gemini Flash
- 等等...

## 🌐 外网访问配置

如果需要从其他设备访问，请：

1. 确保防火墙允许端口8010
2. 将配置中的 `localhost` 替换为服务器的IP地址
   - 例如：`http://192.168.1.100:8010/v1`

## 🔒 安全提示

- API Key可以随便填写（服务内部使用JWT token认证）
- 如果暴露在公网，建议配置反向代理（如Nginx）并启用HTTPS
- 定期更换`.env`文件中的JWT token

## ⚙️ 高级配置

### 修改监听地址和端口
编辑 `.env` 文件：
```env
HOST=0.0.0.0    # 监听所有网卡，允许外部访问
PORT=8010       # 修改为其他端口
```

### 环境变量
- `WARP_JWT`: 必填，Warp账号的JWT token
- `WARP_BRIDGE_URL`: Warp Bridge服务地址（默认：http://127.0.0.1:8000）
- `HOST`: 监听地址（默认：0.0.0.0）
- `PORT`: 监听端口（默认：8010）

## 📞 问题排查

### 服务无法连接
```bash
# 检查服务是否运行
curl http://localhost:8010/v1/models

# 查看服务日志
# 日志会直接输出在启动服务的终端
```

### Token过期
编辑 `.env` 文件，更新 `WARP_JWT` 的值，然后重启服务：
```powershell
Stop-Process -Name python -Force
py start.py
```

## 🎯 完整启动命令

```powershell
cd d:\work\warp_2api\warp2api-main
py start.py
```

服务启动后会同时运行：
- Warp Bridge服务 (端口8000) - 后台服务
- OpenAI兼容API (端口8010) - 对外提供API接口
