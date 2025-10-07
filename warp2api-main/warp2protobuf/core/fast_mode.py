#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
高性能模式配置
减少日志输出，优化并发性能
"""

import os
import logging

# 性能模式开关
FAST_MODE = os.getenv("FAST_MODE", "true").lower() == "true"

def optimize_logging():
    """优化日志性能"""
    if FAST_MODE:
        # 设置更高的日志级别，减少输出
        logger = logging.getLogger('warp_api')
        
        # 控制台只显示WARNING以上
        for handler in logger.handlers:
            if isinstance(handler, logging.StreamHandler):
                handler.setLevel(logging.WARNING)
        
        # 禁用DEBUG和大部分INFO日志
        logger.setLevel(logging.WARNING)
        
        print("🚀 快速模式已启用 - 日志输出最小化")
        return True
    return False

# 是否显示详细事件
SHOW_EVENTS = os.getenv("SHOW_EVENTS", "false").lower() == "true"

# 是否显示请求详情
SHOW_REQUEST_DETAILS = os.getenv("SHOW_REQUEST_DETAILS", "false").lower() == "true"
