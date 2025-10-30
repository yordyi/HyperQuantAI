#!/bin/bash

# HyperQuant AI 实盘交易启动脚本
# 使用方法: ./start_live.sh [symbols] [interval]
# ⚠️  警告: 这是实盘交易，会使用真实资金！

# 设置默认值
SYMBOLS=${1:-"BTC"}
INTERVAL=${2:-60}
CONFIG="config/config.yaml"
LOG_LEVEL="INFO"
LOG_FILE="logs/live_trading.log"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${RED}========================================${NC}"
echo -e "${RED}  HyperQuant AI Trading System${NC}"
echo -e "${RED}  Mode: LIVE Trading (实盘交易)${NC}"
echo -e "${RED}  ⚠️  WARNING: REAL MONEY AT RISK ⚠️${NC}"
echo -e "${RED}========================================${NC}"
echo ""
echo -e "${YELLOW}交易币种:${NC} $SYMBOLS"
echo -e "${YELLOW}检查周期:${NC} ${INTERVAL}秒"
echo -e "${YELLOW}配置文件:${NC} $CONFIG"
echo -e "${YELLOW}日志文件:${NC} $LOG_FILE"
echo ""

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}错误: 未找到 Python 3${NC}"
    exit 1
fi

# 检查配置文件
if [ ! -f "$CONFIG" ]; then
    echo -e "${RED}错误: 配置文件 $CONFIG 不存在${NC}"
    exit 1
fi

# 创建日志目录
mkdir -p logs

# 二次确认
echo -e "${RED}⚠️  这是实盘交易模式，将使用真实资金进行交易！${NC}"
echo -e "${YELLOW}请确保你已经:${NC}"
echo "  1. 仔细阅读了风险说明"
echo "  2. 在模拟环境中充分测试"
echo "  3. 配置了合理的风险参数"
echo "  4. 有足够的风险承受能力"
echo ""
read -p "确定要继续吗? (输入 YES 继续): " -r
echo ""

if [[ ! $REPLY == "YES" ]]; then
    echo -e "${YELLOW}已取消启动${NC}"
    exit 0
fi

# 启动系统
echo -e "${GREEN}启动实盘交易系统...${NC}"
echo ""

python3 main.py \
    --mode live \
    --symbols "$SYMBOLS" \
    --interval "$INTERVAL" \
    --config "$CONFIG" \
    --log-level "$LOG_LEVEL" \
    --log-file "$LOG_FILE"

echo ""
echo -e "${BLUE}系统已停止${NC}"
