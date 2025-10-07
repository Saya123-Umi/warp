#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
并行账号池管理
保持固定并发数，429后自动补充新账号
每个账号只使用一次
"""

import os
import re
import asyncio
import threading
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime
import time

from .logging import logger

# 账号文件路径
ACCOUNTS_FILE = r"D:\work\windsurf\warp_accounts.txt"

# 最大并发数
MAX_PARALLEL = 10


class ParallelAccountPool:
    """并行账号池 - 保持固定并发数"""
    
    def __init__(self):
        self.lock = threading.Lock()
        self.active_accounts: Dict[str, Dict[str, Any]] = {}  # email -> account_info
        self.used_emails: set = set()  # 已使用的邮箱集合
        self.file_lock = threading.Lock()
        
    def _parse_accounts_file(self) -> List[Dict[str, Any]]:
        """解析账号文件，只返回未标记的账号"""
        if not os.path.exists(ACCOUNTS_FILE):
            return []
        
        try:
            with open(ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
                content = f.read()
            
            accounts = []
            account_blocks = content.split("=====================")
            
            for i, block in enumerate(account_blocks):
                if not block.strip():
                    continue
                
                # 跳过已标记的账号
                if "（已经使用" in block or "(已经使用" in block:
                    continue
                
                # 提取账号信息
                email_match = re.search(r'邮箱[：:]\s*(.+)', block)
                refresh_match = re.search(r'RefreshToken[：:]\s*(.+)', block)
                auth_match = re.search(r'Authorization[：:]\s*Bearer\s+(.+)', block)
                
                if email_match and refresh_match and auth_match:
                    email = email_match.group(1).strip()
                    
                    # 检查是否已经在内存中标记为使用过
                    if email in self.used_emails:
                        continue
                    
                    account = {
                        'email': email,
                        'refresh_token': refresh_match.group(1).strip(),
                        'jwt_token': auth_match.group(1).strip(),
                        'block_index': i  # 记录块索引，用于标记
                    }
                    accounts.append(account)
            
            return accounts
            
        except Exception as e:
            logger.error(f"解析账号文件失败: {e}")
            return []
    
    def _mark_as_used(self, email: str):
        """在文件中标记账号为已使用"""
        with self.file_lock:
            try:
                with open(ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # 找到该邮箱对应的块并标记
                blocks = content.split('=====================')
                new_blocks = []
                
                for block in blocks:
                    if email in block and '（已经使用' not in block and '账号序号' in block:
                        # 在块的开头添加标记
                        block = '（已经使用）\n' + block.lstrip()
                        logger.info(f"✍️ 标记账号 {email} 为已使用")
                    new_blocks.append(block)
                
                # 重新组装文件内容
                new_content = '====================='.join(new_blocks)
                
                with open(ACCOUNTS_FILE, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                    
            except Exception as e:
                logger.error(f"标记文件失败: {e}")
    
    def get_account(self) -> Optional[Dict[str, Any]]:
        """获取一个可用账号并立即标记"""
        with self.lock:
            # 获取所有未使用的账号
            available_accounts = self._parse_accounts_file()
            
            if not available_accounts:
                logger.warning("❌ 没有可用账号了！")
                return None
            
            # 取第一个可用账号
            account = available_accounts[0]
            email = account['email']
            
            # 立即标记为已使用
            self.used_emails.add(email)
            self._mark_as_used(email)
            
            # 加入活跃账号池
            self.active_accounts[email] = account
            
            logger.info(f"📤 分配账号: {email} (剩余可用: {len(available_accounts) - 1})")
            return account
    
    def get_multiple_accounts(self, count: int) -> List[Dict[str, Any]]:
        """获取多个账号"""
        accounts = []
        for i in range(count):
            account = self.get_account()
            if account:
                accounts.append(account)
            else:
                break
        
        if len(accounts) < count:
            logger.warning(f"⚠️ 只获取到 {len(accounts)}/{count} 个账号")
        
        return accounts
    
    def remove_account(self, email: str):
        """从活跃池中移除账号（429或完成）"""
        with self.lock:
            if email in self.active_accounts:
                del self.active_accounts[email]
                logger.debug(f"🗑️ 从活跃池移除账号: {email}")
    
    def get_active_count(self) -> int:
        """获取当前活跃账号数"""
        with self.lock:
            return len(self.active_accounts)
    
    def get_available_count(self) -> int:
        """获取剩余可用账号数"""
        available = self._parse_accounts_file()
        return len(available)


# 全局并行池
_parallel_pool: Optional[ParallelAccountPool] = None
_pool_lock = threading.Lock()


def get_parallel_pool() -> ParallelAccountPool:
    """获取全局并行池实例"""
    global _parallel_pool
    with _pool_lock:
        if _parallel_pool is None:
            _parallel_pool = ParallelAccountPool()
        return _parallel_pool


class ParallelRequestManager:
    """并行请求管理器 - 保持固定并发数"""
    
    def __init__(self, max_parallel: int = MAX_PARALLEL):
        self.max_parallel = max_parallel
        self.pool = get_parallel_pool()
        self.active_tasks: Dict[str, asyncio.Task] = {}  # email -> task
        self.lock = asyncio.Lock()
        
    async def maintain_parallel_requests(
        self,
        request_func,
        request_queue: asyncio.Queue,
        result_queue: asyncio.Queue
    ):
        """
        维持固定并发数的请求
        
        Args:
            request_func: 请求函数
            request_queue: 请求队列
            result_queue: 结果队列
        """
        
        async def worker(account: Dict[str, Any]):
            """工作协程"""
            email = account['email']
            try:
                while True:
                    # 从队列获取请求
                    try:
                        request_data = await asyncio.wait_for(
                            request_queue.get(), 
                            timeout=0.1
                        )
                    except asyncio.TimeoutError:
                        # 队列空了，检查是否还需要继续
                        if request_queue.empty():
                            break
                        continue
                    
                    # 执行请求
                    try:
                        logger.info(f"🚀 [{email}] 处理请求")
                        result = await request_func(
                            request_data,
                            jwt_token=account['jwt_token'],
                            refresh_token=account['refresh_token']  # 传递refresh token
                        )
                        
                        # 成功，放入结果队列
                        await result_queue.put((True, result, email))
                        logger.info(f"✅ [{email}] 请求成功")
                        
                    except Exception as e:
                        error_msg = str(e)
                        if "429" in error_msg:
                            logger.warning(f"⚠️ [{email}] 遇到429限流")
                            # 429错误，需要更换账号
                            await result_queue.put((False, "429", email))
                            break  # 退出此worker
                        else:
                            logger.error(f"❌ [{email}] 请求失败: {error_msg[:100]}")
                            await result_queue.put((False, error_msg, email))
                    
                    finally:
                        request_queue.task_done()
                        
            finally:
                # 移除账号
                self.pool.remove_account(email)
                async with self.lock:
                    if email in self.active_tasks:
                        del self.active_tasks[email]
                logger.debug(f"🔚 [{email}] Worker结束")
        
        # 初始化：获取初始账号
        initial_accounts = self.pool.get_multiple_accounts(self.max_parallel)
        if not initial_accounts:
            raise Exception("没有可用账号启动并行请求")
        
        logger.info(f"🎯 启动 {len(initial_accounts)} 个并行Worker")
        
        # 启动初始workers
        async with self.lock:
            for account in initial_accounts:
                email = account['email']
                task = asyncio.create_task(worker(account))
                self.active_tasks[email] = task
        
        # 监控并维持并发数
        while not request_queue.empty() or len(self.active_tasks) > 0:
            # 检查是否需要补充worker
            async with self.lock:
                current_count = len(self.active_tasks)
                
                if current_count < self.max_parallel and not request_queue.empty():
                    # 需要补充
                    need_count = self.max_parallel - current_count
                    new_accounts = self.pool.get_multiple_accounts(need_count)
                    
                    for account in new_accounts:
                        email = account['email']
                        logger.info(f"➕ 补充新Worker: {email}")
                        task = asyncio.create_task(worker(account))
                        self.active_tasks[email] = task
                
                # 清理已完成的tasks
                completed = []
                for email, task in self.active_tasks.items():
                    if task.done():
                        completed.append(email)
                
                for email in completed:
                    del self.active_tasks[email]
            
            # 短暂等待
            await asyncio.sleep(0.5)
        
        # 等待所有任务完成
        async with self.lock:
            if self.active_tasks:
                await asyncio.gather(*self.active_tasks.values(), return_exceptions=True)
        
        logger.info("✨ 所有并行请求完成")
    
    async def execute_batch_parallel(
        self,
        request_func,
        requests: List[Any],
        max_parallel: Optional[int] = None
    ) -> List[Tuple[bool, Any, str]]:
        """
        批量并行执行请求
        
        Args:
            request_func: 请求函数
            requests: 请求列表
            max_parallel: 最大并发数
            
        Returns:
            [(success, result/error, used_email), ...]
        """
        if max_parallel:
            self.max_parallel = max_parallel
        
        # 创建队列
        request_queue = asyncio.Queue()
        result_queue = asyncio.Queue()
        
        # 填充请求队列
        for req in requests:
            await request_queue.put(req)
        
        logger.info(f"📋 准备处理 {len(requests)} 个请求，最大并发: {self.max_parallel}")
        
        # 启动并行处理
        await self.maintain_parallel_requests(
            request_func,
            request_queue,
            result_queue
        )
        
        # 收集结果
        results = []
        while not result_queue.empty():
            result = await result_queue.get()
            results.append(result)
        
        logger.info(f"📊 处理完成: 成功 {sum(1 for r in results if r[0])}/{len(results)}")
        
        return results
