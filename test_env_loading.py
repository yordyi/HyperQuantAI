#!/usr/bin/env python3
"""
测试环境变量加载功能
验证 load_config() 函数是否正确替换环境变量
"""

import os
import sys
import yaml
import re
from typing import Any

def load_config(config_path: str):
    """
    加载配置文件并替换环境变量

    支持格式:
    - ${VAR_NAME} - 必须存在的环境变量
    - ${VAR_NAME:default_value} - 带默认值的环境变量
    """

    def replace_env_vars(value: Any) -> Any:
        """递归替换环境变量"""
        if isinstance(value, str):
            # 匹配 ${VAR_NAME} 或 ${VAR_NAME:default}
            pattern = r'\$\{([^}:]+)(?::([^}]*))?\}'

            def replacer(match):
                var_name = match.group(1)
                default_value = match.group(2)

                env_value = os.getenv(var_name)

                if env_value is not None:
                    return env_value
                elif default_value is not None:
                    return default_value
                else:
                    raise ValueError(
                        f"❌ 环境变量 {var_name} 未设置且没有默认值。\n"
                        f"   请设置: export {var_name}='your_value'"
                    )

            return re.sub(pattern, replacer, value)

        elif isinstance(value, dict):
            return {k: replace_env_vars(v) for k, v in value.items()}

        elif isinstance(value, list):
            return [replace_env_vars(item) for item in value]

        else:
            return value

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)

        # 替换环境变量
        config = replace_env_vars(config)

        return config

    except FileNotFoundError:
        print(f"❌ 配置文件不存在: {config_path}")
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"❌ 配置文件格式错误: {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"❌ 环境变量错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 加载配置失败: {e}")
        sys.exit(1)


def main():
    """主测试函数"""
    print("\n" + "="*70)
    print("🧪 环境变量替换功能测试")
    print("="*70 + "\n")

    # 测试场景1: 设置基础环境变量来加载配置
    print("📋 测试场景 1: 测试带默认值的环境变量")
    print("-" * 70)

    # 为 Binance Keys 设置测试值（因为配置中没有默认值）
    os.environ['BINANCE_API_KEY'] = 'test-key-for-loading'
    os.environ['BINANCE_API_SECRET'] = 'test-secret-for-loading'

    try:
        config = load_config("config/config.yaml")

        # 检查关键配置
        deepseek_key = config.get('ai_engine', {}).get('api_key', '')
        binance_key = config.get('exchange', {}).get('api_key', '')
        binance_secret = config.get('exchange', {}).get('api_secret', '')

        print(f"✅ 配置加载成功")
        print(f"   DeepSeek API Key: {deepseek_key[:20]}..." if len(deepseek_key) > 20 else f"   DeepSeek API Key: {deepseek_key}")
        print(f"   Binance API Key: {binance_key}")
        print(f"   Binance API Secret: {binance_secret}")

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        # 清理环境变量
        if 'BINANCE_API_KEY' in os.environ:
            del os.environ['BINANCE_API_KEY']
        if 'BINANCE_API_SECRET' in os.environ:
            del os.environ['BINANCE_API_SECRET']
        return 1

    print("\n")

    # 测试场景2: 设置环境变量并测试覆盖
    print("📋 测试场景 2: 环境变量覆盖默认值")
    print("-" * 70)

    # 设置测试环境变量
    os.environ['DEEPSEEK_API_KEY'] = 'test-deepseek-key-123456'
    os.environ['BINANCE_API_KEY'] = 'test-binance-key-123456'
    os.environ['BINANCE_API_SECRET'] = 'test-binance-secret-123456'

    try:
        config = load_config("config/config.yaml")

        deepseek_key = config.get('ai_engine', {}).get('api_key', '')
        binance_key = config.get('exchange', {}).get('api_key', '')
        binance_secret = config.get('exchange', {}).get('api_secret', '')

        # 验证是否使用了环境变量
        assert deepseek_key == 'test-deepseek-key-123456', "DeepSeek Key 未被环境变量覆盖"
        assert binance_key == 'test-binance-key-123456', "Binance Key 未被环境变量覆盖"
        assert binance_secret == 'test-binance-secret-123456', "Binance Secret 未被环境变量覆盖"

        print(f"✅ 环境变量覆盖成功")
        print(f"   DeepSeek API Key: {deepseek_key}")
        print(f"   Binance API Key: {binance_key}")
        print(f"   Binance API Secret: {binance_secret}")

    except AssertionError as e:
        print(f"❌ 测试失败: {e}")
        return 1
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return 1
    finally:
        # 清理测试环境变量
        if 'DEEPSEEK_API_KEY' in os.environ:
            del os.environ['DEEPSEEK_API_KEY']
        if 'BINANCE_API_KEY' in os.environ:
            del os.environ['BINANCE_API_KEY']
        if 'BINANCE_API_SECRET' in os.environ:
            del os.environ['BINANCE_API_SECRET']

    print("\n")

    # 测试场景3: 测试必需的环境变量（没有默认值）
    print("📋 测试场景 3: 测试必需环境变量错误处理")
    print("-" * 70)

    # 创建临时测试配置
    test_config = {
        'test_var': '${REQUIRED_VAR_NOT_SET}'
    }

    with open('test_config_temp.yaml', 'w') as f:
        yaml.dump(test_config, f)

    try:
        config = load_config('test_config_temp.yaml')
        print("❌ 测试失败: 应该抛出错误但没有")
        return 1
    except SystemExit:
        print("✅ 正确抛出错误：必需的环境变量未设置")
    finally:
        # 清理临时文件
        os.remove('test_config_temp.yaml')

    print("\n" + "="*70)
    print("✅ 所有测试通过！环境变量替换功能正常工作")
    print("="*70 + "\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
