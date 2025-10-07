#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析HAR文件，逆向Refresh Token工作原理
"""

import json
import base64
from datetime import datetime

def analyze_har():
    """分析HAR文件"""
    print("="*60)
    print("🔍 分析HAR文件 - 逆向Refresh Token机制")
    print("="*60)
    
    # 读取HAR文件
    try:
        with open(r"d:\work\warp_2api\1.har", 'r', encoding='utf-8-sig') as f:
            content = f.read()
            # 如果是单行，尝试解析
            har_data = json.loads(content)
    except:
        # 如果失败，尝试其他编码
        with open(r"d:\work\warp_2api\1.har", 'r', encoding='utf-8') as f:
            content = f.read()
            har_data = json.loads(content)
    
    # 提取请求和响应
    entry = har_data['log']['entries'][0]
    request = entry['request']
    response = entry['response']
    
    print("\n📡 请求分析：")
    print("-"*40)
    
    # URL分析
    url = request['url']
    print(f"🔗 URL: {url}")
    print(f"   端点: signInWithEmailLink")
    print(f"   服务: Google Identity Toolkit (Firebase Auth)")
    
    # 请求体分析
    post_data = json.loads(request['postData']['text'])
    print(f"\n📝 请求体:")
    print(f"   邮箱: {post_data['email']}")
    print(f"   OOB Code: {post_data['oobCode'][:20]}...")
    print(f"   (OOB = Out-Of-Band, 邮箱验证码)")
    
    # API Key分析
    api_key = request['queryString'][0]['value']
    print(f"\n🔑 API Key: {api_key}")
    print(f"   这是Warp的Firebase项目密钥")
    
    print("\n📥 响应分析：")
    print("-"*40)
    
    # 响应体分析
    response_text = response['content']['text']
    response_data = json.loads(response_text)
    
    print(f"✅ 状态码: {response['status']} ({response['statusText']})")
    print(f"\n📋 响应内容:")
    print(f"   类型: {response_data.get('kind', 'N/A')}")
    print(f"   邮箱: {response_data['email']}")
    print(f"   新用户: {response_data.get('isNewUser', False)}")
    print(f"   过期时间: {response_data['expiresIn']} 秒")
    
    # JWT Token分析
    id_token = response_data['idToken']
    print(f"\n🎫 ID Token (JWT):")
    print(f"   前50字符: {id_token[:50]}...")
    
    # 解析JWT
    try:
        parts = id_token.split('.')
        if len(parts) == 3:
            # 解码payload
            payload = parts[1]
            padding = 4 - len(payload) % 4
            if padding != 4:
                payload += '=' * padding
            decoded = base64.urlsafe_b64decode(payload)
            jwt_data = json.loads(decoded)
            
            print(f"\n📊 JWT内容:")
            print(f"   用户ID: {jwt_data.get('user_id', 'N/A')}")
            print(f"   邮箱: {jwt_data.get('email', 'N/A')}")
            print(f"   签发时间: {datetime.fromtimestamp(jwt_data.get('iat', 0))}")
            print(f"   过期时间: {datetime.fromtimestamp(jwt_data.get('exp', 0))}")
            print(f"   发行者: {jwt_data.get('iss', 'N/A')}")
    except Exception as e:
        print(f"   JWT解析失败: {e}")
    
    # Refresh Token分析
    refresh_token = response_data['refreshToken']
    print(f"\n🔄 Refresh Token:")
    print(f"   前50字符: {refresh_token[:50]}...")
    print(f"   长度: {len(refresh_token)} 字符")
    
    print("\n" + "="*60)
    print("🔬 逆向分析结果：")
    print("="*60)
    
    print("""
📌 工作流程：
1. 用户通过邮箱链接登录（signInWithEmailLink）
2. 发送邮箱和验证码（oobCode）到Google Identity
3. Google验证后返回：
   - ID Token (JWT) - 用于API认证
   - Refresh Token - 用于刷新JWT
   
🔑 Refresh Token机制：
1. 这是Google/Firebase的标准OAuth2流程
2. Refresh Token应该发送到：
   - Google Token端点：https://securetoken.googleapis.com/v1/token
   - 或者：https://identitytoolkit.googleapis.com/v1/accounts:signInWithCustomToken
   
📝 正确的刷新方式：
POST https://securetoken.googleapis.com/v1/token?key={API_KEY}
Body: grant_type=refresh_token&refresh_token={REFRESH_TOKEN}
    """)
    
    print("💡 重要发现：")
    print("1. Warp使用的是Firebase Authentication")
    print("2. Refresh Token是Firebase格式（AMf-开头）")
    print("3. 需要使用正确的Google API端点刷新")
    print("4. 项目代码中的refresh URL可能不正确")
    print("\n" + "="*60)

if __name__ == "__main__":
    analyze_har()
