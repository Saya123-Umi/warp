#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
静音版日志配置 - 减少输出
"""
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

# 从环境变量控制日志级别
LOG_LEVEL = os.getenv("OPENAI_LOG_LEVEL", "WARNING").upper()
ENABLE_CONSOLE = os.getenv("OPENAI_CONSOLE_LOG", "false").lower() == "true"

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

_logger = logging.getLogger("protobuf2openai")
_logger.setLevel(getattr(logging, LOG_LEVEL, logging.WARNING))

# 清除现有处理器
for h in _logger.handlers[:]:
    _logger.removeHandler(h)

# 文件处理器（始终启用，但级别可控）
file_handler = RotatingFileHandler(
    LOG_DIR / "openai_compat.log", 
    maxBytes=5*1024*1024, 
    backupCount=3, 
    encoding="utf-8"
)
file_handler.setLevel(logging.INFO)  # 文件中保留INFO级别

# 控制台处理器（可选）
if ENABLE_CONSOLE:
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, LOG_LEVEL, logging.WARNING))
    
    # 简化的格式
    console_fmt = logging.Formatter('%(levelname)s: %(message)s')
    console_handler.setFormatter(console_fmt)
    _logger.addHandler(console_handler)

# 文件格式（详细）
file_fmt = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s')
file_handler.setFormatter(file_fmt)
_logger.addHandler(file_handler)

logger = _logger

# 启动时的单次提示
if LOG_LEVEL == "WARNING":
    print("🤫 OpenAI兼容服务：静音模式（只显示警告和错误）")
elif LOG_LEVEL == "ERROR":
    print("🔇 OpenAI兼容服务：超静音模式（只显示错误）")
