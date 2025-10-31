#!/usr/bin/env python3
"""
HyperQuant AI - 环境变量验证脚本
验证所有必需和可选的环境变量是否正确设置
"""

import os
import sys
import yaml
import re
from typing import Dict, Any, Tuple


def check_env_var(var_name: str, required: bool = False) -> Tuple[bool, str]:
    """
    检查环境变量是否设置

    Args:
        var_name: 环境变量名称
        required: 是否必需

    Returns:
        (是否通过, 状态消息)
    """
    value = os.getenv(var_name)

    if value:
        # 只显示前10个字符，保护隐私
        masked = value[:10] + "..." if len(value) > 10 else value
        status = f"✅ {var_name}: 已设置 ({masked})"
        return True, status
    elif required:
        status = f"❌ {var_name}: 未设置 (必需)"
        return False, status
    else:
        status = f"⚠️  {var_name}: 未设置 (可选)"
        return True, status


def test_config_loading(config_path: str = "config/config.yaml") -> Tuple[bool, str]:
    """
    测试配置文件加载和环境变量替换

    Args:
        config_path: 配置文件路径

    Returns:
        (是否成功, 消息)
    """
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)

        # 检查是否有环境变量语法
        config_str = str(config)
        env_vars = re.findall(r'\$\{([^}:]+)(?::([^}]*))?\}', config_str)

        if env_vars:
            return True, f"配置文件包含 {len(env_vars)} 个环境变量引用"
        else:
            return True, "配置文件未使用环境变量语法"

    except FileNotFoundError:
        return False, f"配置文件不存在: {config_path}"
    except yaml.YAMLError as e:
        return False, f"配置文件格式错误: {e}"
    except Exception as e:
        return False, f"读取配置文件失败: {e}"


def main():
    """主函数"""
    print("")
    print("╔════════════════════════════════════════════════════════════════════╗")
    print("║                                                                    ║")
    print("║         🔍 HyperQuant AI 环境变量验证                             ║")
    print("║                                                                    ║")
    print("╚════════════════════════════════════════════════════════════════════╝")
    print("")

    all_passed = True

    # 检查 DeepSeek AI API Key（推荐设置）
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("📊 DeepSeek AI 配置")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    passed, status = check_env_var("DEEPSEEK_API_KEY", required=False)
    print(status)
    if not passed:
        print("   💡 配置文件包含默认值，但建议使用自己的 API Key")
        print("   获取: https://platform.deepseek.com/")
    print("")

    # 检查 Binance API Keys（如果使用 Binance）
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("📊 Binance 交易所配置")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    binance_key_passed, binance_key_status = check_env_var("BINANCE_API_KEY", required=False)
    binance_secret_passed, binance_secret_status = check_env_var("BINANCE_API_SECRET", required=False)

    print(binance_key_status)
    print(binance_secret_status)

    if not binance_key_passed or not binance_secret_passed:
        print("   💡 如果使用 Binance，需要设置这些环境变量")
        print("   测试网: https://testnet.binancefuture.com/")
        print("   主网: https://www.binance.com/")
    print("")

    # 检查 Hyperliquid Private Key（如果使用 Hyperliquid）
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("📊 Hyperliquid 交易所配置")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    hyperliquid_passed, hyperliquid_status = check_env_var("HYPERLIQUID_PRIVATE_KEY", required=False)
    print(hyperliquid_status)

    if not hyperliquid_passed:
        print("   💡 如果使用 Hyperliquid，需要设置私钥")
        print("   从 MetaMask 或其他钱包导出")
    print("")

    # 测试配置文件加载
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("📋 配置文件验证")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    config_passed, config_msg = test_config_loading()
    if config_passed:
        print(f"✅ {config_msg}")
    else:
        print(f"❌ {config_msg}")
        all_passed = False
    print("")

    # 检查至少一个交易所配置
    has_exchange = False
    if binance_key_passed and binance_secret_passed:
        has_exchange = True
        exchange_name = "Binance"
    elif hyperliquid_passed:
        has_exchange = True
        exchange_name = "Hyperliquid"

    # 总结
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("📝 验证总结")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    if has_exchange:
        print(f"✅ 交易所配置: {exchange_name} 已就绪")
    else:
        print("⚠️  交易所配置: 未配置任何交易所")
        print("   需要至少配置一个交易所（Binance 或 Hyperliquid）")
        all_passed = False

    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    if deepseek_key:
        print("✅ AI 引擎配置: DeepSeek API Key 已设置")
    else:
        print("⚠️  AI 引擎配置: DeepSeek API Key 未设置")
        print("   将使用配置文件中的默认值")

    print("")

    if all_passed and has_exchange:
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print("✅ 环境变量验证通过！系统已就绪")
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print("")
        print("下一步:")
        print("  1. 测试配置:")
        print("     python3 main.py --help")
        print("")
        print("  2. 启动系统:")
        print(f"     python3 main.py --mode paper --symbols BTCUSDT --interval 180")
        print("")
        return 0
    else:
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print("❌ 环境变量配置不完整")
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print("")
        print("解决方法:")
        print("  1. 使用交互式脚本:")
        print("     ./setup_env.sh")
        print("")
        print("  2. 手动设置环境变量:")
        print("     export DEEPSEEK_API_KEY='your_key'")
        print("     export BINANCE_API_KEY='your_key'")
        print("     export BINANCE_API_SECRET='your_secret'")
        print("")
        print("  3. 查看完整指南:")
        print("     cat ENV_SETUP_GUIDE.md")
        print("")
        return 1


if __name__ == "__main__":
    sys.exit(main())
