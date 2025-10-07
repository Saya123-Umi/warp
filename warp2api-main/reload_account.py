#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从账号文件重新加载一个新账号
"""

import sys
import os
import asyncio

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from warp2protobuf.core.parallel_pool import get_parallel_pool
from warp2protobuf.core.auth import decode_jwt_payload

def reload_account():
    """重新加载一个账号"""
    print("="*60)
    print("重新加载账号")
    print("="*60)
    
    # 获取账号池
    pool = get_parallel_pool()
    
    # 获取一个新账号
    print("\n🔄 正在获取新账号...")
    account = pool.get_account()
    
    if account:
        print(f"✅ 获取到新账号: {account['email']}")
        
        # 获取JWT token
        jwt_token = account['jwt_token']
        refresh_token = account['refresh_token']
        
        # 解析JWT信息
        jwt_info = decode_jwt_payload(jwt_token)
        if jwt_info:
            import time
            from datetime import datetime
            exp_time = jwt_info.get('exp', 0)
            current_time = time.time()
            
            if exp_time > current_time:
                exp_str = datetime.fromtimestamp(exp_time).strftime("%Y-%m-%d %H:%M:%S")
                time_left = exp_time - current_time
                
                print(f"\n📊 账号信息：")
                print(f"   邮箱: {account['email']}")
                print(f"   过期时间: {exp_str}")
                print(f"   剩余时间: {time_left/60:.1f} 分钟")
                
                # 更新环境变量
                print("\n📝 正在更新 .env 文件...")
                env_file = '.env'
                # 直接写入环境变量
                os.environ['WARP_JWT'] = jwt_token
                os.environ['WARP_REFRESH_TOKEN'] = refresh_token
                
                # 尝试更新.env文件
                try:
                    from dotenv import set_key
                    set_key(env_file, 'WARP_JWT', jwt_token)
                    set_key(env_file, 'WARP_REFRESH_TOKEN', refresh_token)
                    print("✅ .env 文件已更新")
                except:
                    print("⚠️ .env文件更新失败，但环境变量已设置")
                
                print("\n✨ 成功加载新账号！")
                print("💡 请重启服务以使用新账号")
                print("   运行: py start.py")
            else:
                print(f"⚠️ 该账号的JWT已过期，尝试获取下一个...")
                # 递归调用获取下一个
                return reload_account()
        else:
            print("❌ 无法解析JWT token")
    else:
        print("❌ 没有可用账号！")
        print("\n建议：")
        print("1. 检查账号文件: D:\\work\\windsurf\\warp_accounts.txt")
        print("2. 添加更多账号")
        print("3. 运行: py check_parallel_status.py 查看状态")
    
    print("="*60)

if __name__ == "__main__":
    reload_account()
