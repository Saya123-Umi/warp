#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重置简化版账号管理器
清除所有已使用标记，重新开始
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from warp2protobuf.core.simple_account_manager import get_simple_manager, reset_accounts

def main():
    print("="*60)
    print("🔄 重置账号管理器")
    print("="*60)
    
    manager = get_simple_manager()
    
    # 获取重置前状态
    before_status = manager.get_status()
    print(f"\n📊 重置前状态:")
    print(f"   总账号数: {before_status['total']}")
    print(f"   已使用: {before_status['used']}")
    print(f"   剩余可用: {before_status['available']}")
    
    # 确认重置
    if before_status['used'] == 0:
        print(f"\n✅ 没有需要重置的账号")
        return
    
    print(f"\n⚠️ 即将重置 {before_status['used']} 个已使用标记")
    confirm = input("确认重置？(y/n): ").strip().lower()
    
    if confirm != 'y':
        print("❌ 取消重置")
        return
    
    # 执行重置
    reset_accounts()
    
    # 获取重置后状态
    after_status = manager.get_status()
    print(f"\n✅ 重置成功!")
    print(f"\n📊 重置后状态:")
    print(f"   总账号数: {after_status['total']}")
    print(f"   已使用: {after_status['used']}")
    print(f"   剩余可用: {after_status['available']}")
    
    print(f"\n💡 现在所有 {after_status['total']} 个账号都可以使用了")
    print("="*60)

if __name__ == "__main__":
    main()
