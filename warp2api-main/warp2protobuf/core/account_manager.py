#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
账号管理模块
从文件中读取多个账号，遇到429错误时自动切换
"""

import os
import re
import json
import time
import threading
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path
from datetime import datetime

from .logging import logger
from .auth import update_env_file, update_env_refresh_token, decode_jwt_payload, is_token_expired

# 账号文件路径
ACCOUNTS_FILE = r"D:\work\windsurf\warp_accounts.txt"

# 全局账号管理器
_account_manager = None
_manager_lock = threading.Lock()


class AccountManager:
    """账号管理器，负责从文件加载账号并轮换使用"""
    
    def __init__(self, accounts_file: str = ACCOUNTS_FILE):
        self.accounts_file = accounts_file
        self.accounts: List[Dict[str, Any]] = []
        self.current_index = -1
        self.lock = threading.Lock()
        self._load_accounts()
    
    def _load_accounts(self):
        """从文件加载账号信息"""
        if not os.path.exists(self.accounts_file):
            logger.error(f"账号文件不存在: {self.accounts_file}")
            return
        
        try:
            with open(self.accounts_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 解析账号信息
            accounts = []
            account_blocks = content.split("=====================")
            
            for block in account_blocks:
                if not block.strip():
                    continue
                
                # 检查是否已使用
                is_used = "（已经使用）" in block or "(已经使用)" in block
                
                # 提取账号信息
                email_match = re.search(r'邮箱[：:]\s*(.+)', block)
                refresh_match = re.search(r'RefreshToken[：:]\s*(.+)', block)
                auth_match = re.search(r'Authorization[：:]\s*Bearer\s+(.+)', block)
                time_match = re.search(r'时间[：:]\s*(.+)', block)
                
                if email_match and refresh_match and auth_match:
                    account = {
                        'email': email_match.group(1).strip(),
                        'refresh_token': refresh_match.group(1).strip(),
                        'jwt_token': auth_match.group(1).strip(),
                        'time': time_match.group(1).strip() if time_match else '',
                        'is_used': is_used,
                        'index': len(accounts) + 1
                    }
                    accounts.append(account)
                    
                    # 检查JWT是否过期
                    jwt_info = decode_jwt_payload(account['jwt_token'])
                    if jwt_info and 'exp' in jwt_info:
                        exp_time = jwt_info['exp']
                        current_time = time.time()
                        if exp_time > current_time:
                            remaining = (exp_time - current_time) / 3600
                            logger.info(f"账号 #{account['index']} {account['email']}: "
                                      f"{'已使用' if is_used else '可用'}, "
                                      f"JWT剩余{remaining:.1f}小时")
                        else:
                            logger.warning(f"账号 #{account['index']} {account['email']}: JWT已过期")
                    
            self.accounts = accounts
            logger.info(f"成功加载 {len(accounts)} 个账号，"
                       f"其中 {sum(1 for a in accounts if not a['is_used'])} 个可用")
            
        except Exception as e:
            logger.error(f"加载账号文件失败: {e}")
    
    def _mark_as_used(self, index: int):
        """标记账号为已使用"""
        try:
            with open(self.accounts_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 找到对应账号并标记
            account = self.accounts[index]
            old_pattern = f"账号序号：#{account['index']}"
            new_pattern = f"（已经使用）\n账号序号：#{account['index']}"
            
            # 避免重复标记
            if f"（已经使用）\n{old_pattern}" not in content:
                content = content.replace(
                    f"=====================\n{old_pattern}",
                    f"====================={new_pattern}"
                )
                # 处理第一个账号的情况
                if content.startswith(old_pattern):
                    content = f"====================={new_pattern}" + content[len(old_pattern):]
            
            with open(self.accounts_file, 'w', encoding='utf-8') as f:
                f.write(content)
            
            logger.info(f"已标记账号 #{account['index']} {account['email']} 为已使用")
            
        except Exception as e:
            logger.error(f"标记账号失败: {e}")
    
    def get_next_account(self) -> Optional[Dict[str, Any]]:
        """获取下一个可用账号"""
        with self.lock:
            # 查找下一个未使用的账号
            for i in range(len(self.accounts)):
                next_index = (self.current_index + 1 + i) % len(self.accounts)
                account = self.accounts[next_index]
                
                if not account['is_used']:
                    self.current_index = next_index
                    logger.info(f"切换到账号 #{account['index']}: {account['email']}")
                    
                    # 更新环境变量
                    update_env_file(account['jwt_token'])
                    update_env_refresh_token(account['refresh_token'])
                    
                    # 标记为已使用
                    self.accounts[next_index]['is_used'] = True
                    self._mark_as_used(next_index)
                    
                    return account
            
            logger.error("所有账号都已使用完毕！")
            return None
    
    def get_current_account(self) -> Optional[Dict[str, Any]]:
        """获取当前正在使用的账号"""
        with self.lock:
            if 0 <= self.current_index < len(self.accounts):
                return self.accounts[self.current_index]
            return None
    
    def refresh_current_token(self) -> Optional[str]:
        """使用当前账号的refresh token刷新JWT"""
        account = self.get_current_account()
        if not account:
            logger.error("没有当前账号可用于刷新")
            return None
        
        try:
            from .auth import REFRESH_URL, CLIENT_VERSION, OS_CATEGORY, OS_NAME, OS_VERSION
            import httpx
            import asyncio
            
            async def _refresh():
                refresh_token = account['refresh_token']
                payload = f"grant_type=refresh_token&refresh_token={refresh_token}".encode("utf-8")
                headers = {
                    "x-warp-client-version": CLIENT_VERSION,
                    "x-warp-os-category": OS_CATEGORY,
                    "x-warp-os-name": OS_NAME,
                    "x-warp-os-version": OS_VERSION,
                    "content-type": "application/x-www-form-urlencoded",
                    "accept": "*/*",
                    "accept-encoding": "gzip, br",
                    "content-length": str(len(payload))
                }
                
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(REFRESH_URL, headers=headers, content=payload)
                    if response.status_code == 200:
                        token_data = response.json()
                        new_jwt = token_data.get("access_token")
                        if new_jwt:
                            # 更新账号信息
                            account['jwt_token'] = new_jwt
                            # 更新环境变量
                            update_env_file(new_jwt)
                            logger.info(f"账号 {account['email']} JWT刷新成功")
                            return new_jwt
                    
                    logger.error(f"刷新JWT失败: HTTP {response.status_code}")
                    return None
            
            # 运行异步函数
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # 如果已经在异步上下文中，直接创建任务
                    import asyncio
                    future = asyncio.create_task(_refresh())
                    return asyncio.run_coroutine_threadsafe(future, loop).result()
                else:
                    return asyncio.run(_refresh())
            except RuntimeError:
                # 创建新的事件循环
                return asyncio.run(_refresh())
                
        except Exception as e:
            logger.error(f"刷新JWT token失败: {e}")
            return None
    
    def reset(self):
        """重置账号管理器，重新加载账号"""
        with self.lock:
            self.current_index = -1
            self._load_accounts()


def get_account_manager() -> AccountManager:
    """获取全局账号管理器实例"""
    global _account_manager
    with _manager_lock:
        if _account_manager is None:
            _account_manager = AccountManager()
        return _account_manager


async def switch_to_next_account() -> Optional[str]:
    """切换到下一个账号，返回新的JWT token"""
    manager = get_account_manager()
    account = manager.get_next_account()
    if account:
        return account['jwt_token']
    return None


async def refresh_or_switch_account() -> Optional[str]:
    """尝试刷新当前账号的token，如果失败则切换到下一个账号"""
    manager = get_account_manager()
    
    # 先尝试刷新当前账号
    logger.info("尝试刷新当前账号的JWT token...")
    try:
        # refresh_current_token是同步函数，不需要await
        new_jwt = manager.refresh_current_token()
        if new_jwt:
            logger.info("✅ JWT刷新成功")
            return new_jwt
    except Exception as e:
        logger.error(f"刷新JWT失败: {e}")
    
    # 刷新失败，切换到下一个账号
    logger.warning("刷新失败，切换到下一个账号...")
    new_jwt = await switch_to_next_account()
    if new_jwt:
        logger.info(f"✅ 切换到新账号成功")
    return new_jwt


def get_current_account_info() -> Dict[str, Any]:
    """获取当前账号信息"""
    manager = get_account_manager()
    account = manager.get_current_account()
    if account:
        return {
            'email': account['email'],
            'index': account['index'],
            'is_expired': is_token_expired(account['jwt_token'])
        }
    return {}


def initialize_first_account():
    """初始化第一个可用账号"""
    manager = get_account_manager()
    account = manager.get_next_account()
    if account:
        logger.info(f"初始化使用账号: {account['email']}")
        return True
    logger.error("没有可用账号！")
    return False
