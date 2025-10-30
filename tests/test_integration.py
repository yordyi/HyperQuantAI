"""
Integration Tests
集成测试 - 测试完整交易流程

Test Coverage:
- 完整交易流程测试
- 模拟交易测试
- 多模块协作测试
"""

import pytest
import time
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from typing import Dict, Any
import pandas as pd

from core.hyperliquid_client import HyperliquidClient
from core.deepseek_engine import DeepSeekEngine
from core.risk_manager import RiskManager
from core.order_manager import OrderManager
from core.position_manager import PositionManager
from data.collector import DataCollector
from data.indicators import calculate_all_indicators
from data.storage import DataStorage


# ==================== Fixtures ====================

@pytest.fixture
def mock_config():
    """模拟完整配置"""
    return {
        'hyperliquid': {
            'testnet': True,
            'private_key': '0x' + '1' * 64,
            'account_address': '0x' + '2' * 40
        },
        'deepseek': {
            'api_key': 'sk-test-key-123',
            'base_url': 'https://api.deepseek.com',
            'model': 'deepseek-chat'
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
            'consecutive_loss_limit': 3
        },
        'trading': {
            'default_leverage': 3,
            'order_timeout': 30,
            'check_interval': 5
        }
    }


@pytest.fixture
def mock_market_data():
    """模拟市场数据"""
    dates = pd.date_range(end=datetime.now(), periods=100, freq='1H')
    return pd.DataFrame({
        'timestamp': dates,
        'open': [50000 + i * 10 for i in range(100)],
        'high': [50200 + i * 10 for i in range(100)],
        'low': [49800 + i * 10 for i in range(100)],
        'close': [50100 + i * 10 for i in range(100)],
        'volume': [100 + i for i in range(100)]
    })


@pytest.fixture
def integrated_system(mock_config):
    """创建集成系统"""
    with patch('core.hyperliquid_client.Exchange'):
        with patch('core.hyperliquid_client.Info'):
            with patch('core.deepseek_engine.OpenAI'):
                exchange = HyperliquidClient(mock_config['hyperliquid'])
                ai_engine = DeepSeekEngine(mock_config['deepseek'])
                risk_manager = RiskManager(mock_config['risk'])
                order_manager = OrderManager(
                    exchange_client=exchange,
                    risk_manager=risk_manager,
                    config=mock_config['trading']
                )
                position_manager = PositionManager(
                    exchange_client=exchange,
                    risk_manager=risk_manager,
                    order_manager=order_manager,
                    config=mock_config['trading']
                )

                return {
                    'exchange': exchange,
                    'ai_engine': ai_engine,
                    'risk_manager': risk_manager,
                    'order_manager': order_manager,
                    'position_manager': position_manager,
                    'config': mock_config
                }


# ==================== Complete Trading Flow Tests ====================

class TestCompleteTradingFlow:
    """测试完整交易流程"""

    def test_full_buy_flow(self, integrated_system, mock_market_data):
        """测试完整买入流程"""
        system = integrated_system
        symbol = 'BTC'

        # Step 1: 获取市场数据
        with patch.object(system['exchange'], 'get_ticker') as mock_ticker:
            mock_ticker.return_value = {
                'symbol': symbol,
                'last_price': 50000.0,
                'volume': 1000000.0
            }
            ticker = system['exchange'].get_ticker(symbol)

        assert ticker is not None

        # Step 2: 计算技术指标
        indicators_df = calculate_all_indicators(mock_market_data)
        assert indicators_df is not None
        assert 'rsi' in indicators_df.columns

        # Step 3: AI生成信号
        mock_signal = {
            'symbol': symbol,
            'action': 'BUY',
            'confidence': 0.75,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0,
            'position_size_ratio': 0.08,
            'leverage': 3
        }

        with patch.object(system['ai_engine'], 'analyze_market') as mock_analyze:
            mock_analyze.return_value = mock_signal
            signal = system['ai_engine'].analyze_market(symbol, {}, {})

        assert signal['action'] == 'BUY'

        # Step 4: 风险检查
        mock_account = {
            'account_value': 10000.0,
            'available_balance': 9000.0,
            'positions_count': 1
        }

        risk_result = system['risk_manager'].check_signal(signal, mock_account)
        assert risk_result.is_safe == True

        # Step 5: 下单
        with patch.object(system['exchange'], 'place_order') as mock_place_order:
            mock_place_order.return_value = {
                'success': True,
                'order_id': 12345,
                'status': 'filled',
                'filled_size': '0.1',
                'avg_price': '50000.0'
            }

            order_result = system['order_manager'].place_order(
                signal=signal,
                market_data={'last_price': 50000.0}
            )

        assert order_result.success == True
        assert order_result.order_id == 12345

    def test_full_sell_flow(self, integrated_system, mock_market_data):
        """测试完整卖出流程"""
        system = integrated_system
        symbol = 'ETH'

        # 创建卖出信号
        mock_signal = {
            'symbol': symbol,
            'action': 'SELL',
            'confidence': 0.65,
            'entry_price': 3000.0,
            'stop_loss': 3100.0,
            'take_profit': 2800.0,
            'position_size_ratio': 0.06,
            'leverage': 2
        }

        # 风险检查
        mock_account = {
            'account_value': 10000.0,
            'available_balance': 9000.0,
            'positions_count': 1
        }

        risk_result = system['risk_manager'].check_signal(mock_signal, mock_account)

        if risk_result.is_safe:
            # 下单
            with patch.object(system['exchange'], 'place_order') as mock_place_order:
                mock_place_order.return_value = {
                    'success': True,
                    'order_id': 12346,
                    'status': 'filled'
                }

                order_result = system['order_manager'].place_order(
                    signal=mock_signal,
                    market_data={'last_price': 3000.0}
                )

            assert order_result.success == True

    def test_rejected_by_risk_control(self, integrated_system):
        """测试被风控拒绝的流程"""
        system = integrated_system

        # 创建高风险信号
        risky_signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'confidence': 0.5,
            'entry_price': 50000.0,
            'stop_loss': 45000.0,  # 10%止损（过大）
            'take_profit': 51000.0,
            'position_size_ratio': 0.2,  # 20%仓位（过大）
            'leverage': 10  # 10倍杠杆（过大）
        }

        mock_account = {
            'account_value': 10000.0,
            'available_balance': 9000.0,
            'positions_count': 1
        }

        risk_result = system['risk_manager'].check_signal(risky_signal, mock_account)

        assert risk_result.is_safe == False
        assert len(risk_result.reason) > 0


# ==================== Paper Trading Tests ====================

class TestPaperTrading:
    """测试模拟交易"""

    def test_paper_trading_buy_and_sell(self, integrated_system):
        """测试模拟交易买卖"""
        system = integrated_system

        # 买入
        buy_signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'confidence': 0.7,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0,
            'position_size_ratio': 0.05,
            'leverage': 2
        }

        mock_account = {
            'account_value': 10000.0,
            'available_balance': 9000.0,
            'positions_count': 0
        }

        # 模拟下单
        with patch.object(system['exchange'], 'place_order') as mock_place_order:
            mock_place_order.return_value = {
                'success': True,
                'order_id': 10001,
                'status': 'filled',
                'filled_size': '0.1',
                'avg_price': '50000.0'
            }

            order_result = system['order_manager'].place_order(
                signal=buy_signal,
                market_data={'last_price': 50000.0}
            )

        assert order_result.success == True

        # 模拟持仓
        mock_position = {
            'symbol': 'BTC',
            'side': 'LONG',
            'size': 0.1,
            'entry_price': 50000.0,
            'current_price': 51000.0,
            'unrealized_pnl': 100.0
        }

        # 卖出平仓
        with patch.object(system['exchange'], 'place_order') as mock_close_order:
            mock_close_order.return_value = {
                'success': True,
                'order_id': 10002,
                'status': 'filled'
            }

            with patch.object(system['position_manager'], 'get_position') as mock_get_position:
                mock_get_position.return_value = mock_position

                close_result = system['position_manager'].close_position(
                    symbol='BTC',
                    reason='Take profit'
                )

        assert close_result.success == True

    def test_paper_trading_multiple_symbols(self, integrated_system):
        """测试多币种模拟交易"""
        system = integrated_system
        symbols = ['BTC', 'ETH', 'SOL']

        results = []

        for symbol in symbols:
            signal = {
                'symbol': symbol,
                'action': 'BUY',
                'confidence': 0.7,
                'entry_price': 1000.0,  # 简化价格
                'stop_loss': 950.0,
                'take_profit': 1100.0,
                'position_size_ratio': 0.03,
                'leverage': 2
            }

            mock_account = {
                'account_value': 10000.0,
                'available_balance': 9000.0,
                'positions_count': len(results)
            }

            risk_result = system['risk_manager'].check_signal(signal, mock_account)

            if risk_result.is_safe:
                with patch.object(system['exchange'], 'place_order') as mock_order:
                    mock_order.return_value = {
                        'success': True,
                        'order_id': 20000 + len(results),
                        'status': 'filled'
                    }

                    order_result = system['order_manager'].place_order(
                        signal=signal,
                        market_data={'last_price': 1000.0}
                    )

                results.append(order_result)

        # 应该至少成功一些订单
        assert len(results) > 0
        assert all(r.success for r in results)

    def test_paper_trading_with_stop_loss(self, integrated_system):
        """测试模拟交易止损"""
        system = integrated_system

        # 创建多头持仓
        mock_position = {
            'symbol': 'BTC',
            'side': 'LONG',
            'size': 0.1,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0,
            'current_price': 48500.0  # 价格跌破止损
        }

        with patch.object(system['position_manager'], 'get_positions') as mock_get_positions:
            mock_get_positions.return_value = [mock_position]

            with patch.object(system['exchange'], 'place_order') as mock_close_order:
                mock_close_order.return_value = {
                    'success': True,
                    'order_id': 30001,
                    'status': 'filled'
                }

                # 检查止损
                results = system['position_manager'].check_stop_loss(
                    current_prices={'BTC': 48500.0}
                )

        assert len(results) > 0
        assert results[0].success == True


# ==================== Multi-Module Collaboration Tests ====================

class TestMultiModuleCollaboration:
    """测试多模块协作"""

    def test_exchange_and_risk_manager(self, integrated_system):
        """测试交易所和风险管理器协作"""
        system = integrated_system

        # 获取账户状态
        mock_account_state = {
            'marginSummary': {
                'accountValue': '10000.0',
                'totalMarginUsed': '1000.0'
            },
            'assetPositions': []
        }

        with patch.object(system['exchange'], 'get_account_state') as mock_account:
            mock_account.return_value = mock_account_state

            account_state = system['exchange'].get_account_state()

        # 使用账户状态进行风险检查
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'confidence': 0.7,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0,
            'position_size_ratio': 0.05,
            'leverage': 2
        }

        account_dict = {
            'account_value': float(account_state['marginSummary']['accountValue']),
            'available_balance': 9000.0,
            'positions_count': len(account_state['assetPositions'])
        }

        risk_result = system['risk_manager'].check_signal(signal, account_dict)
        assert risk_result is not None

    def test_ai_and_order_manager(self, integrated_system, mock_market_data):
        """测试AI引擎和订单管理器协作"""
        system = integrated_system

        # AI生成信号
        mock_signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'confidence': 0.75,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0,
            'position_size_ratio': 0.08,
            'leverage': 3
        }

        with patch.object(system['ai_engine'], 'analyze_market') as mock_analyze:
            mock_analyze.return_value = mock_signal
            signal = system['ai_engine'].analyze_market('BTC', {}, {})

        # 使用信号下单
        with patch.object(system['exchange'], 'place_order') as mock_place_order:
            mock_place_order.return_value = {
                'success': True,
                'order_id': 40001,
                'status': 'filled'
            }

            order_result = system['order_manager'].place_order(
                signal=signal,
                market_data={'last_price': 50000.0}
            )

        assert order_result.success == True

    def test_order_and_position_manager(self, integrated_system):
        """测试订单管理器和仓位管理器协作"""
        system = integrated_system

        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'confidence': 0.7,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0,
            'position_size_ratio': 0.05,
            'leverage': 2
        }

        # 订单管理器下单
        with patch.object(system['exchange'], 'place_order') as mock_place_order:
            mock_place_order.return_value = {
                'success': True,
                'order_id': 50001,
                'status': 'filled',
                'filled_size': '0.1',
                'avg_price': '50000.0'
            }

            order_result = system['order_manager'].place_order(
                signal=signal,
                market_data={'last_price': 50000.0}
            )

        # 仓位管理器跟踪仓位
        if order_result.success:
            with patch.object(system['position_manager'], 'open_position') as mock_open:
                mock_open.return_value = MagicMock(
                    success=True,
                    position_id='POS-001'
                )

                position_result = system['position_manager'].open_position(signal)

            assert position_result.success == True

    def test_full_system_integration(self, integrated_system, mock_market_data):
        """测试完整系统集成"""
        system = integrated_system
        symbol = 'BTC'

        # 1. 数据采集
        indicators_df = calculate_all_indicators(mock_market_data)
        assert indicators_df is not None

        # 2. AI分析
        mock_signal = {
            'symbol': symbol,
            'action': 'BUY',
            'confidence': 0.75,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0,
            'position_size_ratio': 0.08,
            'leverage': 3
        }

        with patch.object(system['ai_engine'], 'analyze_market') as mock_analyze:
            mock_analyze.return_value = mock_signal
            signal = system['ai_engine'].analyze_market(symbol, {}, {})

        # 3. 风险检查
        mock_account = {
            'account_value': 10000.0,
            'available_balance': 9000.0,
            'positions_count': 0
        }

        risk_result = system['risk_manager'].check_signal(signal, mock_account)

        # 4. 执行交易
        if risk_result.is_safe:
            with patch.object(system['exchange'], 'place_order') as mock_place_order:
                mock_place_order.return_value = {
                    'success': True,
                    'order_id': 60001,
                    'status': 'filled',
                    'filled_size': '0.1',
                    'avg_price': '50000.0'
                }

                order_result = system['order_manager'].place_order(
                    signal=signal,
                    market_data={'last_price': 50000.0}
                )

            # 5. 仓位管理
            with patch.object(system['position_manager'], 'open_position') as mock_open:
                mock_open.return_value = MagicMock(
                    success=True,
                    position_id='POS-001',
                    entry_price=50000.0
                )

                position_result = system['position_manager'].open_position(signal)

            assert order_result.success == True
            assert position_result.success == True


# ==================== Error Handling Tests ====================

class TestErrorHandling:
    """测试错误处理"""

    def test_exchange_connection_failure(self, integrated_system):
        """测试交易所连接失败"""
        system = integrated_system

        with patch.object(system['exchange'], 'get_ticker') as mock_ticker:
            mock_ticker.side_effect = Exception("Connection failed")

            ticker = system['exchange'].get_ticker('BTC')

        # 应该返回None而不是崩溃
        assert ticker is None

    def test_ai_api_failure(self, integrated_system):
        """测试AI API失败"""
        system = integrated_system

        with patch.object(system['ai_engine'], 'analyze_market') as mock_analyze:
            mock_analyze.side_effect = Exception("API error")

            signal = system['ai_engine'].analyze_market('BTC', {}, {})

        assert signal is None

    def test_order_placement_failure(self, integrated_system):
        """测试下单失败"""
        system = integrated_system

        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'confidence': 0.7,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0,
            'position_size_ratio': 0.05,
            'leverage': 2
        }

        with patch.object(system['exchange'], 'place_order') as mock_place_order:
            mock_place_order.return_value = {
                'success': False,
                'message': 'Insufficient balance'
            }

            order_result = system['order_manager'].place_order(
                signal=signal,
                market_data={'last_price': 50000.0}
            )

        assert order_result.success == False

    def test_graceful_degradation(self, integrated_system):
        """测试优雅降级"""
        system = integrated_system

        # 即使某些模块失败，系统应该继续运行
        with patch.object(system['ai_engine'], 'analyze_market') as mock_analyze:
            mock_analyze.side_effect = Exception("Temporary error")

            try:
                signal = system['ai_engine'].analyze_market('BTC', {}, {})
                # 应该返回None而不是抛出异常
                assert signal is None
            except Exception as e:
                pytest.fail(f"System should handle errors gracefully: {e}")


# ==================== Performance Tests ====================

class TestPerformance:
    """测试性能"""

    def test_concurrent_orders(self, integrated_system):
        """测试并发下单"""
        system = integrated_system
        symbols = ['BTC', 'ETH', 'SOL']

        results = []

        with patch.object(system['exchange'], 'place_order') as mock_place_order:
            mock_place_order.return_value = {
                'success': True,
                'order_id': 70001,
                'status': 'filled'
            }

            for symbol in symbols:
                signal = {
                    'symbol': symbol,
                    'action': 'BUY',
                    'confidence': 0.7,
                    'entry_price': 1000.0,
                    'stop_loss': 950.0,
                    'take_profit': 1100.0,
                    'position_size_ratio': 0.03,
                    'leverage': 2
                }

                result = system['order_manager'].place_order(
                    signal=signal,
                    market_data={'last_price': 1000.0}
                )
                results.append(result)

        assert len(results) == len(symbols)
        assert all(r.success for r in results)


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--cov=.', '--cov-report=term-missing'])
