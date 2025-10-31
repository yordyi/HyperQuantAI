#!/bin/bash
# 快速设置 Binance API Keys

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🔑 设置 Binance API Keys"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "请从 https://testnet.binancefuture.com/ 获取测试网 API Keys"
echo ""

read -p "Binance API Key: " api_key
read -p "Binance API Secret: " api_secret

if [ -z "$api_key" ] || [ -z "$api_secret" ]; then
    echo ""
    echo "❌ API Keys 不能为空"
    exit 1
fi

# 设置环境变量
export BINANCE_API_KEY="$api_key"
export BINANCE_API_SECRET="$api_secret"

echo ""
echo "✅ 环境变量已设置（当前会话有效）"
echo ""
echo "现在可以启动系统："
echo "   python3 main.py --mode paper --symbols BTCUSDT --interval 180"
echo ""
echo "要永久保存，运行："
echo "   echo 'export BINANCE_API_KEY=\"$api_key\"' >> ~/.zshrc"
echo "   echo 'export BINANCE_API_SECRET=\"$api_secret\"' >> ~/.zshrc"
echo ""
