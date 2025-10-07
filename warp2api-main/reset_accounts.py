#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重置账号状态
清除"已经使用"标记，或重新加载账号
"""

import sys
import os

def reset_accounts(remove_marks=False):
    """重置账号状态"""
    accounts_file = r"D:\work\windsurf\warp_accounts.txt"
    
    if not os.path.exists(accounts_file):
        print(f"❌ 账号文件不存在: {accounts_file}")
        return
    
    with open(accounts_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 统计账号
    import re
    total_accounts = len(re.findall(r'账号序号：#\d+', content))
    used_accounts = len(re.findall(r'（已经使用）', content))
    available_accounts = total_accounts - used_accounts
    
    print("="*60)
    print("账号状态统计")
    print("="*60)
    print(f"总账号数：{total_accounts}")
    print(f"已使用：{used_accounts}")
    print(f"可用：{available_accounts}")
    print("="*60)
    
    if remove_marks:
        # 移除所有"已经使用"标记
        print("\n正在清除所有'已经使用'标记...")
        new_content = content.replace("（已经使用）", "")
        
        # 统计清除后的情况
        new_used = len(re.findall(r'（已经使用）', new_content))
        
        with open(accounts_file, 'w', encoding='utf-8') as f:
            f.write(new_content)
        
        print(f"✅ 已清除所有标记，现在所有 {total_accounts} 个账号都可用")
    else:
        print("\n提示：使用 --reset 参数清除所有'已经使用'标记")
        print("示例：python reset_accounts.py --reset")


if __name__ == "__main__":
    reset = "--reset" in sys.argv
    reset_accounts(remove_marks=reset)
