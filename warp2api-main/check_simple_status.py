#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查简化版账号管理器状态
"""

import sys
import os
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from warp2protobuf.core.simple_account_manager import get_simple_manager, ACCOUNT_FILE
from warp2protobuf.core.auth import decode_jwt_payload

def main():
    print("="*60)
    print("📊 简化版账号管理器状态")
    print(f"⏰ 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    
    print(f"\n📁 账号文件: {ACCOUNT_FILE}")
    
    if not os.path.exists(ACCOUNT_FILE):
        print(f"❌ 文件不存在")
        return
    
    manager = get_simple_manager()
    status = manager.get_status()
    
    print(f"\n📈 账号统计:")
    print(f"   总数: {status['total']}")
    print(f"   已使用: {status['used']}")
    print(f"   剩余可用: {status['available']}")
    
    if status['current_email']:
        print(f"\n📧 当前账号:")
        print(f"   邮箱: {status['current_email']}")
        print(f"   索引: {status['current_index']}")
    else:
        print(f"\n⚠️ 尚未使用任何账号")
    
    # 显示账号详情
    print(f"\n📝 账号详情:")
    print("-"*50)
    
    import time
    for i, account in enumerate(manager.accounts[:10]):  # 只显示前10个
        is_used = i in manager.used_indices
        is_current = i == manager.current_index
        
        status_str = ""
        if is_current:
            status_str = " [当前]"
        elif is_used:
            status_str = " [已使用]"
        else:
            status_str = " [可用]"
        
        # 检查JWT状态
        jwt_info = decode_jwt_payload(account['jwt_token'])
        if jwt_info:
            exp_time = jwt_info.get('exp', 0)
            time_left = exp_time - time.time()
            if time_left > 0:
                jwt_status = f"有效({time_left/60:.0f}分钟)"
            else:
                jwt_status = "已过期"
        else:
            jwt_status = "无效"
        
        print(f"#{account['index']:2} {account['email']:30} {jwt_status:12} {status_str}")
    
    if len(manager.accounts) > 10:
        print(f"... 还有 {len(manager.accounts)-10} 个账号")
    
    print("-"*50)
    
    # 操作建议
    print(f"\n💡 操作建议:")
    if status['available'] == 0:
        print("   ⚠️ 所有账号都已使用！")
        print("   1. 运行 py reset_simple_accounts.py 重置标记")
        print("   2. 或添加更多账号到文件")
    elif status['available'] < 5:
        print(f"   ⚠️ 仅剩 {status['available']} 个账号可用")
        print("   建议准备更多账号")
    else:
        print(f"   ✅ 还有 {status['available']} 个账号可用")
    
    print("\n" + "="*60)

if __name__ == "__main__":
    main()
