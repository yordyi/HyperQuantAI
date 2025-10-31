#!/usr/bin/env python3
"""
自动申请 Hyperliquid 测试网资金
"""
import requests
import time
from eth_account import Account

def get_wallet():
    """从配置读取钱包"""
    import yaml
    with open('config/config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    private_key = config['exchange']['private_key']
    wallet = Account.from_key(private_key)
    return wallet.address, private_key

def try_faucet_api(address):
    """尝试调用水龙头 API"""
    print("🔄 尝试通过 API 申请测试币...")
    
    # 尝试可能的水龙头 API 端点
    faucet_urls = [
        "https://faucet.hyperliquid-testnet.xyz/api/request",
        "https://api.hyperliquid-testnet.xyz/faucet",
    ]
    
    for url in faucet_urls:
        try:
            print(f"   正在尝试: {url}")
            response = requests.post(
                url, 
                json={"address": address},
                timeout=10
            )
            
            if response.status_code == 200:
                print(f"   ✅ 成功！交易哈希: {response.json()}")
                return True
            else:
                print(f"   ❌ 失败: {response.status_code}")
        except Exception as e:
            print(f"   ❌ 错误: {e}")
    
    return False

def check_balance(address):
    """检查余额"""
    url = "https://api.hyperliquid-testnet.xyz/info"
    payload = {
        "type": "clearinghouseState",
        "user": address
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        data = response.json()
        margin_summary = data.get('marginSummary', {})
        return float(margin_summary.get('accountValue', 0))
    except:
        return 0

def main():
    address, _ = get_wallet()
    
    print("=" * 80)
    print("💰 Hyperliquid 测试网资金申请")
    print("=" * 80)
    print(f"\n📍 钱包地址: {address}")
    
    # 检查当前余额
    print("\n🔍 检查当前余额...")
    initial_balance = check_balance(address)
    print(f"   当前余额: ${initial_balance:.2f}")
    
    if initial_balance > 0:
        print(f"\n✅ 你的账户已有余额！无需申请测试币。")
        return
    
    # 尝试 API 申请
    print("\n" + "=" * 80)
    success = try_faucet_api(address)
    
    if success:
        print("\n✅ 申请成功！等待交易确认...")
        print("⏰ 等待 30 秒...")
        
        for i in range(6):
            time.sleep(5)
            balance = check_balance(address)
            if balance > 0:
                print(f"\n🎉 成功！当前余额: ${balance:.2f}")
                print("\n下一步: 系统将自动使用这些资金进行交易")
                return
            print(f"   检查中... ({(i+1)*5}/30秒)")
        
        print("\n⚠️ 交易可能还在确认中，请稍后运行以下命令检查:")
        print("   python3 scripts/get_testnet_funds.py")
    else:
        print("\n" + "=" * 80)
        print("⚠️ 自动申请失败")
        print("=" * 80)
        print("\n请使用手动方法获取测试币:")
        print("\n方法 1: MetaMask + 测试网水龙头")
        print("   参考: TESTNET_FAUCET_GUIDE.md")
        print("\n方法 2: Discord 社区")
        print("   https://discord.gg/hyperliquid")
        print("   发送你的地址到 #testnet-faucet 频道")
        print(f"   地址: {address}")

if __name__ == "__main__":
    main()
