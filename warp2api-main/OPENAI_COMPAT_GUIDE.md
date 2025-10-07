# OpenAI兼容服务器说明

## 🎯 作用

OpenAI兼容服务器（`openai_compat.py`）是一个**协议转换层**，让支持OpenAI API的应用可以使用Warp。

### 架构

```
ChatGPT客户端/应用
        ↓
   OpenAI API格式请求
        ↓
OpenAI兼容服务 (端口8010)
        ↓
   转换为Warp格式
        ↓
 Warp Bridge服务 (端口8000)
        ↓
     Warp API
```

## 📋 功能

1. **协议转换**: 将OpenAI的 `/v1/chat/completions` 格式转为Warp格式
2. **流式输出**: 支持SSE（Server-Sent Events）流式响应
3. **模型兼容**: 提供 `/v1/models` 端点，返回可用模型列表

## 🚀 启动方式

### 方式1：使用启动器（推荐）
```bash
py start_openai.py
# 选择1 - 静音版（最少日志）
```

### 方式2：直接启动静音版
```bash
py openai_compat_quiet.py
```

### 方式3：正常版（有日志）
```bash
py openai_compat.py
```

## ⚙️ 配置

在 `.env` 文件中：

```env
# OpenAI兼容服务配置
HOST=0.0.0.0              # 监听地址
PORT=8010                  # 监听端口
WARP_BRIDGE_URL=http://127.0.0.1:8000  # 主服务地址

# 日志控制
OPENAI_LOG_LEVEL=WARNING   # ERROR/WARNING/INFO
OPENAI_CONSOLE_LOG=false   # 是否输出到控制台
ENABLE_SSE_LOG=false       # SSE事件日志
```

## 🔇 日志问题

### 为什么日志多？
- 默认记录每个SSE事件
- 日志级别设置为INFO
- 同时输出到控制台和文件

### 解决方案
1. **使用静音版**: `py openai_compat_quiet.py`
2. **调整日志级别**: 设置 `OPENAI_LOG_LEVEL=ERROR`
3. **关闭控制台**: 设置 `OPENAI_CONSOLE_LOG=false`

## 📡 API端点

| 端点 | 方法 | 说明 |
|-----|------|-----|
| `/healthz` | GET | 健康检查 |
| `/v1/models` | GET | 获取模型列表 |
| `/v1/chat/completions` | POST | 对话接口（OpenAI格式） |

## 💡 使用场景

适用于：
- ChatGPT桌面客户端
- OpenAI SDK
- 任何支持OpenAI API的应用

## 🔍 调试

如需调试，可以临时开启日志：
```bash
# 设置环境变量
set OPENAI_LOG_LEVEL=INFO
set OPENAI_CONSOLE_LOG=true
set ENABLE_SSE_LOG=true

# 启动服务
py openai_compat.py
```

## ❓ 常见问题

**Q: 需要同时启动两个服务吗？**
A: 是的，需要先启动主服务（端口8000），再启动OpenAI兼容服务（端口8010）

**Q: 如何减少日志输出？**
A: 使用静音版 `openai_compat_quiet.py` 或设置 `OPENAI_LOG_LEVEL=ERROR`

**Q: 支持哪些模型？**
A: 自动转换，支持所有Warp支持的模型

**Q: 流式输出卡顿？**
A: 检查 `SSE_BUFFER_SIZE=1` 设置，值越小越快
