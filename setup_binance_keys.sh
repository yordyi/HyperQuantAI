#!/bin/bash
# Binance API Key 交互式设置脚本

echo ""
echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                                                                    ║"
echo "║         🔐 Binance API Key 设置向导                                ║"
echo "║                                                                    ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📖 获取 Binance 测试网 API Key"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "1. 访问: https://testnet.binancefuture.com/"
echo "2. 使用 GitHub 账号登录"
echo "3. 点击右上角 'API Keys'"
echo "4. 点击 'Generate HMAC_SHA256 Key'"
echo "5. 复制 API Key 和 Secret Key"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# 询问用户是否已获取 API Key
read -p "是否已经获取了 API Key? (y/n): " has_key

if [ "$has_key" != "y" ]; then
    echo ""
    echo "请先访问测试网获取 API Key，然后重新运行此脚本。"
    echo "测试网地址: https://testnet.binancefuture.com/"
    exit 0
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "⚙️  输入 API 凭证"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# 读取 API Key
read -p "请输入 BINANCE_API_KEY: " api_key
echo ""

# 读取 API Secret
read -p "请输入 BINANCE_API_SECRET: " api_secret
echo ""

if [ -z "$api_key" ] || [ -z "$api_secret" ]; then
    echo "❌ API Key 或 Secret 不能为空！"
    exit 1
fi

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "💾 保存配置"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# 更新配置文件
sed -i.bak "s|api_key:.*|api_key: \"$api_key\"|" config/config.yaml
sed -i.bak "s|api_secret:.*|api_secret: \"$api_secret\"|" config/config.yaml

echo "✅ API Key 已保存到 config/config.yaml"
echo ""

# 设置环境变量（当前会话）
export BINANCE_API_KEY="$api_key"
export BINANCE_API_SECRET="$api_secret"

echo "✅ 环境变量已设置（当前会话有效）"
echo ""

# 询问是否永久保存
read -p "是否永久保存到 ~/.bashrc? (y/n): " save_permanent

if [ "$save_permanent" = "y" ]; then
    # 检查是否已存在
    if ! grep -q "BINANCE_API_KEY" ~/.bashrc 2>/dev/null; then
        echo "" >> ~/.bashrc
        echo "# Binance API Keys" >> ~/.bashrc
        echo "export BINANCE_API_KEY=\"$api_key\"" >> ~/.bashrc
        echo "export BINANCE_API_SECRET=\"$api_secret\"" >> ~/.bashrc
        echo "✅ 已添加到 ~/.bashrc"
        echo "   下次登录自动生效，或运行: source ~/.bashrc"
    else
        echo "⚠️  ~/.bashrc 中已存在 BINANCE_API_KEY，请手动更新"
    fi
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🧪 测试连接"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

python3 test_binance_connection.py

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ 设置完成！"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "下一步: 启动交易系统"
echo "python3 main.py --mode paper --symbols BTCUSDT --interval 180"
echo ""
