"""
Pytest configuration and shared fixtures
pytest 配置和共享 fixtures
"""

import pytest
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


# ==================== Pytest Configuration ====================

def pytest_configure(config):
    """
    Pytest configuration hook
    """
    config.addinivalue_line(
        "markers", "unit: Unit tests for individual components"
    )
    config.addinivalue_line(
        "markers", "integration: Integration tests for multiple components"
    )
    config.addinivalue_line(
        "markers", "slow: Tests that take a long time to run"
    )
    config.addinivalue_line(
        "markers", "exchange: Tests that interact with exchange APIs"
    )
    config.addinivalue_line(
        "markers", "ai: Tests that interact with AI APIs"
    )
    config.addinivalue_line(
        "markers", "risk: Tests related to risk management"
    )
    config.addinivalue_line(
        "markers", "paper: Tests for paper trading mode"
    )
    config.addinivalue_line(
        "markers", "live: Tests for live trading mode (use with caution)"
    )


# ==================== Shared Fixtures ====================

@pytest.fixture(scope="session")
def project_root():
    """Get project root directory"""
    return Path(__file__).parent.parent


@pytest.fixture(scope="session")
def test_data_dir(project_root):
    """Get test data directory"""
    return project_root / "tests" / "test_data"


@pytest.fixture
def sample_config():
    """Sample configuration for testing"""
    return {
        'hyperliquid': {
            'testnet': True,
            'private_key': '0x' + '1' * 64,
            'account_address': '0x' + '2' * 40
        },
        'deepseek': {
            'api_key': 'sk-test-key-123',
            'base_url': 'https://api.deepseek.com',
            'model': 'deepseek-chat',
            'max_tokens': 2000,
            'temperature': 0.7
        },
        'risk': {
            'max_position_size': 0.1,
            'max_leverage': 5,
            'max_daily_loss': 0.05,
            'max_drawdown': 0.15,
            'min_profit_ratio': 0.015,
            'max_loss_ratio': 0.01,
            'position_limit': 5,
            'daily_trade_limit': 20,
            'consecutive_loss_limit': 3,
            'high_volatility_threshold': 0.05
        },
        'trading': {
            'default_leverage': 3,
            'order_timeout': 30,
            'check_interval': 5
        },
        'database': {
            'path': ':memory:'  # Use in-memory database for tests
        }
    }


@pytest.fixture
def sample_market_data():
    """Sample market data for testing"""
    import pandas as pd
    from datetime import datetime, timedelta

    dates = pd.date_range(
        end=datetime.now(),
        periods=100,
        freq='1H'
    )

    return pd.DataFrame({
        'timestamp': dates,
        'open': [50000.0 + i * 10 for i in range(100)],
        'high': [50200.0 + i * 10 for i in range(100)],
        'low': [49800.0 + i * 10 for i in range(100)],
        'close': [50100.0 + i * 10 for i in range(100)],
        'volume': [100.0 + i for i in range(100)]
    })


@pytest.fixture
def sample_buy_signal():
    """Sample buy signal for testing"""
    return {
        'symbol': 'BTC',
        'action': 'BUY',
        'confidence': 0.75,
        'entry_price': 50000.0,
        'stop_loss': 49000.0,
        'take_profit': 52000.0,
        'position_size_ratio': 0.08,
        'leverage': 3,
        'reasoning': 'Strong uptrend with RSI momentum'
    }


@pytest.fixture
def sample_sell_signal():
    """Sample sell signal for testing"""
    return {
        'symbol': 'ETH',
        'action': 'SELL',
        'confidence': 0.65,
        'entry_price': 3000.0,
        'stop_loss': 3100.0,
        'take_profit': 2800.0,
        'position_size_ratio': 0.06,
        'leverage': 2,
        'reasoning': 'Bearish divergence on MACD'
    }


@pytest.fixture
def sample_account_state():
    """Sample account state for testing"""
    return {
        'account_value': 10000.0,
        'available_balance': 9000.0,
        'margin_used': 1000.0,
        'unrealized_pnl': 100.0,
        'positions_count': 2,
        'total_equity': 10100.0
    }


@pytest.fixture
def sample_position():
    """Sample position for testing"""
    return {
        'symbol': 'BTC',
        'side': 'LONG',
        'size': 0.1,
        'entry_price': 50000.0,
        'current_price': 51000.0,
        'unrealized_pnl': 100.0,
        'stop_loss': 49000.0,
        'take_profit': 52000.0,
        'leverage': 3,
        'liquidation_price': 45000.0,
        'margin_used': 500.0
    }


# ==================== Cleanup Fixtures ====================

@pytest.fixture(autouse=True)
def reset_singletons():
    """
    Reset singleton instances between tests
    """
    yield
    # Add cleanup logic here if needed


@pytest.fixture(autouse=True)
def cleanup_test_files(tmp_path):
    """
    Cleanup test files after each test
    """
    yield
    # Cleanup logic here


# ==================== Mock Fixtures ====================

@pytest.fixture
def mock_exchange_response():
    """Mock exchange API response"""
    return {
        'status': 'ok',
        'response': {
            'type': 'order',
            'data': {
                'statuses': [{
                    'filled': {
                        'oid': 12345,
                        'totalSz': '0.1',
                        'avgPx': '50000.0'
                    }
                }]
            }
        }
    }


@pytest.fixture
def mock_ai_response():
    """Mock AI API response"""
    return {
        'action': 'BUY',
        'confidence': 0.75,
        'entry_price': 50000.0,
        'stop_loss': 49000.0,
        'take_profit': 52000.0,
        'position_size_ratio': 0.08,
        'leverage': 3,
        'reasoning': 'Test signal'
    }
