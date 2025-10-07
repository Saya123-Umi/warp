from __future__ import annotations

import json
import uuid
from typing import Any, AsyncGenerator, Dict
import time

import httpx
from .logging import logger
from .config import BRIDGE_BASE_URL
from .helpers import _get

# 性能配置
ENABLE_SSE_LOG = False  # 关闭详细日志
BUFFER_SIZE = 3  # 缓冲区大小，积累几个字符再发送


async def stream_openai_sse_fast(packet: Dict[str, Any], completion_id: str, created_ts: int, model_id: str) -> AsyncGenerator[str, None]:
    """优化版SSE流式输出 - 更快，不吞字"""
    try:
        # 修复：初始chunk包含空content，防止吞字
        first = {
            "id": completion_id,
            "object": "chat.completion.chunk",
            "created": created_ts,
            "model": model_id,
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}}],  # 添加空content
        }
        
        if ENABLE_SSE_LOG:
            logger.info("[SSE] First chunk")
            
        yield f"data: {json.dumps(first, ensure_ascii=False)}\n\n"

        # 使用HTTP/1.1减少延迟
        timeout = httpx.Timeout(60.0)
        async with httpx.AsyncClient(
            http2=False,  # 关闭HTTP/2，使用HTTP/1.1更快
            timeout=timeout, 
            trust_env=True,
            limits=httpx.Limits(
                max_keepalive_connections=5,
                max_connections=10,
                keepalive_expiry=30
            )
        ) as client:
            
            # 文本缓冲区
            text_buffer = []
            buffer_size = 0
            last_send_time = time.time()
            
            async def flush_buffer():
                """刷新缓冲区"""
                nonlocal text_buffer, buffer_size
                if text_buffer:
                    content = "".join(text_buffer)
                    delta = {
                        "id": completion_id,
                        "object": "chat.completion.chunk",
                        "created": created_ts,
                        "model": model_id,
                        "choices": [{"index": 0, "delta": {"content": content}}],
                    }
                    text_buffer = []
                    buffer_size = 0
                    return f"data: {json.dumps(delta, ensure_ascii=False)}\n\n"
                return None
            
            response_cm = client.stream(
                "POST",
                f"{BRIDGE_BASE_URL}/api/warp/send_stream_sse",
                headers={"accept": "text/event-stream"},
                json={"json_data": packet, "message_type": "warp.multi_agent.v1.Request"},
            )
            
            async with response_cm as response:
                if response.status_code == 429:
                    # 429处理
                    try:
                        r = await client.post(f"{BRIDGE_BASE_URL}/api/auth/refresh", timeout=10.0)
                        if ENABLE_SSE_LOG:
                            logger.warning(f"[SSE] 429 -> refresh: {r.status_code}")
                    except Exception:
                        pass
                    
                    # 重试
                    response_cm2 = client.stream(
                        "POST",
                        f"{BRIDGE_BASE_URL}/api/warp/send_stream_sse",
                        headers={"accept": "text/event-stream"},
                        json={"json_data": packet, "message_type": "warp.multi_agent.v1.Request"},
                    )
                    async with response_cm2 as response2:
                        response = response2
                        if response.status_code != 200:
                            error_text = await response.aread()
                            error_content = error_text.decode("utf-8") if error_text else ""
                            raise RuntimeError(f"bridge error: {error_content[:100]}")
                
                if response.status_code != 200:
                    error_text = await response.aread()
                    error_content = error_text.decode("utf-8") if error_text else ""
                    raise RuntimeError(f"bridge error: {error_content[:100]}")
                
                current = ""
                tool_calls_emitted = False
                event_count = 0
                
                async for line in response.aiter_lines():
                    if line.startswith("data:"):
                        payload = line[5:].strip()
                        if not payload:
                            continue
                        if payload == "[DONE]":
                            break
                        current += payload
                        continue
                        
                    if (line.strip() == "") and current:
                        try:
                            ev = json.loads(current)
                        except Exception:
                            current = ""
                            continue
                        current = ""
                        event_count += 1
                        
                        event_data = (ev or {}).get("parsed_data") or {}
                        
                        # 处理客户端动作
                        client_actions = _get(event_data, "client_actions", "clientActions")
                        if isinstance(client_actions, dict):
                            actions = _get(client_actions, "actions", "Actions") or []
                            for action in actions:
                                # 处理文本追加
                                append_data = _get(action, "append_to_message_content", "appendToMessageContent")
                                if isinstance(append_data, dict):
                                    message = append_data.get("message", {})
                                    agent_output = _get(message, "agent_output", "agentOutput") or {}
                                    text_content = agent_output.get("text", "")
                                    if text_content:
                                        # 添加到缓冲区
                                        text_buffer.append(text_content)
                                        buffer_size += len(text_content)
                                        
                                        # 决定是否立即发送
                                        current_time = time.time()
                                        time_diff = current_time - last_send_time
                                        
                                        # 立即发送的条件：
                                        # 1. 缓冲区达到指定大小
                                        # 2. 超过100ms没发送
                                        # 3. 遇到换行符（段落结束）
                                        should_send = (
                                            buffer_size >= BUFFER_SIZE or
                                            time_diff > 0.1 or
                                            '\n' in text_content or
                                            '。' in text_content or
                                            '！' in text_content or
                                            '？' in text_content
                                        )
                                        
                                        if should_send:
                                            chunk = await flush_buffer()
                                            if chunk:
                                                yield chunk
                                                last_send_time = current_time
                                
                                # 处理消息添加
                                messages_data = _get(action, "add_messages_to_task", "addMessagesToTask")
                                if isinstance(messages_data, dict):
                                    messages = messages_data.get("messages", [])
                                    for message in messages:
                                        # 先刷新文本缓冲区
                                        chunk = await flush_buffer()
                                        if chunk:
                                            yield chunk
                                        
                                        # 处理工具调用
                                        tool_call = _get(message, "tool_call", "toolCall") or {}
                                        call_mcp = _get(tool_call, "call_mcp_tool", "callMcpTool") or {}
                                        if isinstance(call_mcp, dict) and call_mcp.get("name"):
                                            try:
                                                args_obj = call_mcp.get("args", {}) or {}
                                                args_str = json.dumps(args_obj, ensure_ascii=False)
                                            except Exception:
                                                args_str = "{}"
                                            
                                            tool_call_id = tool_call.get("tool_call_id") or str(uuid.uuid4())
                                            delta = {
                                                "id": completion_id,
                                                "object": "chat.completion.chunk",
                                                "created": created_ts,
                                                "model": model_id,
                                                "choices": [{
                                                    "index": 0,
                                                    "delta": {
                                                        "tool_calls": [{
                                                            "index": 0,
                                                            "id": tool_call_id,
                                                            "type": "function",
                                                            "function": {
                                                                "name": call_mcp.get("name"),
                                                                "arguments": args_str
                                                            },
                                                        }]
                                                    }
                                                }],
                                            }
                                            yield f"data: {json.dumps(delta, ensure_ascii=False)}\n\n"
                                            tool_calls_emitted = True
                                        else:
                                            # 处理消息中的文本
                                            agent_output = _get(message, "agent_output", "agentOutput") or {}
                                            text_content = agent_output.get("text", "")
                                            if text_content:
                                                # 立即发送完整消息文本
                                                delta = {
                                                    "id": completion_id,
                                                    "object": "chat.completion.chunk",
                                                    "created": created_ts,
                                                    "model": model_id,
                                                    "choices": [{"index": 0, "delta": {"content": text_content}}],
                                                }
                                                yield f"data: {json.dumps(delta, ensure_ascii=False)}\n\n"
                        
                        # 处理结束事件
                        if "finished" in event_data:
                            # 先刷新剩余缓冲区
                            chunk = await flush_buffer()
                            if chunk:
                                yield chunk
                            
                            done_chunk = {
                                "id": completion_id,
                                "object": "chat.completion.chunk",
                                "created": created_ts,
                                "model": model_id,
                                "choices": [{
                                    "index": 0,
                                    "delta": {},
                                    "finish_reason": "tool_calls" if tool_calls_emitted else "stop"
                                }],
                            }
                            yield f"data: {json.dumps(done_chunk, ensure_ascii=False)}\n\n"
                
                # 确保刷新所有剩余内容
                chunk = await flush_buffer()
                if chunk:
                    yield chunk
                
                if ENABLE_SSE_LOG:
                    logger.info(f"[SSE] Complete: {event_count} events")
                
                yield "data: [DONE]\n\n"
                
    except Exception as e:
        logger.error(f"[SSE] Error: {e}")
        error_chunk = {
            "id": completion_id,
            "object": "chat.completion.chunk",
            "created": created_ts,
            "model": model_id,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "error"}],
            "error": {"message": str(e), "type": "server_error"}
        }
        yield f"data: {json.dumps(error_chunk, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"


# 保留兼容性
stream_openai_sse = stream_openai_sse_fast
