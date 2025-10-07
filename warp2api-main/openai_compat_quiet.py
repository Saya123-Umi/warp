#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenAI兼容服务器 - 静音版
减少日志输出，提高性能
"""

from __future__ import annotations

import os
import sys
import asyncio

# 强制使用静音日志
os.environ["OPENAI_LOG_LEVEL"] = os.getenv("OPENAI_LOG_LEVEL", "WARNING")
os.environ["OPENAI_CONSOLE_LOG"] = os.getenv("OPENAI_CONSOLE_LOG", "false")
os.environ["ENABLE_SSE_LOG"] = "false"

# 替换日志模块
import protobuf2openai.logging
import protobuf2openai.logging_quiet
sys.modules['protobuf2openai.logging'] = protobuf2openai.logging_quiet

from protobuf2openai.app import app  # FastAPI app


if __name__ == "__main__":
    import uvicorn
    
    print("="*60)
    print("🚀 OpenAI兼容服务器 - 静音版")
    print("="*60)
    print(f"📍 地址: http://{os.getenv('HOST', '127.0.0.1')}:{os.getenv('PORT', '8010')}")
    print(f"🔇 日志级别: {os.getenv('OPENAI_LOG_LEVEL', 'WARNING')}")
    print("📝 端点:")
    print("   GET  /healthz              - 健康检查")
    print("   GET  /v1/models            - 模型列表")
    print("   POST /v1/chat/completions  - 对话接口")
    print("="*60)
    print("💡 提示：设置环境变量控制日志")
    print("   OPENAI_LOG_LEVEL=ERROR     - 只显示错误")
    print("   OPENAI_LOG_LEVEL=WARNING   - 显示警告和错误（默认）")
    print("   OPENAI_LOG_LEVEL=INFO      - 显示所有信息（调试用）")
    print("   OPENAI_CONSOLE_LOG=true    - 启用控制台输出")
    print("="*60)
    
    # 刷新JWT（静默）
    try:
        from warp2protobuf.core.auth import refresh_jwt_if_needed as _refresh_jwt
        asyncio.run(_refresh_jwt())
    except Exception:
        pass
    
    # 启动服务器
    uvicorn.run(
        app,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8010")),
        log_level="warning",  # uvicorn也设置为warning
        access_log=False,  # 关闭访问日志
    )
