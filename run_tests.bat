@echo off
REM HyperQuant AI 测试运行脚本 (Windows)
REM Test runner script for HyperQuant AI

echo ========================================
echo   HyperQuant AI Test Suite
echo ========================================
echo.

REM 检查pytest是否安装
pytest --version >nul 2>&1
if errorlevel 1 (
    echo Error: pytest is not installed
    echo Please run: pip install -r requirements-test.txt
    pause
    exit /b 1
)

REM 解析命令行参数
set MODE=%1
if "%MODE%"=="" set MODE=all

if "%MODE%"=="unit" (
    echo Running unit tests...
    pytest tests/ -m unit -v
    goto :end
)

if "%MODE%"=="integration" (
    echo Running integration tests...
    pytest tests/ -m integration -v
    goto :end
)

if "%MODE%"=="exchange" (
    echo Running exchange tests...
    pytest tests/test_exchange.py -v
    goto :end
)

if "%MODE%"=="ai" (
    echo Running AI engine tests...
    pytest tests/test_ai_engine.py -v
    goto :end
)

if "%MODE%"=="risk" (
    echo Running risk manager tests...
    pytest tests/test_risk_manager.py -v
    goto :end
)

if "%MODE%"=="coverage" (
    echo Running tests with coverage report...
    pytest tests/ --cov=core --cov=data --cov-report=term-missing --cov-report=html
    echo.
    echo Coverage report generated in htmlcov\index.html
    goto :end
)

if "%MODE%"=="quick" (
    echo Running quick tests (excluding slow tests)...
    pytest tests/ -m "not slow" -v
    goto :end
)

if "%MODE%"=="all" (
    echo Running all tests...
    pytest tests/ -v
    goto :end
)

if "%MODE%"=="help" (
    echo Usage: run_tests.bat [MODE]
    echo.
    echo Available modes:
    echo   all         - Run all tests (default)
    echo   unit        - Run only unit tests
    echo   integration - Run only integration tests
    echo   exchange    - Run exchange module tests
    echo   ai          - Run AI engine tests
    echo   risk        - Run risk manager tests
    echo   coverage    - Run tests with coverage report
    echo   quick       - Run quick tests (exclude slow tests)
    echo   help        - Show this help message
    echo.
    echo Examples:
    echo   run_tests.bat            # Run all tests
    echo   run_tests.bat unit       # Run unit tests only
    echo   run_tests.bat coverage   # Generate coverage report
    goto :end
)

echo Unknown mode: %MODE%
echo Run 'run_tests.bat help' for usage information
exit /b 1

:end
if errorlevel 1 (
    echo.
    echo X Some tests failed
    pause
    exit /b 1
) else (
    echo.
    echo √ All tests passed!
    pause
    exit /b 0
)
