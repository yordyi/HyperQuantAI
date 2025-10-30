#!/bin/bash

# HyperQuant AI 测试运行脚本
# Test runner script for HyperQuant AI

# 颜色输出
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  HyperQuant AI Test Suite${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# 检查pytest是否安装
if ! command -v pytest &> /dev/null; then
    echo -e "${RED}Error: pytest is not installed${NC}"
    echo -e "${YELLOW}Please run: pip install -r requirements-test.txt${NC}"
    exit 1
fi

# 解析命令行参数
MODE=${1:-"all"}
VERBOSE=""
COVERAGE=""

case $MODE in
    "unit")
        echo -e "${GREEN}Running unit tests...${NC}"
        pytest tests/ -m unit -v
        ;;
    "integration")
        echo -e "${GREEN}Running integration tests...${NC}"
        pytest tests/ -m integration -v
        ;;
    "exchange")
        echo -e "${GREEN}Running exchange tests...${NC}"
        pytest tests/test_exchange.py -v
        ;;
    "ai")
        echo -e "${GREEN}Running AI engine tests...${NC}"
        pytest tests/test_ai_engine.py -v
        ;;
    "risk")
        echo -e "${GREEN}Running risk manager tests...${NC}"
        pytest tests/test_risk_manager.py -v
        ;;
    "coverage")
        echo -e "${GREEN}Running tests with coverage report...${NC}"
        pytest tests/ --cov=core --cov=data --cov-report=term-missing --cov-report=html
        echo ""
        echo -e "${GREEN}Coverage report generated in htmlcov/index.html${NC}"
        ;;
    "quick")
        echo -e "${GREEN}Running quick tests (excluding slow tests)...${NC}"
        pytest tests/ -m "not slow" -v
        ;;
    "all")
        echo -e "${GREEN}Running all tests...${NC}"
        pytest tests/ -v
        ;;
    "help")
        echo "Usage: ./run_tests.sh [MODE]"
        echo ""
        echo "Available modes:"
        echo "  all         - Run all tests (default)"
        echo "  unit        - Run only unit tests"
        echo "  integration - Run only integration tests"
        echo "  exchange    - Run exchange module tests"
        echo "  ai          - Run AI engine tests"
        echo "  risk        - Run risk manager tests"
        echo "  coverage    - Run tests with coverage report"
        echo "  quick       - Run quick tests (exclude slow tests)"
        echo "  help        - Show this help message"
        echo ""
        echo "Examples:"
        echo "  ./run_tests.sh            # Run all tests"
        echo "  ./run_tests.sh unit       # Run unit tests only"
        echo "  ./run_tests.sh coverage   # Generate coverage report"
        exit 0
        ;;
    *)
        echo -e "${RED}Unknown mode: $MODE${NC}"
        echo "Run './run_tests.sh help' for usage information"
        exit 1
        ;;
esac

# 获取退出码
EXIT_CODE=$?

echo ""
if [ $EXIT_CODE -eq 0 ]; then
    echo -e "${GREEN}✓ All tests passed!${NC}"
else
    echo -e "${RED}✗ Some tests failed${NC}"
fi

exit $EXIT_CODE
