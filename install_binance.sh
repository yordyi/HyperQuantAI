#!/bin/bash
# Binance 依赖安装脚本

echo "════════════════════════════════════════════════════════════════════"
echo "  📦 安装 Binance 交易所依赖"
echo "════════════════════════════════════════════════════════════════════"
echo ""

# 检查 Python 版本
echo "1️⃣  检查 Python 环境..."
python3 --version || { echo "❌ Python 3 未安装"; exit 1; }
echo "   ✅ Python 环境正常"
echo ""

# 安装 python-binance
echo "2️⃣  安装 python-binance..."
pip3 install python-binance || { echo "❌ 安装失败"; exit 1; }
echo "   ✅ python-binance 安装成功"
echo ""

# 验证安装
echo "3️⃣  验证安装..."
python3 -c "import binance; print(f'   ✅ Binance 版本: {binance.__version__}')" || { echo "❌ 验证失败"; exit 1; }
echo ""

echo "════════════════════════════════════════════════════════════════════"
echo "  ✅ 安装完成！"
echo "════════════════════════════════════════════════════════════════════"
echo ""
echo "下一步:"
echo "  1. 获取 Binance 测试网 API Key"
echo "     https://testnet.binancefuture.com/"
echo ""
echo "  2. 设置环境变量"
echo "     export BINANCE_API_KEY='your_key'"
echo "     export BINANCE_API_SECRET='your_secret'"
echo ""
echo "  3. 测试连接"
echo "     python3 test_binance_connection.py"
echo ""
