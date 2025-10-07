#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
刷新JWT Token
"""

import sys
import os
import asyncio

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from warp2protobuf.core.auth import refresh_jwt_token, update_env_file, decode_jwt_payload
from warp2protobuf.core.logging import logger

async def main():
    """刷新JWT Token"""
    print("="*60)
    print("刷新 JWT Token")
    print("="*60)
    
    try:
        print("🔄 正在刷新JWT Token...")
        new_jwt = await refresh_jwt_token()
        
        if new_jwt:
            print(f"✅ JWT Token刷新成功!")
            print(f"📝 新Token前50字符: {new_jwt[:50]}...")
            
            # 解析新token信息
            jwt_info = decode_jwt_payload(new_jwt)
            if jwt_info:
                import time
                from datetime import datetime
                exp_time = jwt_info.get('exp', 0)
                exp_str = datetime.fromtimestamp(exp_time).strftime("%Y-%m-%d %H:%M:%S")
                time_left = exp_time - time.time()
                
                print(f"⏰ 新Token过期时间: {exp_str}")
                print(f"⏱️ 有效期: {time_left/60:.1f} 分钟")
                print(f"📧 邮箱: {jwt_info.get('email', 'N/A')}")
            
            # 更新环境变量文件
            print("\n📝 正在更新 .env 文件...")
            update_env_file('WARP_JWT', new_jwt)
            print("✅ .env 文件已更新")
            
            print("\n💡 请重启服务以使用新Token")
            print("   运行: py start.py")
            
        else:
            print("❌ JWT Token刷新失败!")
            print("\n可能的解决方案：")
            print("1. 检查Refresh Token是否有效")
            print("2. 从账号文件加载新账号")
            print("   运行: py check_parallel_status.py")
            
    except Exception as e:
        logger.error(f"刷新失败: {e}")
        print(f"\n❌ 错误: {e}")
        print("\n建议：")
        print("1. 检查网络连接")
        print("2. 检查代理设置")
        print("3. 从账号文件加载新账号")
    
    print("="*60)

if __name__ == "__main__":
    asyncio.run(main())
