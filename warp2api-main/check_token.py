#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查JWT Token状态
"""

import sys
import os
import time
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from warp2protobuf.core.auth import decode_jwt_payload, get_jwt_token

def check_token_status():
    """检查当前JWT token状态"""
    print("="*60)
    print("JWT Token 状态检查")
    print("="*60)
    
    # 获取token
    token = get_jwt_token()
    refresh_token = os.getenv('WARP_REFRESH_TOKEN')
    
    if not token:
        print("❌ 未找到JWT Token！")
        if refresh_token:
            print("✅ 但找到Refresh Token，可以刷新")
        return False
    
    print(f"✅ Token存在")
    print(f"📝 Token前50字符: {token[:50]}...")
    
    # 解码token
    info = decode_jwt_payload(token)
    if not info:
        print("❌ 无法解码Token！")
        return False
    
    # 获取时间信息
    exp_time = info.get('exp', 0)
    iat_time = info.get('iat', 0)
    current_time = time.time()
    
    # 转换为可读时间
    exp_str = datetime.fromtimestamp(exp_time).strftime("%Y-%m-%d %H:%M:%S")
    iat_str = datetime.fromtimestamp(iat_time).strftime("%Y-%m-%d %H:%M:%S")
    current_str = datetime.fromtimestamp(current_time).strftime("%Y-%m-%d %H:%M:%S")
    
    print(f"\n📅 时间信息：")
    print(f"   签发时间: {iat_str}")
    print(f"   过期时间: {exp_str}")
    print(f"   当前时间: {current_str}")
    
    # 检查是否过期
    is_expired = exp_time < current_time
    time_left = exp_time - current_time
    
    if is_expired:
        print(f"\n❌ Token已过期！已过期 {abs(time_left):.0f} 秒")
        if refresh_token:
            print("💡 可以使用Refresh Token刷新")
            print("   运行: py refresh_jwt.py")
    else:
        print(f"\n✅ Token有效！剩余 {time_left:.0f} 秒 ({time_left/60:.1f} 分钟)")
    
    # 显示用户信息
    print(f"\n👤 用户信息：")
    print(f"   用户ID: {info.get('user_id', 'N/A')}")
    print(f"   邮箱: {info.get('email', 'N/A')}")
    
    print("\n" + "="*60)
    
    return not is_expired


if __name__ == "__main__":
    is_valid = check_token_status()
    
    if not is_valid:
        print("\n建议操作：")
        print("1. 如果有Refresh Token，运行: py refresh_jwt.py")
        print("2. 从账号文件加载新账号: py reset_accounts.py")
        print("3. 检查账号池状态: py check_parallel_status.py")
    
    sys.exit(0 if is_valid else 1)
