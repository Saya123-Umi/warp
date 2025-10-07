#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
并发API客户端模块
使用多账号并发请求Warp API
"""

from typing import Optional, Tuple
import os

from ..core.logging import logger
from .api_client import send_protobuf_to_warp_api as _original_send_protobuf
from .api_client import send_protobuf_to_warp_api_parsed as _original_send_parsed
from .api_client_parallel import send_protobuf_parallel


# 是否启用并行模式
ENABLE_PARALLEL = os.getenv("ENABLE_PARALLEL", "true").lower() == "true"
# 最大并行数
MAX_PARALLEL = int(os.getenv("MAX_PARALLEL", "10"))


async def send_protobuf_to_warp_api(
    protobuf_bytes: bytes,
    show_all_events: bool = True,
    use_concurrent: bool = None
) -> Tuple[str, Optional[str], Optional[str]]:
    """
    发送protobuf数据到Warp API
    
    Args:
        protobuf_bytes: protobuf数据
        show_all_events: 是否显示所有事件
        use_concurrent: 是否使用并发模式（None则使用环境变量配置）
    """
    # 决定是否使用并发
    if use_concurrent is None:
        use_concurrent = ENABLE_PARALLEL
    
    if use_concurrent:
        logger.info(f"🎯 使用并行模式发送请求（最大{MAX_PARALLEL}个账号）")
        try:
            # 使用新的并行模式
            result = await send_protobuf_parallel(
                protobuf_bytes,
                show_all_events
            )
            
            # result是一个元组 (response_text, conversation_id, task_id)
            if isinstance(result, tuple) and len(result) == 3:
                return result
            else:
                # 如果返回格式不对，尝试兼容处理
                logger.warning("并行模式返回格式异常，尝试兼容处理")
                return str(result), None, None
        except Exception as e:
            logger.error(f"并行模式失败，降级到单账号模式: {e}")
            # 降级到普通模式
            return await _original_send_protobuf(protobuf_bytes, show_all_events)
    else:
        # 使用原始的单账号模式
        return await _original_send_protobuf(protobuf_bytes, show_all_events)


async def send_protobuf_to_warp_api_parsed(
    protobuf_bytes: bytes,
    use_concurrent: bool = None
) -> Tuple[str, Optional[str], Optional[str], list]:
    """
    发送protobuf数据到Warp API并获取解析后的事件
    
    Args:
        protobuf_bytes: protobuf数据
        use_concurrent: 是否使用并发模式（None则使用环境变量配置）
    """
    # 决定是否使用并行
    if use_concurrent is None:
        use_concurrent = ENABLE_PARALLEL
    
    if use_concurrent:
        logger.info(f"使用并行模式发送解析请求（最大{MAX_PARALLEL}个账号）")
        try:
            # 使用并行模式，但解析版本目前还是单账号
            # TODO: 实现解析版本的并行模式
            logger.info("解析版本暂时使用单账号模式")
            return await _original_send_parsed(protobuf_bytes)
                
        except Exception as e:
            logger.error(f"解析请求失败: {e}")
            # 返回错误信息
            return str(e), None, None, []
    else:
        # 使用原始的单账号模式
        return await _original_send_parsed(protobuf_bytes)
