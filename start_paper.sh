#!/bin/bash

# HyperQuant AI 模拟交易启动脚本
# 使用方法: ./start_paper.sh [symbols] [interval]

# 设置默认值
SYMBOLS=${1:-"BTC,ETH,SOL"}
INTERVAL=${2:-60}
CONFIG="config/config.yaml"
LOG_LEVEL="INFO"
LOG_FILE="logs/paper_trading.log"

# 颜色输出
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  HyperQuant AI Trading System${NC}"
echo -e "${BLUE}  Mode: Paper Trading (模拟交易)${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""
echo -e "${GREEN}交易币种:${NC} $SYMBOLS"
echo -e "${GREEN}检查周期:${NC} ${INTERVAL}秒"
echo -e "${GREEN}配置文件:${NC} $CONFIG"
echo -e "${GREEN}日志文件:${NC} $LOG_FILE"
echo ""

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo -e "${YELLOW}错误: 未找到 Python 3${NC}"
    exit 1
fi

# 检查配置文件
if [ ! -f "$CONFIG" ]; then
    echo -e "${YELLOW}警告: 配置文件 $CONFIG 不存在${NC}"
    exit 1
fi

# 创建日志目录
mkdir -p logs

# 启动系统
echo -e "${GREEN}启动交易系统...${NC}"
echo ""

python3 main.py \
    --mode paper \
    --symbols "$SYMBOLS" \
    --interval "$INTERVAL" \
    --config "$CONFIG" \
    --log-level "$LOG_LEVEL" \
    --log-file "$LOG_FILE"

echo ""
echo -e "${BLUE}系统已停止${NC}"
