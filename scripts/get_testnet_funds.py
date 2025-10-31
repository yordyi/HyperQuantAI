#!/usr/bin/env python3
"""
获取 Hyperliquid 测试网资金指南
"""
import requests
import json
from eth_account import Account

# 从配置读取私钥
def get_wallet_from_config():
    import yaml
    with open('config/config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    private_key = config['exchange']['private_key']
    wallet = Account.from_key(private_key)
    return wallet.address, private_key

def check_balance(address):
    """查询测试网余额"""
    url = "https://api.hyperliquid-testnet.xyz/info"
    payload = {
        "type": "clearinghouseState",
        "user": address
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        data = response.json()
        margin_summary = data.get('marginSummary', {})
        account_value = float(margin_summary.get('accountValue', 0))
        return account_value
    except:
        return 0

def main():
    address, private_key = get_wallet_from_config()
    
    print("=" * 80)
    print("💰 Hyperliquid 测试网资金获取指南")
    print("=" * 80)
    print(f"\n📍 你的测试网钱包地址:")
    print(f"   {address}")
    
    # 检查当前余额
    balance = check_balance(address)
    print(f"\n💵 当前余额: ${balance:.2f}")
    
    print("\n" + "=" * 80)
    print("🚀 获取测试币的方法:")
    print("=" * 80)
    
    print("\n方法 1: 官方测试网水龙头 (推荐)")
    print("-" * 80)
    print("1. 访问: https://app.hyperliquid-testnet.xyz/")
    print("2. 点击右上角 'Connect Wallet' 连接 MetaMask")
    print("3. 导入你的测试网私钥到 MetaMask:")
    print(f"   私钥: {private_key}")
    print("4. 在网页上寻找 'Faucet' 或 'Get Test Tokens' 按钮")
    print("5. 申请测试币（通常每次 1000-10000 USDT）")
    
    print("\n方法 2: 社区水龙头")
    print("-" * 80)
    print("访问以下网站尝试获取测试币:")
    print("- https://faucet.hyperliquid.xyz (如果有)")
    print("- Discord 社区求助")
    print("- Telegram 社区求助")
    
    print("\n方法 3: 从其他测试网钱包转账")
    print("-" * 80)
    print("如果你有其他测试网钱包有余额，可以转账到:")
    print(f"   {address}")
    
    print("\n" + "=" * 80)
    print("⏰ 获取测试币后的操作:")
    print("=" * 80)
    print("\n1. 等待 1-2 分钟让交易确认")
    print("2. 运行以下命令检查余额:")
    print("   python3 scripts/get_testnet_funds.py")
    print("\n3. 确认有余额后，重启交易系统:")
    print("   pkill -9 -f main.py")
    print("   screen -dmS hyperquant python3 main.py --mode paper --symbols BTC --interval 180")
    
    print("\n" + "=" * 80)
    print("📞 需要帮助?")
    print("=" * 80)
    print("- Hyperliquid Discord: https://discord.gg/hyperliquid")
    print("- 文档: https://hyperliquid.gitbook.io/")
    print("=" * 80)

if __name__ == "__main__":
    main()
