#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Firebase Authentication for Warp
基于HAR文件逆向的正确实现
"""

import httpx
import asyncio
import json
import os
from typing import Optional
from ..core.logging import logger

# Firebase配置（从HAR文件提取）
FIREBASE_API_KEY = "AIzaSyBdy3O3S9hrdayLJxJ7mriBR4qgUaUygAs"
FIREBASE_TOKEN_URL = "https://securetoken.googleapis.com/v1/token"
FIREBASE_SIGNIN_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithEmailLink"


async def refresh_firebase_token(refresh_token: str) -> Optional[dict]:
    """
    使用Firebase Refresh Token刷新JWT
    这是基于HAR文件逆向的正确实现
    
    Args:
        refresh_token: Firebase格式的refresh token (AMf-开头)
        
    Returns:
        包含新JWT的字典或None
    """
    try:
        url = f"{FIREBASE_TOKEN_URL}?key={FIREBASE_API_KEY}"
        
        # 构建请求体（Firebase标准格式）
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }
        
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json"
        }
        
        # 转换为form格式
        form_data = f"grant_type=refresh_token&refresh_token={refresh_token}"
        
        # 静默处理，不打印日志
        pass
        
        # 使用代理（根据用户配置）
        proxy = "http://127.0.0.1:7897" if os.getenv("USE_PROXY", "true").lower() == "true" else None
        
        # httpx使用proxy参数（单数）
        client_params = {
            "timeout": 30.0,
            "trust_env": True,
            "verify": False  # 代理可能需要
        }
        if proxy:
            client_params["proxy"] = proxy
            
        async with httpx.AsyncClient(**client_params) as client:
            response = await client.post(
                url,
                content=form_data.encode('utf-8'),
                headers=headers
            )
            
            if response.status_code == 200:
                result = response.json()
                # 静默处理，不打印成功日志
                
                # Firebase返回格式
                return {
                    "access_token": result.get("id_token"),  # Firebase用id_token作为access token
                    "refresh_token": result.get("refresh_token"),
                    "expires_in": result.get("expires_in", 3600),
                    "token_type": result.get("token_type", "Bearer"),
                    "user_id": result.get("user_id")
                }
            else:
                error_text = response.text
                # 静默处理失败，不打印错误
                pass
                
                # 分析错误
                try:
                    error_data = response.json()
                    error_message = error_data.get("error", {}).get("message", "Unknown error")
                    if "TOKEN_EXPIRED" in error_message:
                        logger.error("Refresh Token已过期，需要重新登录")
                    elif "INVALID_REFRESH_TOKEN" in error_message:
                        logger.error("Refresh Token无效")
                except:
                    pass
                    
                return None
                
    except Exception:
        # 静默处理异常
        return None


async def test_refresh_token(refresh_token: str) -> bool:
    """
    测试Refresh Token是否有效
    
    Args:
        refresh_token: 要测试的refresh token
        
    Returns:
        是否有效
    """
    result = await refresh_firebase_token(refresh_token)
    return result is not None


async def get_new_jwt_from_refresh(refresh_token: str) -> Optional[str]:
    """
    从Refresh Token获取新的JWT
    
    Args:
        refresh_token: Firebase refresh token
        
    Returns:
        新的JWT token或None
    """
    result = await refresh_firebase_token(refresh_token)
    if result:
        return result.get("access_token")
    return None


# 兼容旧接口
async def refresh_jwt_with_firebase(refresh_token: str) -> Optional[str]:
    """
    使用Firebase机制刷新JWT（兼容接口）
    """
    return await get_new_jwt_from_refresh(refresh_token)
