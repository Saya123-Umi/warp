#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能账号池管理
支持动态加载新账号，轮换使用，不永久标记
"""

import os
import re
import time
import json
import asyncio
import random
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime, timedelta
import threading
from collections import deque

from .logging import logger
from .auth import decode_jwt_payload, is_token_expired

# 账号文件路径
ACCOUNTS_FILE = r"D:\work\windsurf\warp_accounts.txt"

# 账号状态
class AccountStatus:
    AVAILABLE = "available"      # 可用
    IN_USE = "in_use"           # 正在使用
    RATE_LIMITED = "rate_limited" # 被限流（429） - 永久不再使用
    EXPIRED = "expired"          # JWT过期


class SmartAccountPool:
    """智能账号池"""
    
    def __init__(self):
        self.accounts: List[Dict[str, Any]] = []
        self.account_status: Dict[str, str] = {}  # email -> status
        self.account_last_429: Dict[str, float] = {}  # email -> timestamp
        self.lock = threading.Lock()
        self.last_reload_time = 0
        self.reload_interval = 10  # 每10秒重新加载一次文件
        
    def _parse_accounts_file(self) -> List[Dict[str, Any]]:
        """解析账号文件"""
        if not os.path.exists(ACCOUNTS_FILE):
            return []
        
        try:
            with open(ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
                content = f.read()
            
            accounts = []
            account_blocks = content.split("=====================")
            
            for block in account_blocks:
                if not block.strip():
                    continue
                
                # 提取账号信息
                email_match = re.search(r'邮箱[：:]\s*(.+)', block)
                refresh_match = re.search(r'RefreshToken[：:]\s*(.+)', block)
                auth_match = re.search(r'Authorization[：:]\s*Bearer\s+(.+)', block)
                
                if email_match and refresh_match and auth_match:
                    account = {
                        'email': email_match.group(1).strip(),
                        'refresh_token': refresh_match.group(1).strip(),
                        'jwt_token': auth_match.group(1).strip(),
                    }
                    
                    # 检查JWT状态
                    jwt_info = decode_jwt_payload(account['jwt_token'])
                    if jwt_info and 'exp' in jwt_info:
                        account['exp_time'] = jwt_info['exp']
                        account['is_expired'] = jwt_info['exp'] < time.time()
                    else:
                        account['exp_time'] = 0
                        account['is_expired'] = True
                    
                    accounts.append(account)
            
            return accounts
            
        except Exception as e:
            logger.error(f"解析账号文件失败: {e}")
            return []
    
    def reload_accounts(self, force=False):
        """重新加载账号（检测新账号）"""
        current_time = time.time()
        
        # 检查是否需要重新加载
        if not force and (current_time - self.last_reload_time) < self.reload_interval:
            return False
        
        with self.lock:
            new_accounts = self._parse_accounts_file()
            
            # 找出新增的账号
            existing_emails = {acc['email'] for acc in self.accounts}
            added_count = 0
            
            for account in new_accounts:
                if account['email'] not in existing_emails:
                    self.accounts.append(account)
                    # 新账号默认可用
                    self.account_status[account['email']] = AccountStatus.AVAILABLE
                    added_count += 1
            
            self.last_reload_time = current_time
            
            if added_count > 0:
                logger.info(f"🆕 检测到 {added_count} 个新账号加入账号池")
                logger.info(f"📊 账号池总数: {len(self.accounts)}")
            
            return added_count > 0
    
    def get_available_accounts(self, count: int = 5) -> List[Dict[str, Any]]:
        """获取可用账号（智能选择）"""
        # 先尝试重新加载，获取新账号
        self.reload_accounts()
        
        with self.lock:
            available = []
            current_time = time.time()
            
            # 筛选可用账号
            for account in self.accounts:
                email = account['email']
                status = self.account_status.get(email, AccountStatus.AVAILABLE)
                
                # 跳过过期的
                if account.get('is_expired', False):
                    self.account_status[email] = AccountStatus.EXPIRED
                    continue
                
                # 跳过正在使用的
                if status == AccountStatus.IN_USE:
                    continue
                
                # 429限流状态 - 永久不再使用
                if status == AccountStatus.RATE_LIMITED:
                    continue  # 永远跳过429的账号
                
                if status == AccountStatus.AVAILABLE:
                    available.append(account)
                    if len(available) >= count:
                        break
            
            # 如果可用账号不足，尝试强制重新加载
            if len(available) < count:
                logger.warning(f"可用账号不足 ({len(available)}/{count})，尝试强制重新加载...")
                self.reload_accounts(force=True)
                
                # 再次尝试获取
                for account in self.accounts:
                    if account not in available:
                        email = account['email']
                        status = self.account_status.get(email, AccountStatus.AVAILABLE)
                        if status == AccountStatus.AVAILABLE and not account.get('is_expired', False):
                            available.append(account)
                            if len(available) >= count:
                                break
            
            # 标记为正在使用
            for account in available:
                self.account_status[account['email']] = AccountStatus.IN_USE
            
            logger.info(f"🎯 从账号池获取 {len(available)} 个账号")
            return available
    
    def mark_account_used(self, email: str):
        """标记账号为已使用（但可以再次使用）"""
        with self.lock:
            # 不是永久标记，只是改回可用状态
            if email in self.account_status:
                self.account_status[email] = AccountStatus.AVAILABLE
                logger.debug(f"账号 {email} 使用完毕，状态改为可用")
    
    def mark_account_rate_limited(self, email: str):
        """标记账号被限流（429）- 永久不再使用"""
        with self.lock:
            self.account_status[email] = AccountStatus.RATE_LIMITED
            self.account_last_429[email] = time.time()
            logger.warning(f"❌ 账号 {email} 被限流(429)，永久停用！")
            
            # 在文件中标记为已使用
            self._mark_in_file(email)
    
    def _mark_in_file(self, email: str):
        """在文件中标记账号为已使用"""
        try:
            with open(ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 找到该邮箱对应的块并标记
            blocks = content.split('=====================')
            new_blocks = []
            
            for block in blocks:
                if email in block:
                    # 如果还没有标记，添加标记
                    if '（已经使用' not in block and '账号序号' in block:
                        # 在块的开头添加标记
                        block = '（已经使用 - 429限流）\n' + block.lstrip()
                new_blocks.append(block)
            
            # 重新组装文件内容
            new_content = '====================='.join(new_blocks)
            
            with open(ACCOUNTS_FILE, 'w', encoding='utf-8') as f:
                f.write(new_content)
                
            logger.info(f"已在文件中标记 {email} 为429限流")
        except Exception as e:
            logger.error(f"标记文件失败: {e}")
    
    def get_status(self) -> Dict[str, int]:
        """获取账号池状态"""
        with self.lock:
            status_count = {
                AccountStatus.AVAILABLE: 0,
                AccountStatus.IN_USE: 0,
                AccountStatus.RATE_LIMITED: 0,
                AccountStatus.EXPIRED: 0
            }
            
            for email, status in self.account_status.items():
                status_count[status] = status_count.get(status, 0) + 1
            
            return {
                'total': len(self.accounts),
                'available': status_count[AccountStatus.AVAILABLE],
                'in_use': status_count[AccountStatus.IN_USE],
                'rate_limited': status_count[AccountStatus.RATE_LIMITED],  # 429永久停用
                'expired': status_count[AccountStatus.EXPIRED]
            }


# 全局账号池
_account_pool: Optional[SmartAccountPool] = None
_pool_lock = threading.Lock()


def get_account_pool() -> SmartAccountPool:
    """获取全局账号池实例"""
    global _account_pool
    with _pool_lock:
        if _account_pool is None:
            _account_pool = SmartAccountPool()
            _account_pool.reload_accounts(force=True)
        return _account_pool


async def get_accounts_for_concurrent(count: int = 5) -> List[Dict[str, Any]]:
    """为并发请求获取账号"""
    pool = get_account_pool()
    accounts = pool.get_available_accounts(count)
    
    if not accounts:
        logger.error("❌ 账号池中没有可用账号！")
        # 最后尝试强制重新加载
        pool.reload_accounts(force=True)
        accounts = pool.get_available_accounts(count)
    
    return accounts


def release_accounts(accounts: List[Dict[str, Any]]):
    """释放使用完的账号"""
    pool = get_account_pool()
    for account in accounts:
        pool.mark_account_used(account['email'])


def mark_rate_limited(email: str):
    """标记账号被限流"""
    pool = get_account_pool()
    pool.mark_account_rate_limited(email)


def get_pool_status() -> Dict[str, int]:
    """获取账号池状态"""
    pool = get_account_pool()
    return pool.get_status()
