#!/usr/bin/env python3
import os
from binance.client import Client

# 从环境变量读取
api_key = os.getenv('BINANCE_API_KEY')
api_secret = os.getenv('BINANCE_API_SECRET')

print(f"API Key: {api_key[:10]}...{api_key[-10:]}")
print(f"API Secret: {api_secret[:10]}...{api_secret[-10:]}")
print()

# 测试连接
try:
    print("测试 1: 初始化测试网客户端...")
    client = Client(api_key, api_secret, testnet=True)
    client.API_URL = 'https://testnet.binancefuture.com'
    print("✓ 客户端初始化成功")
    
    print("\n测试 2: 获取服务器时间...")
    server_time = client.get_server_time()
    print(f"✓ 服务器时间: {server_time}")
    
    print("\n测试 3: 获取账户信息（现货）...")
    account = client.get_account()
    print(f"✓ 现货账户余额数量: {len(account['balances'])}")
    
    print("\n测试 4: 获取合约账户信息...")
    futures_account = client.futures_account()
    print(f"✓ 合约账户总资产: {futures_account.get('totalWalletBalance', 'N/A')} USDT")
    
    print("\n✅ 所有测试通过！API Keys 有效")
    
except Exception as e:
    print(f"\n❌ 测试失败: {e}")
    print("\n可能的原因：")
    print("1. API Keys 过期或无效")
    print("2. API Keys 没有启用 Futures 权限")
    print("3. API Keys 不是测试网的（需要从 testnet.binancefuture.com 获取）")
    print("4. IP 地址限制")
