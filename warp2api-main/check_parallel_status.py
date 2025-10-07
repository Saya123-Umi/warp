#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查并行账号池状态
"""

import sys
import os
import re

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from warp2protobuf.core.parallel_pool import get_parallel_pool


def check_status():
    """检查并行账号池状态"""
    print("="*60)
    print("并行账号池状态")
    print("="*60)
    
    # 获取池实例
    pool = get_parallel_pool()
    
    # 统计文件中的账号
    accounts_file = r"D:\work\windsurf\warp_accounts.txt"
    if os.path.exists(accounts_file):
        with open(accounts_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 统计
        total_accounts = len(re.findall(r'账号序号：#\d+', content))
        marked_used = len(re.findall(r'（已经使用', content))
        available = total_accounts - marked_used
        
        print(f"\n📊 账号文件统计：")
        print(f"   📁 文件路径: {accounts_file}")
        print(f"   📝 总账号数: {total_accounts}")
        print(f"   ❌ 已标记使用: {marked_used}")
        print(f"   ✅ 未标记（可用）: {available}")
        
        # 当前活跃
        active_count = pool.get_active_count()
        print(f"\n🔄 当前状态：")
        print(f"   🚀 活跃并行数: {active_count}/10")
        print(f"   📦 剩余可用: {pool.get_available_count()}")
        
        # 内存中已使用
        print(f"\n💾 内存状态：")
        print(f"   已记录使用: {len(pool.used_emails)} 个邮箱")
        
        # 显示部分账号详情
        print(f"\n📋 账号详情（前10个）：")
        print("-"*50)
        
        blocks = content.split("=====================")
        count = 0
        for block in blocks[:15]:  # 显示前15个块
            if not block.strip():
                continue
            
            email_match = re.search(r'邮箱[：:]\s*(.+)', block)
            if email_match:
                email = email_match.group(1).strip()
                is_marked = "（已经使用" in block
                is_in_memory = email in pool.used_emails
                is_active = email in pool.active_accounts
                
                status = ""
                if is_marked:
                    status = "❌ 文件已标记"
                elif is_in_memory:
                    status = "⚠️ 内存已使用"
                elif is_active:
                    status = "🚀 正在使用"
                else:
                    status = "✅ 可用"
                
                print(f"   {status:15} {email[:40]}")
                count += 1
                if count >= 10:
                    break
        
        if total_accounts > 10:
            print(f"   ... 还有 {total_accounts - 10} 个账号")
        
        # 建议
        print(f"\n💡 建议：")
        if available < 10:
            print(f"   ⚠️ 可用账号只有 {available} 个，不足10个！")
            print(f"   📝 请继续添加新账号到 warp_accounts.txt")
        
        if marked_used > total_accounts * 0.8:
            print(f"   ⚠️ 已使用账号占比 {marked_used*100//total_accounts}%")
            print(f"   📝 建议添加更多新账号")
        
        print(f"\n⚙️ 并行模式配置：")
        print(f"   最大并行数: 10")
        print(f"   每个请求使用: 1个账号")
        print(f"   429处理: 自动补充新账号")
        print(f"   账号使用: 一次性（用完即标记）")
        
    else:
        print(f"❌ 账号文件不存在: {accounts_file}")
    
    print("\n" + "="*60)


if __name__ == "__main__":
    check_status()
