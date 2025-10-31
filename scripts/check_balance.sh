#!/bin/bash
# 快速检查测试网账户余额

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "💰 检查 Hyperliquid 测试网账户余额"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

python3 scripts/get_testnet_funds.py

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🔄 系统状态:"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# 检查进程
if ps aux | grep -q "[m]ain.py"; then
    echo "✅ 交易系统正在运行"
    echo ""
    echo "📊 最新日志 (最近 10 行):"
    tail -10 logs/trading.log 2>/dev/null | grep -E "生成信号|置信度|AI建议" || echo "   暂无交易信号"
else
    echo "⚠️  交易系统未运行"
    echo ""
    echo "启动命令:"
    echo "screen -dmS hyperquant python3 main.py --mode paper --symbols BTC --interval 180"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
