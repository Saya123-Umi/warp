#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
启动OpenAI兼容服务器
可选择正常版或静音版
"""

import sys
import os

def main():
    print("="*60)
    print("OpenAI兼容服务器启动器")
    print("="*60)
    print("\n选择启动模式：")
    print("1. 静音版（推荐） - 最少日志输出")
    print("2. 正常版 - 显示详细日志")
    print("3. 调试版 - 显示所有日志")
    print("0. 退出")
    
    choice = input("\n请选择 (1/2/3/0): ").strip()
    
    if choice == "1":
        print("\n🤫 启动静音版...")
        os.system("py openai_compat_quiet.py")
    elif choice == "2":
        print("\n📝 启动正常版...")
        os.environ["OPENAI_LOG_LEVEL"] = "INFO"
        os.environ["OPENAI_CONSOLE_LOG"] = "true"
        os.system("py openai_compat.py")
    elif choice == "3":
        print("\n🔍 启动调试版...")
        os.environ["OPENAI_LOG_LEVEL"] = "DEBUG"
        os.environ["OPENAI_CONSOLE_LOG"] = "true"
        os.environ["ENABLE_SSE_LOG"] = "true"
        os.system("py openai_compat.py")
    elif choice == "0":
        print("退出")
        sys.exit(0)
    else:
        print("无效选择")
        main()

if __name__ == "__main__":
    main()
