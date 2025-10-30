@echo off
REM HyperQuant AI 模拟交易启动脚本 (Windows)
REM 使用方法: start_paper.bat [symbols] [interval]

REM 设置默认值
set SYMBOLS=%1
if "%SYMBOLS%"=="" set SYMBOLS=BTC,ETH,SOL

set INTERVAL=%2
if "%INTERVAL%"=="" set INTERVAL=60

set CONFIG=config\config.yaml
set LOG_LEVEL=INFO
set LOG_FILE=logs\paper_trading.log

echo ========================================
echo   HyperQuant AI Trading System
echo   Mode: Paper Trading (模拟交易)
echo ========================================
echo.
echo 交易币种: %SYMBOLS%
echo 检查周期: %INTERVAL%秒
echo 配置文件: %CONFIG%
echo 日志文件: %LOG_FILE%
echo.

REM 检查Python环境
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到 Python
    pause
    exit /b 1
)

REM 检查配置文件
if not exist "%CONFIG%" (
    echo 警告: 配置文件 %CONFIG% 不存在
    pause
    exit /b 1
)

REM 创建日志目录
if not exist logs mkdir logs

REM 启动系统
echo 启动交易系统...
echo.

python main.py --mode paper --symbols "%SYMBOLS%" --interval %INTERVAL% --config "%CONFIG%" --log-level %LOG_LEVEL% --log-file "%LOG_FILE%"

echo.
echo 系统已停止
pause
