#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
并行API客户端
10个请求并行执行，每个请求独立账号
"""

from typing import Optional, List, Tuple, Any
import asyncio
import os

from ..core.logging import logger
from ..core.parallel_pool import ParallelRequestManager
from .api_client_auto_refresh import send_protobuf_auto_refresh

# 并行配置
MAX_PARALLEL = int(os.getenv("MAX_PARALLEL", "10"))
ENABLE_PARALLEL = os.getenv("ENABLE_PARALLEL", "true").lower() == "true"


async def send_protobuf_parallel(
    protobuf_bytes: bytes,
    show_all_events: bool = False
) -> tuple[str, Optional[str], Optional[str]]:
    """
    并行模式发送请求
    使用多个账号同时处理同一个请求，返回第一个成功的
    
    Args:
        protobuf_bytes: protobuf数据
        show_all_events: 是否显示所有事件
    """
    if not ENABLE_PARALLEL:
        # 禁用并行模式，使用单账号
        from .api_client import send_protobuf_to_warp_api
        return await send_protobuf_to_warp_api(protobuf_bytes, show_all_events)
    
    logger.info(f"🎯 并行模式：使用最多 {MAX_PARALLEL} 个账号同时请求")
    
    # 创建并行管理器
    manager = ParallelRequestManager(max_parallel=MAX_PARALLEL)
    
    # 创建多个相同的请求（因为要用多个账号试）
    requests = [protobuf_bytes] * MAX_PARALLEL
    
    # 包装请求函数，支持Firebase自动刷新
    async def request_wrapper(data, jwt_token=None, refresh_token=None):
        return await send_protobuf_auto_refresh(data, jwt_token, refresh_token, show_all_events)
    
    try:
        # 执行批量并行请求
        results = await manager.execute_batch_parallel(
            request_wrapper,
            requests,
            max_parallel=MAX_PARALLEL
        )
        
        # 找第一个成功的结果
        for success, result, email in results:
            if success:
                logger.info(f"✅ 请求成功，使用账号: {email}")
                return result
        
        # 都失败了
        logger.error("❌ 所有并行请求都失败了")
        error_messages = [str(err)[:100] for _, err, _ in results if not _]
        return f"All parallel requests failed: {'; '.join(error_messages[:3])}", None, None
        
    except Exception as e:
        logger.error(f"并行请求异常: {e}")
        return f"Parallel request error: {str(e)}", None, None


async def send_batch_requests_parallel(
    requests_data: List[bytes],
    max_parallel: int = MAX_PARALLEL
) -> List[Tuple[bool, Any, str]]:
    """
    批量并行发送不同的请求
    
    Args:
        requests_data: 请求数据列表
        max_parallel: 最大并发数
        
    Returns:
        [(success, result, used_email), ...]
    """
    logger.info(f"📦 批量并行模式：处理 {len(requests_data)} 个请求")
    
    # 创建并行管理器
    manager = ParallelRequestManager(max_parallel=max_parallel)
    
    # 包装请求函数，支持Firebase自动刷新
    async def request_wrapper(data, jwt_token=None, refresh_token=None):
        return await send_protobuf_auto_refresh(data, jwt_token, refresh_token, False)
    
    # 执行批量请求
    results = await manager.execute_batch_parallel(
        request_wrapper,
        requests_data,
        max_parallel=max_parallel
    )
    
    success_count = sum(1 for r in results if r[0])
    logger.info(f"📊 批量完成: {success_count}/{len(results)} 成功")
    
    return results
