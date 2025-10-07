#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
账号管理器改进版
支持Firebase JWT刷新和智能重试
"""

import os
import asyncio
from typing import Optional
from .account_manager import get_account_manager, switch_to_next_account
from .firebase_auth import refresh_firebase_token
from .auth import decode_jwt_payload, update_env_file
from .logging import logger
from dotenv import load_dotenv


async def smart_refresh_or_switch() -> Optional[str]:
    """
    智能刷新或切换账号
    1. 先尝试用Firebase刷新当前JWT
    2. 如果失败，切换到下一个账号
    """
    # 加载环境变量
    load_dotenv(override=True)
    
    # 获取当前的JWT和Refresh Token
    current_jwt = os.getenv("WARP_JWT")
    refresh_token = os.getenv("WARP_REFRESH_TOKEN")
    
    # 如果有Refresh Token，先尝试Firebase刷新
    if refresh_token:
        logger.info("🔄 尝试使用Firebase刷新JWT...")
        try:
            result = await refresh_firebase_token(refresh_token)
            if result and result.get("access_token"):
                new_jwt = result["access_token"]
                
                # 验证新JWT
                jwt_info = decode_jwt_payload(new_jwt)
                if jwt_info:
                    import time
                    exp_time = jwt_info.get('exp', 0)
                    if exp_time > time.time():
                        # JWT有效，保存到环境变量
                        update_env_file(new_jwt)
                        logger.info(f"✅ Firebase刷新成功，JWT剩余 {(exp_time - time.time())/60:.1f} 分钟")
                        return new_jwt
        except Exception as e:
            logger.error(f"Firebase刷新失败: {e}")
    
    # Firebase刷新失败，尝试从账号管理器获取
    logger.warning("Firebase刷新失败，尝试切换账号...")
    manager = get_account_manager()
    
    # 尝试刷新当前账号（使用旧的刷新逻辑作为备份）
    try:
        new_jwt = manager.refresh_current_token()
        if new_jwt:
            logger.info("✅ 账号管理器刷新成功")
            return new_jwt
    except Exception as e:
        logger.error(f"账号管理器刷新失败: {e}")
    
    # 所有刷新都失败，切换到下一个账号
    logger.warning("所有刷新失败，切换到下一个账号...")
    new_jwt = await switch_to_next_account()
    
    if new_jwt:
        logger.info(f"✅ 切换到新账号成功")
        # 获取新账号的信息
        account = manager.get_current_account()
        if account:
            logger.info(f"   邮箱: {account.get('email', 'N/A')}")
            # 更新环境变量
            update_env_file(new_jwt)
            if account.get('refresh_token'):
                from dotenv import set_key
                set_key('.env', 'WARP_REFRESH_TOKEN', account['refresh_token'])
    else:
        logger.error("❌ 没有可用账号了！")
    
    return new_jwt


async def auto_retry_on_error(func, *args, **kwargs):
    """
    自动重试装饰器
    遇到401/429错误自动刷新/切换账号并重试
    """
    max_retries = 5
    
    for retry in range(max_retries):
        try:
            # 执行函数
            result = await func(*args, **kwargs)
            return result
        except Exception as e:
            error_msg = str(e)
            
            # 检查是否是401或429错误
            if "401" in error_msg or "429" in error_msg:
                logger.warning(f"遇到错误 {error_msg[:100]}，尝试刷新/切换账号 ({retry+1}/{max_retries})...")
                
                # 智能刷新或切换
                new_jwt = await smart_refresh_or_switch()
                if new_jwt:
                    # 更新kwargs中的jwt参数
                    if 'jwt_token' in kwargs:
                        kwargs['jwt_token'] = new_jwt
                    # 短暂等待
                    await asyncio.sleep(0.5)
                    continue
                else:
                    logger.error("无法获取新的JWT")
            
            # 如果不是401/429，或者是最后一次重试，抛出异常
            if retry == max_retries - 1:
                raise
            
            # 其他错误，等待后重试
            await asyncio.sleep(1)
    
    raise Exception(f"所有重试失败")
