#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查看账号池状态
"""

import sys
import os
import re

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from warp2protobuf.core.account_pool import get_account_pool, get_pool_status


def check_status():
    """检查账号池状态"""
    print("="*60)
    print("账号池状态检查")
    print("="*60)
    
    # 初始化账号池
    pool = get_account_pool()
    pool.reload_accounts(force=True)
    
    # 获取状态
    status = pool.get_status()
    
    print(f"\n📊 账号池统计：")
    print(f"   总账号数：{status['total']}")
    print(f"   ✅ 可用：{status['available']}")
    print(f"   🔄 使用中：{status['in_use']}")
    print(f"   ❌ 429限流（永久停用）：{status['rate_limited']}")
    print(f"   ⏰ JWT过期：{status['expired']}")
    
    # 详细列表
    print(f"\n📋 账号详情：")
    print("-"*50)
    
    # 先统计文件中的标记
    accounts_file = r"D:\work\windsurf\warp_accounts.txt"
    if os.path.exists(accounts_file):
        with open(accounts_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 统计各种标记
        total_in_file = len(re.findall(r'账号序号：#\d+', content))
        marked_used = len(re.findall(r'（已经使用）', content))
        marked_429 = len(re.findall(r'429限流', content))
        
        print(f"\n📁 文件中的标记：")
        print(f"   文件总账号：{total_in_file}")
        print(f"   标记已使用：{marked_used}")
        print(f"   标记429限流：{marked_429}")
        print(f"   未标记：{total_in_file - marked_used}")
    
    # 显示每个账号的状态
    print(f"\n🔍 账号状态明细：")
    print("-"*50)
    
    for account in pool.accounts[:20]:  # 只显示前20个
        email = account['email']
        status = pool.account_status.get(email, "unknown")
        expired = account.get('is_expired', False)
        
        # 状态图标
        icon = {
            "available": "✅",
            "in_use": "🔄",
            "rate_limited": "❌",
            "expired": "⏰",
            "unknown": "❓"
        }.get(status, "❓")
        
        status_text = {
            "available": "可用",
            "in_use": "使用中",
            "rate_limited": "429永久停用",
            "expired": "JWT过期",
            "unknown": "未知"
        }.get(status, "未知")
        
        print(f"   {icon} {email[:30]:30} - {status_text}")
    
    if len(pool.accounts) > 20:
        print(f"   ... 还有 {len(pool.accounts) - 20} 个账号")
    
    print("\n" + "="*60)
    
    # 建议
    print("\n💡 建议：")
    if status['available'] < 5:
        print("   ⚠️ 可用账号不足5个，并发模式可能受影响！")
        print("   📝 请继续添加新账号到 warp_accounts.txt")
    
    if status['rate_limited'] > 0:
        print(f"   ❌ 有 {status['rate_limited']} 个账号因429被永久停用")
        print("   📝 这些账号不会再被使用，建议补充新账号")
    
    if status['expired'] > 0:
        print(f"   ⏰ 有 {status['expired']} 个账号JWT已过期")
        print("   📝 可以使用refresh token刷新或添加新账号")


if __name__ == "__main__":
    check_status()
