#!/usr/bin/env python3
"""
生成 Hyperliquid 测试网钱包
"""
from eth_account import Account
import secrets

def generate_wallet():
    """生成新钱包"""
    # 生成随机私钥
    private_key = "0x" + secrets.token_hex(32)
    
    # 创建账户
    account = Account.from_key(private_key)
    
    print("=" * 60)
    print("🎉 新钱包生成成功！")
    print("=" * 60)
    print(f"\n📍 钱包地址:")
    print(f"   {account.address}")
    print(f"\n🔑 私钥 (请妥善保管!):")
    print(f"   {private_key}")
    print("\n" + "=" * 60)
    print("⚠️  重要提示:")
    print("=" * 60)
    print("1. 这个私钥只能用于测试网")
    print("2. 请将私钥保存到安全的地方")
    print("3. 不要将测试网私钥用于主网")
    print("4. 私钥泄露会导致账户资金被盗")
    print("=" * 60)
    
    return account.address, private_key

if __name__ == "__main__":
    address, private_key = generate_wallet()
    
    print("\n" + "=" * 60)
    print("📋 下一步操作:")
    print("=" * 60)
    print("\n1️⃣  更新配置文件:")
    print(f"   编辑 config/config.yaml")
    print(f"   修改 private_key 为:")
    print(f"   private_key: \"{private_key}\"")
    
    print("\n2️⃣  获取测试币:")
    print("   访问测试网水龙头获取免费测试币")
    print(f"   钱包地址: {address}")
    
    print("\n3️⃣  重启交易系统")
    print("=" * 60)
