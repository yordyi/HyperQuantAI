#!/bin/bash
# 环境变量交互式设置脚本

echo ""
echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                                                                    ║"
echo "║         🔐 环境变量设置向导                                        ║"
echo "║                                                                    ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""

# 检测操作系统
if [[ "$OSTYPE" == "darwin"* ]]; then
    SHELL_CONFIG="$HOME/.zshrc"
    SHELL_TYPE="zsh"
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    SHELL_CONFIG="$HOME/.bashrc"
    SHELL_TYPE="bash"
else
    SHELL_CONFIG="$HOME/.bashrc"
    SHELL_TYPE="bash"
fi

echo "检测到系统: $OSTYPE"
echo "Shell 配置文件: $SHELL_CONFIG"
echo ""

# 创建临时文件存储环境变量
ENV_FILE=".env"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📋 选择要配置的组件"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

read -p "是否配置 DeepSeek AI? (y/n, 推荐 y): " setup_deepseek
read -p "是否配置 Binance? (y/n): " setup_binance
read -p "是否配置 Hyperliquid? (y/n): " setup_hyperliquid

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "⚙️  输入 API 凭证"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# 清空或创建 .env 文件
> $ENV_FILE
echo "# HyperQuant AI 环境变量" >> $ENV_FILE
echo "# 生成时间: $(date)" >> $ENV_FILE
echo "" >> $ENV_FILE

# DeepSeek
if [ "$setup_deepseek" = "y" ]; then
    echo "📖 获取 DeepSeek API Key:"
    echo "   访问: https://platform.deepseek.com/"
    echo ""
    read -p "DeepSeek API Key: " deepseek_key
    if [ -n "$deepseek_key" ]; then
        echo "DEEPSEEK_API_KEY=$deepseek_key" >> $ENV_FILE
        echo "✅ DeepSeek API Key 已添加"
    fi
    echo ""
fi

# Binance
if [ "$setup_binance" = "y" ]; then
    echo "📖 获取 Binance API Key:"
    echo "   测试网: https://testnet.binancefuture.com/"
    echo "   主网: https://www.binance.com/"
    echo ""
    read -p "Binance API Key: " binance_key
    read -p "Binance API Secret: " binance_secret
    if [ -n "$binance_key" ] && [ -n "$binance_secret" ]; then
        echo "" >> $ENV_FILE
        echo "BINANCE_API_KEY=$binance_key" >> $ENV_FILE
        echo "BINANCE_API_SECRET=$binance_secret" >> $ENV_FILE
        echo "✅ Binance API Keys 已添加"
    fi
    echo ""
fi

# Hyperliquid
if [ "$setup_hyperliquid" = "y" ]; then
    echo "📖 Hyperliquid Private Key:"
    echo "   从 MetaMask 或其他钱包导出"
    echo ""
    read -p "Hyperliquid Private Key (0x...): " hyperliquid_key
    if [ -n "$hyperliquid_key" ]; then
        echo "" >> $ENV_FILE
        echo "HYPERLIQUID_PRIVATE_KEY=$hyperliquid_key" >> $ENV_FILE
        echo "✅ Hyperliquid Private Key 已添加"
    fi
    echo ""
fi

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "💾 保存设置"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "✅ .env 文件已创建: $ENV_FILE"
echo ""

# 加载到当前会话
set -a
source $ENV_FILE
set +a

echo "✅ 环境变量已加载到当前会话"
echo ""

# 询问是否永久保存
read -p "是否永久保存到 $SHELL_CONFIG? (y/n): " save_permanent

if [ "$save_permanent" = "y" ]; then
    echo "" >> $SHELL_CONFIG
    echo "# HyperQuant AI 环境变量 (添加于 $(date))" >> $SHELL_CONFIG

    if [ -n "$deepseek_key" ]; then
        if ! grep -q "DEEPSEEK_API_KEY" $SHELL_CONFIG 2>/dev/null; then
            echo "export DEEPSEEK_API_KEY=\"$deepseek_key\"" >> $SHELL_CONFIG
        fi
    fi

    if [ -n "$binance_key" ]; then
        if ! grep -q "BINANCE_API_KEY" $SHELL_CONFIG 2>/dev/null; then
            echo "export BINANCE_API_KEY=\"$binance_key\"" >> $SHELL_CONFIG
            echo "export BINANCE_API_SECRET=\"$binance_secret\"" >> $SHELL_CONFIG
        fi
    fi

    if [ -n "$hyperliquid_key" ]; then
        if ! grep -q "HYPERLIQUID_PRIVATE_KEY" $SHELL_CONFIG 2>/dev/null; then
            echo "export HYPERLIQUID_PRIVATE_KEY=\"$hyperliquid_key\"" >> $SHELL_CONFIG
        fi
    fi

    echo "✅ 已添加到 $SHELL_CONFIG"
    echo "   下次登录自动生效，或运行: source $SHELL_CONFIG"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🔍 验证环境变量"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

python3 verify_env.py 2>/dev/null || {
    echo "验证脚本不存在，手动检查："
    echo ""
    [ -n "$deepseek_key" ] && echo "✅ DEEPSEEK_API_KEY: ${deepseek_key:0:10}..."
    [ -n "$binance_key" ] && echo "✅ BINANCE_API_KEY: ${binance_key:0:10}..."
    [ -n "$binance_secret" ] && echo "✅ BINANCE_API_SECRET: ${binance_secret:0:10}..."
    [ -n "$hyperliquid_key" ] && echo "✅ HYPERLIQUID_PRIVATE_KEY: ${hyperliquid_key:0:10}..."
}

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ 设置完成！"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "下一步:"
echo ""
echo "  1. 测试配置:"
echo "     python3 main.py --help"
echo ""
echo "  2. 启动系统:"
echo "     python3 main.py --mode paper --symbols BTCUSDT --interval 180"
echo ""
echo "  3. 查看文档:"
echo "     cat ENV_SETUP_GUIDE.md"
echo ""
