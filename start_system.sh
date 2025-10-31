#!/bin/bash

# HyperQuant AI 启动脚本 - 自动加载环境变量
# 使用方法: ./start_system.sh [mode] [symbols] [interval]

# 设置默认值
MODE=${1:-"paper"}
SYMBOLS=${2:-"BTCUSDT,ETHUSDT,SOLUSDT"}
INTERVAL=${3:-60}
CONFIG="config/config.yaml"
LOG_LEVEL="INFO"

# 设置日志文件
if [ "$MODE" == "live" ]; then
    LOG_FILE="logs/live_trading.log"
else
    LOG_FILE="logs/paper_trading.log"
fi

# 颜色输出
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  HyperQuant AI Trading System${NC}"
echo -e "${BLUE}  Mode: $(echo $MODE | tr '[:lower:]' '[:upper:]')${NC}"
echo -e "${BLUE}========================================${NC}"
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

# 加载环境变量
if [ -f .env ]; then
    echo -e "${GREEN}✓ 加载环境变量${NC}"
    export $(cat .env | grep -v '^#' | xargs)
else
    echo -e "${YELLOW}警告: .env 文件不存在${NC}"
    exit 1
fi

# 创建日志目录
mkdir -p logs

# 显示配置
echo -e "${GREEN}交易币种:${NC} $SYMBOLS"
echo -e "${GREEN}检查周期:${NC} ${INTERVAL}秒"
echo -e "${GREEN}配置文件:${NC} $CONFIG"
echo -e "${GREEN}日志文件:${NC} $LOG_FILE"
echo ""

# 启动系统
echo -e "${GREEN}启动交易系统...${NC}"
echo ""

python3 main.py \
    --mode "$MODE" \
    --symbols "$SYMBOLS" \
    --interval "$INTERVAL" \
    --config "$CONFIG" \
    --log-level "$LOG_LEVEL" \
    --log-file "$LOG_FILE" \
    --yes

echo ""
echo -e "${BLUE}系统已停止${NC}"
