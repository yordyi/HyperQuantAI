#!/usr/bin/env python3
"""
验证Hyperliquid测试网配置
用途: 检查环境变量和私钥格式是否正确
"""

import os
import sys
from eth_account import Account

def check_env_variable():
    """检查环境变量是否配置"""
    private_key = os.getenv('HYPERLIQUID_TESTNET_PRIVATE_KEY')
    testnet = os.getenv('HYPERLIQUID_TESTNET')

    print("=" * 70)
    print(" Hyperliquid 测试网配置验证".center(70))
    print("=" * 70)
    print()

    # 检查私钥环境变量
    print("1️⃣  检查环境变量...")
    if not private_key:
        print("   ❌ HYPERLIQUID_TESTNET_PRIVATE_KEY 未设置")
        print()
        print("   请设置环境变量:")
        print('   export HYPERLIQUID_TESTNET_PRIVATE_KEY="0x你的私钥"')
        print()
        print("   或添加到.env文件:")
        print('   echo "HYPERLIQUID_TESTNET_PRIVATE_KEY=0x你的私钥" >> .env')
        return None
    else:
        print("   ✅ HYPERLIQUID_TESTNET_PRIVATE_KEY 已设置")
        print(f"   长度: {len(private_key)} 字符")

    # 检查testnet标志
    if testnet:
        print(f"   ✅ HYPERLIQUID_TESTNET = {testnet}")
    else:
        print("   ⚠️  HYPERLIQUID_TESTNET 未设置（默认使用测试网）")

    print()
    return private_key


def validate_private_key(private_key):
    """验证私钥格式"""
    print("2️⃣  验证私钥格式...")

    # 检查前缀
    if not private_key.startswith('0x'):
        print("   ❌ 私钥格式错误")
        print("   私钥应该以 '0x' 开头")
        print(f"   当前前缀: {private_key[:4]}")
        return None

    # 检查长度
    if len(private_key) != 66:
        print("   ❌ 私钥长度错误")
        print(f"   当前长度: {len(private_key)} 字符")
        print("   正确长度: 66 字符 (0x + 64位十六进制)")
        return None

    # 检查十六进制格式
    try:
        int(private_key, 16)
    except ValueError:
        print("   ❌ 私钥包含非十六进制字符")
        print("   私钥应该只包含 0-9 和 a-f")
        return None

    print("   ✅ 私钥格式正确")
    print()

    # 尝试生成账户
    print("3️⃣  生成钱包地址...")
    try:
        account = Account.from_key(private_key)
        print(f"   ✅ 钱包地址: {account.address}")
        print()
        return account
    except Exception as e:
        print(f"   ❌ 私钥无效: {e}")
        return None


def test_connection():
    """测试连接（可选）"""
    print("4️⃣  测试API连接...")
    print("   ℹ️  跳过（需要运行完整测试）")
    print("   运行: pytest tests/test_testnet_connection.py::TestRealConnection -v")
    print()


def main():
    # 检查环境变量
    private_key = check_env_variable()
    if not private_key:
        sys.exit(1)

    # 验证私钥
    account = validate_private_key(private_key)
    if not account:
        sys.exit(1)

    # 测试连接
    test_connection()

    # 总结
    print("=" * 70)
    print(" 配置验证结果".center(70))
    print("=" * 70)
    print()
    print("✅ 所有检查通过！")
    print()
    print("📍 你的钱包:")
    print(f"   地址: {account.address}")
    print(f"   私钥: {private_key[:10]}...{private_key[-6:]}")
    print()
    print("=" * 70)
    print(" 下一步".center(70))
    print("=" * 70)
    print()
    print("1. 获取测试币:")
    print("   • 访问 https://app.hyperliquid-testnet.xyz/")
    print(f"   • 使用钱包地址: {account.address}")
    print()
    print("2. 运行测试网连接测试:")
    print("   pytest tests/test_testnet_connection.py::TestRealConnection -v")
    print()
    print("3. 运行完整的Task 7测试:")
    print("   pytest tests/test_testnet_validation.py -v --tb=short")
    print()
    print("=" * 70)


if __name__ == "__main__":
    main()
