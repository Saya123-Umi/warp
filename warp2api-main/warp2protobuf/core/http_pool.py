#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HTTP连接池管理
为并发请求提供共享的httpx客户端池
"""

import httpx
import asyncio
import os
from typing import Optional, List
from contextlib import asynccontextmanager

from .logging import logger

# 全局客户端池
_client_pool: List[httpx.AsyncClient] = []
_pool_lock = asyncio.Lock()
_pool_initialized = False

# 连接池配置
POOL_SIZE = int(os.getenv("HTTP_POOL_SIZE", "10"))  # 连接池大小
USE_HTTP2 = os.getenv("USE_HTTP2", "false").lower() == "true"  # 是否使用HTTP/2


class HTTPClientPool:
    """HTTP客户端连接池"""
    
    def __init__(self, pool_size: int = POOL_SIZE):
        self.pool_size = pool_size
        self.clients: List[httpx.AsyncClient] = []
        self.available: List[httpx.AsyncClient] = []
        self.lock = asyncio.Lock()
        self.initialized = False
        
    async def initialize(self):
        """初始化连接池"""
        if self.initialized:
            return
            
        async with self.lock:
            if self.initialized:
                return
                
            logger.info(f"初始化HTTP连接池，大小: {self.pool_size}, HTTP/2: {USE_HTTP2}")
            
            verify_opt = True
            insecure_env = os.getenv("WARP_INSECURE_TLS", "").lower()
            if insecure_env in ("1", "true", "yes"):
                verify_opt = False
                logger.warning("TLS verification disabled for connection pool")
            
            # 创建多个客户端
            for i in range(self.pool_size):
                client = httpx.AsyncClient(
                    http2=USE_HTTP2,  # 可配置是否使用HTTP/2
                    timeout=httpx.Timeout(60.0),
                    verify=verify_opt,
                    trust_env=True,
                    limits=httpx.Limits(
                        max_keepalive_connections=5,  # 保持连接数
                        max_connections=10,  # 最大连接数
                        keepalive_expiry=30.0  # 连接保持时间
                    )
                )
                self.clients.append(client)
                self.available.append(client)
                logger.debug(f"创建客户端 #{i+1}")
            
            self.initialized = True
            logger.info(f"HTTP连接池初始化完成")
    
    async def acquire(self) -> httpx.AsyncClient:
        """获取一个可用的客户端"""
        if not self.initialized:
            await self.initialize()
        
        # 等待获取可用客户端
        while True:
            async with self.lock:
                if self.available:
                    client = self.available.pop(0)
                    logger.debug(f"获取客户端，剩余可用: {len(self.available)}")
                    return client
            
            # 没有可用客户端，等待一下
            await asyncio.sleep(0.1)
    
    async def release(self, client: httpx.AsyncClient):
        """释放客户端回池"""
        async with self.lock:
            if client in self.clients and client not in self.available:
                self.available.append(client)
                logger.debug(f"释放客户端，可用数: {len(self.available)}")
    
    @asynccontextmanager
    async def get_client(self):
        """上下文管理器方式获取客户端"""
        client = await self.acquire()
        try:
            yield client
        finally:
            await self.release(client)
    
    async def close(self):
        """关闭所有客户端"""
        async with self.lock:
            logger.info("关闭HTTP连接池...")
            for client in self.clients:
                await client.aclose()
            self.clients.clear()
            self.available.clear()
            self.initialized = False


# 全局连接池实例
_global_pool: Optional[HTTPClientPool] = None


def get_http_pool() -> HTTPClientPool:
    """获取全局HTTP连接池"""
    global _global_pool
    if _global_pool is None:
        _global_pool = HTTPClientPool()
    return _global_pool


async def get_pooled_client() -> httpx.AsyncClient:
    """获取池化的客户端"""
    pool = get_http_pool()
    return await pool.acquire()


async def release_pooled_client(client: httpx.AsyncClient):
    """释放池化的客户端"""
    pool = get_http_pool()
    await pool.release(client)


@asynccontextmanager
async def pooled_client():
    """上下文管理器方式使用池化客户端"""
    pool = get_http_pool()
    async with pool.get_client() as client:
        yield client
