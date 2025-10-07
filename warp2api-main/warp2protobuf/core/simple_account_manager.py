#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简化版账号管理器
从指定文件顺序读取账号，无并发
"""

import os
import re
import asyncio
from typing import Optional, Dict, List
from threading import Lock
from datetime import datetime
from ..core.logging import logger
from ..core.auth import decode_jwt_payload, update_env_file
from dotenv import set_key

# 账号文件路径
ACCOUNT_FILE = r"D:\work\windsurf\warp_accounts.txt"

class SimpleAccountManager:
    """简化版账号管理器"""
    
    def __init__(self):
        self.lock = Lock()
        self.accounts: List[Dict] = []
        self.current_index = -1
        self.used_indices = set()  # 已使用的账号索引
        self._load_accounts()
    
    def _load_accounts(self):
        """从文件加载账号"""
        if not os.path.exists(ACCOUNT_FILE):
            logger.error(f"账号文件不存在: {ACCOUNT_FILE}")
            return
        
        try:
            with open(ACCOUNT_FILE, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 解析账号格式
            accounts = []
            pattern = r'账号序号：#(\d+)\s*\n邮箱：([^\n]+)\s*\nRefreshToken：([^\n]+)\s*\nAuthorization：([^\n]+)'
            matches = re.findall(pattern, content)
            
            for match in matches:
                index, email, refresh_token, auth = match
                # 提取JWT token
                jwt_token = auth.replace('Bearer ', '').strip()
                
                # 验证JWT是否过期
                jwt_info = decode_jwt_payload(jwt_token)
                if jwt_info:
                    import time
                    exp_time = jwt_info.get('exp', 0)
                    is_expired = exp_time <= time.time()
                    
                    accounts.append({
                        'index': int(index),
                        'email': email.strip(),
                        'refresh_token': refresh_token.strip(),
                        'jwt_token': jwt_token,
                        'expired': is_expired,
                        'exp_time': exp_time
                    })
                    
                    status = "已过期" if is_expired else "有效"
                    logger.info(f"加载账号 #{index}: {email} ({status})")
            
            self.accounts = accounts
            logger.info(f"✅ 成功加载 {len(accounts)} 个账号")
            
        except Exception as e:
            logger.error(f"加载账号文件失败: {e}")
    
    def get_next_unused_account(self) -> Optional[Dict]:
        """获取下一个未使用的账号"""
        with self.lock:
            # 查找第一个未使用的账号
            for i, account in enumerate(self.accounts):
                if i not in self.used_indices:
                    # 标记为已使用
                    self.used_indices.add(i)
                    self.current_index = i
                    
                    # 静默切换，只记录简单信息
                    logger.debug(f"切换账号 #{account['index']} ({len(self.used_indices)}/{len(self.accounts)})")
                    
                    # 更新环境变量
                    try:
                        update_env_file(account['jwt_token'])
                        if account.get('refresh_token'):
                            set_key('.env', 'WARP_REFRESH_TOKEN', account['refresh_token'])
                    except Exception as e:
                        logger.error(f"更新环境变量失败: {e}")
                    
                    return account
            
            # 所有账号都已使用
            logger.error(f"❌ 所有账号都已使用 ({len(self.used_indices)}/{len(self.accounts)})")
            return None
    
    def mark_current_as_failed(self):
        """标记当前账号为失败（可选）"""
        with self.lock:
            if 0 <= self.current_index < len(self.accounts):
                account = self.accounts[self.current_index]
                logger.warning(f"⚠️ 标记账号 #{account['index']} 为失败: {account['email']}")
    
    def reset(self):
        """重置所有标记，重新开始"""
        with self.lock:
            self.used_indices.clear()
            self.current_index = -1
            logger.info("🔄 重置所有账号标记")
    
    def get_status(self) -> Dict:
        """获取状态"""
        with self.lock:
            return {
                'total': len(self.accounts),
                'used': len(self.used_indices),
                'available': len(self.accounts) - len(self.used_indices),
                'current_index': self.current_index,
                'current_email': self.accounts[self.current_index]['email'] if 0 <= self.current_index < len(self.accounts) else None
            }


# 全局实例
_manager: Optional[SimpleAccountManager] = None
_manager_lock = Lock()

def get_simple_manager() -> SimpleAccountManager:
    """获取全局管理器实例"""
    global _manager
    with _manager_lock:
        if _manager is None:
            _manager = SimpleAccountManager()
        return _manager


async def get_next_account() -> Optional[str]:
    """获取下一个未使用的账号的JWT"""
    manager = get_simple_manager()
    account = manager.get_next_unused_account()
    if account:
        return account['jwt_token']
    return None


async def handle_429_error() -> Optional[str]:
    """处理429错误，获取新账号（静默处理）"""
    # 静默处理，不打印警告
    return await get_next_account()


async def handle_401_error() -> Optional[str]:
    """处理401错误，尝试刷新或获取新账号（静默处理）"""
    # 静默处理，不打印警告
    
    # 先尝试Firebase刷新（如果有refresh token）
    manager = get_simple_manager()
    current_account = None
    
    with manager.lock:
        if 0 <= manager.current_index < len(manager.accounts):
            current_account = manager.accounts[manager.current_index]
    
    if current_account and current_account.get('refresh_token'):
        try:
            from ..core.firebase_auth import refresh_firebase_token
            result = await refresh_firebase_token(current_account['refresh_token'])
            if result and result.get("access_token"):
                new_jwt = result["access_token"]
                # 静默处理，不打印成功日志
                
                # 更新账号信息
                with manager.lock:
                    manager.accounts[manager.current_index]['jwt_token'] = new_jwt
                
                # 更新环境变量
                update_env_file(new_jwt)
                return new_jwt
        except Exception:
            pass  # 静默处理异常
    
    # 刷新失败，静默获取新账号
    return await get_next_account()


def get_account_status() -> Dict:
    """获取账号状态"""
    manager = get_simple_manager()
    return manager.get_status()


def reset_accounts():
    """重置所有账号标记"""
    manager = get_simple_manager()
    manager.reset()
