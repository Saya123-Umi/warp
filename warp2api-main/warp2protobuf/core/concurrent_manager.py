#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
并发请求管理模块
实现多账号并发请求和竞速模式
"""

import asyncio
import time
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
import uuid

from .logging import logger
from .account_pool import get_accounts_for_concurrent, release_accounts, mark_rate_limited, get_pool_status

# 最大并发数
MAX_CONCURRENT = 5


class ConcurrentRequestManager:
    """并发请求管理器"""
    
    def __init__(self, max_concurrent: int = MAX_CONCURRENT):
        self.max_concurrent = max_concurrent
    
    async def execute_concurrent_request(
        self, 
        request_func, 
        protobuf_bytes: bytes,
        show_all_events: bool = True
    ) -> Tuple[Any, str]:
        """
        执行并发请求（竞速模式）
        
        Args:
            request_func: 请求函数
            protobuf_bytes: 请求数据
            show_all_events: 是否显示所有事件
            
        Returns:
            (结果, 使用的账号邮箱)
        """
        # 获取可用账号（使用新的账号池）
        available_accounts = await get_accounts_for_concurrent(self.max_concurrent)
        if not available_accounts:
            # 显示账号池状态
            status = get_pool_status()
            logger.error(f"账号池状态: 总数={status['total']}, 可用={status['available']}, 使用中={status['in_use']}, 限流={status['rate_limited']}, 过期={status['expired']}")
            raise Exception("没有可用账号进行并发请求")
        
        # 生成请求ID用于日志追踪
        request_id = str(uuid.uuid4())[:8]
        logger.info(f"[{request_id}] 开始并发请求，使用 {len(available_accounts)} 个账号")
        
        # 创建任务列表
        tasks = []
        task_to_account = {}
        
        for i, account in enumerate(available_accounts):
            # 为每个账号创建独立的请求任务
            task = asyncio.create_task(
                self._execute_single_request(
                    request_func,
                    protobuf_bytes,
                    account,
                    request_id,
                    i + 1,
                    show_all_events
                )
            )
            tasks.append(task)
            task_to_account[task] = account
        
        # 竞速模式：等待第一个成功的结果
        done, pending = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_COMPLETED
        )
        
        # 获取第一个完成的任务结果
        winner_task = list(done)[0]
        winner_account = task_to_account[winner_task]
        
        try:
            result = await winner_task
            if result and not isinstance(result, Exception):
                logger.info(f"[{request_id}] 账号 {winner_account['email']} 率先成功响应")
                
                # 取消其他未完成的任务
                for task in pending:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    except Exception:
                        pass
                
                # 释放使用完的账号
                release_accounts(available_accounts)
                return result, winner_account['email']
        except Exception as e:
            logger.error(f"[{request_id}] 获胜任务执行失败: {e}")
        
        # 如果第一个完成的任务失败了，继续等待其他任务
        remaining_tasks = list(pending)
        while remaining_tasks:
            done, pending = await asyncio.wait(
                remaining_tasks,
                return_when=asyncio.FIRST_COMPLETED
            )
            
            for task in done:
                try:
                    result = await task
                    if result and not isinstance(result, Exception):
                        account = task_to_account[task]
                        logger.info(f"[{request_id}] 账号 {account['email']} 成功响应")
                        
                        # 取消剩余任务
                        for t in pending:
                            t.cancel()
                            try:
                                await t
                            except:
                                pass
                        
                        # 释放使用完的账号
                        release_accounts(available_accounts)
                        return result, account['email']
                except Exception as e:
                    logger.debug(f"[{request_id}] 任务失败: {e}")
            
            remaining_tasks = list(pending)
        
        # 所有任务都失败
        logger.error(f"[{request_id}] 所有并发请求都失败了")
        # 释放账号
        release_accounts(available_accounts)
        raise Exception("所有并发请求都失败")
    
    async def _execute_single_request(
        self,
        request_func,
        protobuf_bytes: bytes,
        account: Dict[str, Any],
        request_id: str,
        task_number: int,
        show_all_events: bool
    ):
        """执行单个请求"""
        start_time = time.time()
        
        try:
            logger.debug(f"[{request_id}][任务{task_number}] 使用账号 {account['email']} 发送请求")
            
            # 使用指定账号的JWT
            result = await request_func(
                protobuf_bytes,
                jwt_token=account['jwt_token'],
                show_all_events=show_all_events
            )
            
            elapsed = time.time() - start_time
            logger.info(f"[{request_id}][任务{task_number}] 账号 {account['email']} 成功，耗时 {elapsed:.2f}秒")
            
            return result
            
        except asyncio.CancelledError:
            elapsed = time.time() - start_time
            logger.debug(f"[{request_id}][任务{task_number}] 账号 {account['email']} 被取消（已有其他成功），耗时 {elapsed:.2f}秒")
            raise
            
        except Exception as e:
            elapsed = time.time() - start_time
            logger.warning(f"[{request_id}][任务{task_number}] 账号 {account['email']} 失败: {e}，耗时 {elapsed:.2f}秒")
            # 如果是429错误，标记账号被限流
            if "429" in str(e) or "quota" in str(e).lower():
                mark_rate_limited(account['email'])
            raise


# 全局并发管理器
_concurrent_manager = None


def get_concurrent_manager(max_concurrent: int = MAX_CONCURRENT) -> ConcurrentRequestManager:
    """获取全局并发管理器实例"""
    global _concurrent_manager
    if _concurrent_manager is None:
        _concurrent_manager = ConcurrentRequestManager(max_concurrent)
    return _concurrent_manager


async def execute_with_concurrency(
    request_func,
    protobuf_bytes: bytes,
    show_all_events: bool = True
) -> Tuple[Any, str]:
    """
    使用并发模式执行请求
    
    Returns:
        (结果, 使用的账号邮箱)
    """
    manager = get_concurrent_manager()
    return await manager.execute_concurrent_request(
        request_func,
        protobuf_bytes,
        show_all_events
    )
