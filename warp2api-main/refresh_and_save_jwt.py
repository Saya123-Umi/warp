#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
刷新JWT并保存到.env文件
"""

import sys
import os
import asyncio
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from warp2protobuf.core.firebase_auth import refresh_firebase_token
from warp2protobuf.core.auth import decode_jwt_payload
from dotenv import set_key, load_dotenv

async def refresh_and_save():
    """刷新JWT并保存"""
    print("="*60)
    print("🔄 刷新JWT并保存到.env")
    print("="*60)
    
    # 加载环境变量
    load_dotenv()
    
    # 获取当前的Refresh Token
    refresh_token = os.getenv("WARP_REFRESH_TOKEN")
    if not refresh_token:
        print("❌ 未找到WARP_REFRESH_TOKEN")
        return False
    
    print(f"📝 Refresh Token: {refresh_token[:50]}...")
    
    # 使用Firebase刷新
    print("\n🔄 正在刷新JWT...")
    result = await refresh_firebase_token(refresh_token)
    
    if result and result.get("access_token"):
        new_jwt = result["access_token"]
        print(f"✅ 刷新成功！")
        print(f"📝 新JWT: {new_jwt[:50]}...")
        
        # 解析JWT信息
        jwt_info = decode_jwt_payload(new_jwt)
        if jwt_info:
            import time
            exp_time = jwt_info.get('exp', 0)
            exp_str = datetime.fromtimestamp(exp_time).strftime("%Y-%m-%d %H:%M:%S")
            time_left = exp_time - time.time()
            
            print(f"\n📊 JWT信息：")
            print(f"   邮箱: {jwt_info.get('email', 'N/A')}")
            print(f"   过期时间: {exp_str}")
            print(f"   剩余时间: {time_left/60:.1f} 分钟")
        
        # 保存到.env文件
        print(f"\n📝 正在保存到.env文件...")
        try:
            env_file = '.env'
            set_key(env_file, 'WARP_JWT', new_jwt)
            
            # 如果返回了新的refresh token，也更新它
            if result.get("refresh_token"):
                new_refresh = result["refresh_token"]
                set_key(env_file, 'WARP_REFRESH_TOKEN', new_refresh)
                print(f"✅ 也更新了Refresh Token")
            
            print(f"✅ .env文件已更新！")
            
            # 重新加载验证
            load_dotenv(override=True)
            saved_jwt = os.getenv("WARP_JWT")
            if saved_jwt == new_jwt:
                print(f"✅ 验证：新JWT已正确保存")
            else:
                print(f"⚠️ 警告：保存可能有问题")
            
            print(f"\n✨ 成功！现在可以重启服务了")
            print(f"   运行: py start.py")
            return True
            
        except Exception as e:
            print(f"❌ 保存失败: {e}")
            print(f"\n💡 您可以手动复制新JWT到.env文件：")
            print(f"WARP_JWT={new_jwt}")
            return False
    else:
        print(f"❌ 刷新失败！")
        print(f"\n可能的原因：")
        print(f"1. Refresh Token已过期")
        print(f"2. 网络/代理问题")
        print(f"3. Firebase服务问题")
        
        print(f"\n💡 解决方案：")
        print(f"1. 从账号文件加载新账号: py reload_account.py")
        print(f"2. 检查代理设置")
        return False

if __name__ == "__main__":
    success = asyncio.run(refresh_and_save())
    sys.exit(0 if success else 1)
