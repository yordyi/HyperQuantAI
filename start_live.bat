@echo off
REM HyperQuant AI 实盘交易启动脚本 (Windows)
REM 使用方法: start_live.bat [symbols] [interval]
REM ⚠️  警告: 这是实盘交易，会使用真实资金！

REM 设置默认值
set SYMBOLS=%1
if "%SYMBOLS%"=="" set SYMBOLS=BTC

set INTERVAL=%2
if "%INTERVAL%"=="" set INTERVAL=60

set CONFIG=config\config.yaml
set LOG_LEVEL=INFO
set LOG_FILE=logs\live_trading.log

echo ========================================
echo   HyperQuant AI Trading System
echo   Mode: LIVE Trading (实盘交易)
echo   ⚠️  WARNING: REAL MONEY AT RISK ⚠️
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
    echo 错误: 配置文件 %CONFIG% 不存在
    pause
    exit /b 1
)

REM 创建日志目录
if not exist logs mkdir logs

REM 二次确认
echo ⚠️  这是实盘交易模式，将使用真实资金进行交易！
echo.
echo 请确保你已经:
echo   1. 仔细阅读了风险说明
echo   2. 在模拟环境中充分测试
echo   3. 配置了合理的风险参数
echo   4. 有足够的风险承受能力
echo.
set /p CONFIRM="确定要继续吗? (输入 YES 继续): "

if not "%CONFIRM%"=="YES" (
    echo 已取消启动
    pause
    exit /b 0
)

REM 启动系统
echo.
echo 启动实盘交易系统...
echo.

python main.py --mode live --symbols "%SYMBOLS%" --interval %INTERVAL% --config "%CONFIG%" --log-level %LOG_LEVEL% --log-file "%LOG_FILE%"

echo.
echo 系统已停止
pause
