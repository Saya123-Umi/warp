#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动刷新API客户端
基于Firebase正确实现，处理401错误
"""
import httpx
import os
import time
from typing import Optional, Any, Dict
import asyncio

from ..core.logging import logger
from ..core.protobuf_utils import protobuf_to_dict
from ..config.settings import WARP_URL as CONFIG_WARP_URL
from ..core.http_pool import pooled_client
from ..core.fast_mode import FAST_MODE
from ..core.firebase_auth import refresh_firebase_token
from ..core.auth import decode_jwt_payload


async def send_protobuf_auto_refresh(
    protobuf_bytes: bytes,
    jwt_token: str,
    refresh_token: Optional[str] = None,
    show_all_events: bool = False
) -> tuple[str, Optional[str], Optional[str]]:
    """
    发送请求，支持Firebase自动刷新JWT
    处理401和429错误
    
    Args:
        protobuf_bytes: protobuf数据
        jwt_token: JWT token
        refresh_token: Firebase refresh token（用于刷新JWT）
        show_all_events: 是否显示所有事件
    """
    start_time = time.time()
    warp_url = CONFIG_WARP_URL
    current_jwt = jwt_token
    
    # 最多尝试2次（第一次失败后刷新再试）
    for attempt in range(2):
        headers = {
            "accept": "text/event-stream",
            "content-type": "application/x-protobuf", 
            "x-warp-client-version": "v0.2025.08.06.08.12.stable_02",
            "x-warp-os-category": "Windows",
            "x-warp-os-name": "Windows", 
            "x-warp-os-version": "11 (26100)",
            "authorization": f"Bearer {current_jwt}",
            "content-length": str(len(protobuf_bytes)),
        }
        
        conversation_id = None
        task_id = None
        complete_response = []
        event_count = 0
        
        try:
            async with pooled_client() as client:
                async with client.stream("POST", warp_url, headers=headers, content=protobuf_bytes) as response:
                    # 处理401错误 - JWT过期
                    if response.status_code == 401:
                        error_text = await response.aread()
                        error_content = error_text.decode('utf-8') if error_text else ""
                        
                        if attempt == 0 and refresh_token:
                            logger.warning(f"⚠️ JWT过期(401)，使用Firebase刷新...")
                            
                            # 使用Firebase机制刷新
                            result = await refresh_firebase_token(refresh_token)
                            if result and result.get("access_token"):
                                current_jwt = result["access_token"]
                                logger.info(f"✅ Firebase JWT刷新成功！")
                                continue  # 重试
                            else:
                                logger.error(f"❌ Firebase刷新失败")
                                raise Exception(f"401:JWT过期且无法刷新:{error_content[:50]}")
                        else:
                            raise Exception(f"401:Unauthorized:{error_content[:50]}")
                    
                    # 处理429错误 - 限流
                    elif response.status_code == 429:
                        error_text = await response.aread()
                        error_content = error_text.decode('utf-8') if error_text else ""
                        
                        # 429需要切换账号，不是刷新能解决的
                        raise Exception(f"429:RateLimit:{error_content[:50]}")
                    
                    elif response.status_code != 200:
                        error_text = await response.aread()
                        error_content = error_text.decode('utf-8') if error_text else ""
                        raise Exception(f"HTTP {response.status_code}: {error_content[:100]}")
                    
                    # 成功，处理响应
                    import re as _re
                    import base64 as _b64
                    
                    def _parse_payload_bytes(data_str: str):
                        s = _re.sub(r"\s+", "", data_str or "")
                        if not s:
                            return None
                        if _re.fullmatch(r"[0-9a-fA-F]+", s):
                            try:
                                return bytes.fromhex(s)
                            except:
                                pass
                        pad = "=" * ((4 - (len(s) % 4)) % 4)
                        try:
                            return _b64.urlsafe_b64decode(s + pad)
                        except:
                            try:
                                return _b64.b64decode(s + pad)
                            except:
                                return None
                    
                    current_data = ""
                    
                    async for line in response.aiter_lines():
                        if line.startswith("data:"):
                            payload = line[5:].strip()
                            if not payload:
                                continue
                            if payload == "[DONE]":
                                break
                            current_data += payload
                            continue
                        
                        if line.strip() == "" and current_data:
                            raw_bytes = _parse_payload_bytes(current_data)
                            current_data = ""
                            if raw_bytes is None:
                                continue
                            
                            try:
                                event_data = protobuf_to_dict(raw_bytes, "warp.multi_agent.v1.ResponseEvent")
                                event_count += 1
                                
                                # 静默处理事件
                                if "init" in event_data:
                                    init_data = event_data["init"]
                                    conversation_id = init_data.get("conversation_id")
                                    task_id = init_data.get("task_id")
                                
                                # 提取文本
                                def _get(d, *names):
                                    for n in names:
                                        if isinstance(d, dict) and n in d:
                                            return d[n]
                                    return None
                                
                                client_actions = _get(event_data, "client_actions", "clientActions")
                                if isinstance(client_actions, dict):
                                    actions = _get(client_actions, "actions", "Actions") or []
                                    for action in actions:
                                        # 处理append_to_message_content
                                        append_data = _get(action, "append_to_message_content", "appendToMessageContent")
                                        if isinstance(append_data, dict):
                                            message = append_data.get("message", {})
                                            agent_output = _get(message, "agent_output", "agentOutput") or {}
                                            text = agent_output.get("text", "")
                                            if text:
                                                complete_response.append(text)
                                        
                                        # 处理add_messages_to_task
                                        messages_data = _get(action, "add_messages_to_task", "addMessagesToTask")
                                        if isinstance(messages_data, dict):
                                            messages = messages_data.get("messages", [])
                                            for message in messages:
                                                agent_output = _get(message, "agent_output", "agentOutput") or {}
                                                text = agent_output.get("text", "")
                                                if text:
                                                    complete_response.append(text)
                            except:
                                continue
                    
                    elapsed = time.time() - start_time
                    full_response = "".join(complete_response)
                    
                    # 只在慢请求时记录
                    if elapsed > 3 and not FAST_MODE:
                        logger.warning(f"慢请求: {elapsed:.2f}秒, {event_count}个事件, {len(full_response)}字符")
                    
                    return full_response or "No content", conversation_id, task_id
                    
        except asyncio.CancelledError:
            raise
        except Exception as e:
            # 如果是最后一次尝试，抛出异常
            if attempt == 1 or not refresh_token or "429" in str(e):
                raise
            # 否则继续下一次尝试
            continue
    
    # 所有尝试都失败
    raise Exception("All attempts failed")
