#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
快速并发API客户端
使用连接池优化并发性能
"""
import httpx
import os
import time
from typing import Optional, Any, Dict
import asyncio

from ..core.logging import logger
from ..core.protobuf_utils import protobuf_to_dict
from ..core.auth import get_valid_jwt
from ..core.http_pool import pooled_client
from ..config.settings import WARP_URL as CONFIG_WARP_URL


async def send_protobuf_to_warp_api_fast(
    protobuf_bytes: bytes, 
    show_all_events: bool = True,
    jwt_token: Optional[str] = None
) -> tuple[str, Optional[str], Optional[str]]:
    """
    快速版本的API请求（使用连接池）
    
    Args:
        protobuf_bytes: protobuf数据
        show_all_events: 是否显示所有事件
        jwt_token: JWT token
    """
    start_time = time.time()
    
    try:
        warp_url = CONFIG_WARP_URL
        
        # 使用提供的token或获取默认的
        if jwt_token:
            jwt = jwt_token
        else:
            jwt = await get_valid_jwt()
        
        headers = {
            "accept": "text/event-stream",
            "content-type": "application/x-protobuf", 
            "x-warp-client-version": "v0.2025.08.06.08.12.stable_02",
            "x-warp-os-category": "Windows",
            "x-warp-os-name": "Windows", 
            "x-warp-os-version": "11 (26100)",
            "authorization": f"Bearer {jwt}",
            "content-length": str(len(protobuf_bytes)),
        }
        
        conversation_id = None
        task_id = None
        complete_response = []
        event_count = 0
        
        # 使用连接池中的客户端
        async with pooled_client() as client:
            logger.debug(f"使用池化客户端发送请求 (jwt_token={'provided' if jwt_token else 'default'})")
            
            async with client.stream("POST", warp_url, headers=headers, content=protobuf_bytes) as response:
                if response.status_code != 200:
                    error_text = await response.aread()
                    error_content = error_text.decode('utf-8') if error_text else "No error content"
                    
                    # 如果是429且没有传入jwt_token，则抛出异常让上层处理
                    if response.status_code == 429 and not jwt_token:
                        logger.warning(f"收到429错误（单账号模式）")
                    
                    elapsed = time.time() - start_time
                    logger.error(f"HTTP {response.status_code} 错误，耗时 {elapsed:.2f}秒")
                    return f"❌ Error (HTTP {response.status_code}): {error_content[:100]}", None, None
                
                # 处理SSE流
                import re as _re
                def _parse_payload_bytes(data_str: str):
                    s = _re.sub(r"\s+", "", data_str or "")
                    if not s:
                        return None
                    if _re.fullmatch(r"[0-9a-fA-F]+", s or ""):
                        try:
                            return bytes.fromhex(s)
                        except Exception:
                            pass
                    pad = "=" * ((4 - (len(s) % 4)) % 4)
                    try:
                        import base64 as _b64
                        return _b64.urlsafe_b64decode(s + pad)
                    except Exception:
                        try:
                            return _b64.b64decode(s + pad)
                        except Exception:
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
                    
                    if (line.strip() == "") and current_data:
                        raw_bytes = _parse_payload_bytes(current_data)
                        current_data = ""
                        if raw_bytes is None:
                            continue
                        
                        try:
                            event_data = protobuf_to_dict(raw_bytes, "warp.multi_agent.v1.ResponseEvent")
                            event_count += 1
                            
                            # 提取文本内容
                            if "init" in event_data:
                                init_data = event_data["init"]
                                conversation_id = init_data.get("conversation_id", conversation_id)
                                task_id = init_data.get("task_id", task_id)
                            
                            def _get(d: Dict[str, Any], *names: str) -> Any:
                                for n in names:
                                    if isinstance(d, dict) and n in d:
                                        return d[n]
                                return None
                            
                            client_actions = _get(event_data, "client_actions", "clientActions")
                            if isinstance(client_actions, dict):
                                actions = _get(client_actions, "actions", "Actions") or []
                                for action in actions:
                                    append_data = _get(action, "append_to_message_content", "appendToMessageContent")
                                    if isinstance(append_data, dict):
                                        message = append_data.get("message", {})
                                        agent_output = _get(message, "agent_output", "agentOutput") or {}
                                        text_content = agent_output.get("text", "")
                                        if text_content:
                                            complete_response.append(text_content)
                                    
                                    messages_data = _get(action, "add_messages_to_task", "addMessagesToTask")
                                    if isinstance(messages_data, dict):
                                        messages = messages_data.get("messages", [])
                                        for message in messages:
                                            if _get(message, "agent_output", "agentOutput") is not None:
                                                agent_output = _get(message, "agent_output", "agentOutput") or {}
                                                text_content = agent_output.get("text", "")
                                                if text_content:
                                                    complete_response.append(text_content)
                        except Exception:
                            continue
                
                full_response = "".join(complete_response)
                elapsed = time.time() - start_time
                
                logger.debug(f"请求完成，耗时 {elapsed:.2f}秒，响应长度 {len(full_response)} 字符")
                
                if full_response:
                    return full_response, conversation_id, task_id
                else:
                    return "Warning: No response content received", conversation_id, task_id
                    
    except asyncio.CancelledError:
        elapsed = time.time() - start_time
        logger.debug(f"请求被取消，耗时 {elapsed:.2f}秒")
        raise
    except Exception as e:
        elapsed = time.time() - start_time
        logger.error(f"请求异常 {type(e).__name__}: {str(e)[:100]}，耗时 {elapsed:.2f}秒")
        raise
