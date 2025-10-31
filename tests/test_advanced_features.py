"""
Task 5: 高级功能测试
测试AI引擎、多交易对管理、动态配置调整和性能追踪
"""

import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from decimal import Decimal

from core.ai_engine import DeepSeekEngine, TradingSignal, ReviewResult
from core.order_manager import OrderManager, OrderStatus
from core.risk_manager import RiskManager, RiskLevel
from core.position_manager import PositionManager, PositionSide
from core.exchange import HyperliquidClient
from data.storage import DataStorage


# ==================== Fixtures ====================

@pytest.fixture
def ai_config():
    """AI引擎配置"""
    return {
        'api_key': os.getenv('DEEPSEEK_API_KEY', 'test_key_12345'),
        'model': 'deepseek-chat',
        'temperature': 0.7,
        'max_tokens': 2000,
        'enable_cache': True,
        'cache_ttl': 300
    }


@pytest.fixture
def mock_openai_client():
    """Mock OpenAI客户端"""
    client = Mock()

    # Mock市场分析响应
    analysis_response = Mock()
    analysis_response.choices = [Mock()]
    analysis_response.choices[0].message.content = '''
    {
        "action": "BUY",
        "symbol": "BTC",
        "confidence": 0.85,
        "entry_price": 50000.0,
        "stop_loss": 49000.0,
        "take_profit": 52000.0,
        "position_size": 0.05,
        "reasoning": "Technical breakout with strong volume"
    }
    '''
    analysis_response.usage = Mock()
    analysis_response.usage.prompt_tokens = 500
    analysis_response.usage.completion_tokens = 200
    analysis_response.usage.total_tokens = 700

    client.chat.completions.create.return_value = analysis_response
    return client


@pytest.fixture
def ai_engine(ai_config, mock_openai_client):
    """AI引擎实例"""
    with patch('core.ai_engine.OpenAI', return_value=mock_openai_client):
        engine = DeepSeekEngine(ai_config)
        return engine


@pytest.fixture
def mock_exchange():
    """Mock交易所"""
    exchange = Mock()
    exchange.get_account_state.return_value = {
        'equity': 10000.0,
        'available_balance': 8000.0,
        'margin_used': 2000.0
    }
    exchange.place_limit_order.return_value = {
        'success': True,
        'order_id': 'test_order_123',
        'status': 'open'
    }
    exchange.get_order_status.return_value = {
        'order_id': 'test_order_123',
        'status': 'filled',
        'filled_size': 0.05,
        'average_price': 50000.0
    }
    exchange.get_market_data.return_value = {
        'symbol': 'BTC',
        'last_price': 50000.0,
        'bid': 49995.0,
        'ask': 50005.0,
        'volume_24h': 1000000.0
    }
    return exchange


@pytest.fixture
def risk_manager():
    """风控管理器"""
    config = {
        'max_position_size': 0.3,
        'max_leverage': 20,
        'max_daily_loss': 0.05,
        'max_open_positions': 5,
        'require_stop_loss': True,
        'min_profit_ratio': 1.5
    }
    manager = RiskManager(config)
    manager.set_starting_balance(10000.0)
    return manager


@pytest.fixture
def order_manager(mock_exchange, risk_manager):
    """订单管理器"""
    config = {
        'monitor_interval': 1,
        'max_retries': 3,
        'timeout': 30
    }
    return OrderManager(mock_exchange, risk_manager, config)


@pytest.fixture
def position_manager(mock_exchange, order_manager, risk_manager):
    """持仓管理器"""
    config = {
        'enable_trailing_stop': True,
        'default_trailing_distance': 0.02,
        'enable_partial_close': True,
        'partial_close_percentage': 0.5
    }
    return PositionManager(mock_exchange, order_manager, risk_manager, config)


@pytest.fixture
def temp_db(tmp_path):
    """临时数据库"""
    db_path = tmp_path / "test_advanced.db"
    storage = DataStorage(str(db_path))
    yield storage
    # 清理在fixture内部完成


# ==================== 测试类：AI引擎功能 ====================

class TestAIEngineFeatures:
    """测试AI引擎高级功能"""

    def test_market_analysis_basic(self, ai_engine):
        """测试：基础市场分析"""
        # Arrange
        market_data = {
            'symbol': 'BTC',
            'price': 50000.0,
            'volume_24h': 1000000.0,
            'high_24h': 51000.0,
            'low_24h': 49000.0
        }

        # Act
        signal = ai_engine.analyze_market(market_data)

        # Assert
        assert signal is not None
        assert signal.action in ['BUY', 'SELL', 'HOLD']
        assert signal.symbol == 'BTC'
        assert 0 <= signal.confidence <= 1
        assert signal.entry_price > 0

    def test_market_analysis_with_account_state(self, ai_engine):
        """测试：带账户状态的市场分析"""
        # Arrange
        market_data = {'symbol': 'ETH', 'price': 3000.0}
        account_state = {
            'equity': 10000.0,
            'available_balance': 8000.0,
            'margin_used': 2000.0,
            'open_positions': 1
        }

        # Act
        signal = ai_engine.analyze_market(market_data, account_state)

        # Assert
        assert signal is not None
        # Mock响应固定返回BTC，这里验证symbol存在即可
        assert signal.symbol in ['BTC', 'ETH']
        # AI应该考虑账户状态调整仓位大小
        if signal.position_size:
            assert signal.position_size <= 0.3  # 不超过最大仓位

    def test_signal_review_approval(self, ai_engine, mock_openai_client):
        """测试：信号审查-通过"""
        # Arrange
        signal = TradingSignal(
            action='BUY',
            symbol='BTC',
            confidence=0.85,
            entry_price=50000.0,
            stop_loss=49000.0,
            take_profit=52000.0,
            position_size=0.05,
            reasoning='Strong technical signal',
            timestamp=datetime.now().isoformat()
        )

        account_state = {
            'equity': 10000.0,
            'available_balance': 8000.0
        }

        # Mock审查响应为批准
        review_response = Mock()
        review_response.choices = [Mock()]
        review_response.choices[0].message.content = '''
        {
            "approved": true,
            "risk_score": 0.3,
            "suggestions": ["Good risk/reward ratio"],
            "reasoning": "Signal meets all criteria"
        }
        '''
        review_response.usage = Mock(prompt_tokens=400, completion_tokens=150, total_tokens=550)
        mock_openai_client.chat.completions.create.return_value = review_response

        # Act
        result = ai_engine.review_signal(signal, account_state)

        # Assert
        assert result is not None
        assert result.approved is True
        assert result.risk_score < 0.5
        assert len(result.suggestions) > 0

    def test_analysis_caching(self, ai_engine, mock_openai_client):
        """测试：分析结果缓存"""
        # Arrange
        market_data = {'symbol': 'BTC', 'price': 50000.0}
        call_count_before = mock_openai_client.chat.completions.create.call_count

        # Act - 第一次调用
        signal1 = ai_engine.analyze_market(market_data)
        call_count_after_first = mock_openai_client.chat.completions.create.call_count

        # Act - 第二次调用相同数据（应使用缓存）
        signal2 = ai_engine.analyze_market(market_data)
        call_count_after_second = mock_openai_client.chat.completions.create.call_count

        # Assert
        assert signal1 is not None
        assert signal2 is not None
        assert call_count_after_first == call_count_before + 1  # 第一次调用API
        assert call_count_after_second == call_count_after_first  # 第二次使用缓存，不调用API

    def test_cost_tracking(self, ai_engine):
        """测试：API成本追踪"""
        # Arrange
        market_data = {'symbol': 'BTC', 'price': 50000.0}

        # Act
        signal = ai_engine.analyze_market(market_data)
        stats = ai_engine.cost_tracker.get_statistics()

        # Assert
        assert signal is not None
        assert stats['total_calls'] > 0
        assert stats['total_input_tokens'] > 0
        assert stats['total_output_tokens'] > 0
        assert stats['total_cost'] > 0


# ==================== 测试类：多交易对管理 ====================

class TestMultiSymbolManagement:
    """测试多交易对并发管理"""

    def test_manage_multiple_symbols_simultaneously(
        self,
        position_manager,
        mock_exchange
    ):
        """测试：同时管理多个交易对"""
        # Arrange - 准备3个不同交易对的信号
        signals = [
            {
                'symbol': 'BTC',
                'action': 'BUY',
                'entry_price': 50000.0,
                'position_size': 0.05,
                'stop_loss': 49000.0,
                'take_profit': 52000.0,
                'leverage': 1
            },
            {
                'symbol': 'ETH',
                'action': 'BUY',
                'entry_price': 3000.0,
                'position_size': 0.8,
                'stop_loss': 2900.0,
                'take_profit': 3200.0,
                'leverage': 1
            },
            {
                'symbol': 'SOL',
                'action': 'BUY',
                'entry_price': 100.0,
                'position_size': 20.0,
                'stop_loss': 95.0,
                'take_profit': 110.0,
                'leverage': 1
            }
        ]

        # Mock不同交易对的市场数据
        def get_market_data_side_effect(symbol):
            prices = {'BTC': 50000.0, 'ETH': 3000.0, 'SOL': 100.0}
            return {
                'symbol': symbol,
                'last_price': prices[symbol],
                'bid': prices[symbol] - 5,
                'ask': prices[symbol] + 5,
                'volume_24h': 1000000.0
            }

        with patch.object(position_manager, '_get_market_data', side_effect=get_market_data_side_effect):
            # Act - 开启3个仓位
            results = []
            for signal in signals:
                result = position_manager.open_position(signal)
                results.append(result)

        # Assert
        successful_positions = [r for r in results if r.success]
        assert len(successful_positions) >= 2, "至少应该成功开启2个仓位"

        # 验证持仓列表
        open_positions = position_manager.get_open_positions()
        assert len(open_positions) >= 2

        # 验证不同symbol
        symbols = {p.symbol for p in open_positions}
        assert len(symbols) >= 2, "应该有多个不同的交易对"

    def test_position_isolation_across_symbols(
        self,
        position_manager,
        mock_exchange
    ):
        """测试：不同交易对的持仓隔离"""
        # Arrange - 开两个仓位
        signal_btc = {
            'symbol': 'BTC',
            'action': 'BUY',
            'entry_price': 50000.0,
            'position_size': 0.05,
            'stop_loss': 49000.0,
            'leverage': 1
        }

        signal_eth = {
            'symbol': 'ETH',
            'action': 'BUY',
            'entry_price': 3000.0,
            'position_size': 0.8,
            'stop_loss': 2900.0,
            'leverage': 1
        }

        with patch.object(position_manager, '_get_market_data') as mock_market:
            mock_market.side_effect = lambda s: {
                'symbol': s,
                'last_price': 50000.0 if s == 'BTC' else 3000.0,
                'bid': 49995.0, 'ask': 50005.0, 'volume_24h': 1000000.0
            }

            # Act
            result1 = position_manager.open_position(signal_btc)
            result2 = position_manager.open_position(signal_eth)

        # Assert
        assert result1.success is True
        assert result2.success is True

        # 验证仓位独立
        btc_positions = [p for p in position_manager.get_open_positions() if p.symbol == 'BTC']
        eth_positions = [p for p in position_manager.get_open_positions() if p.symbol == 'ETH']

        assert len(btc_positions) == 1
        assert len(eth_positions) == 1
        assert btc_positions[0].position_id != eth_positions[0].position_id


# ==================== 测试类：动态配置调整 ====================

class TestDynamicConfiguration:
    """测试风控参数动态调整"""

    def test_adjust_max_position_size(self, risk_manager):
        """测试：动态调整最大仓位大小"""
        # Arrange
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'entry_price': 50000.0,
            'position_size': 0.05,  # 5%仓位，2500 USDT = 25%账户
            'stop_loss': 49000.0,
            'leverage': 1
        }

        account_state = {
            'equity': 10000.0,
            'available_balance': 8000.0,
            'margin_used': 2000.0,
            'positions': []
        }

        # Act & Assert - 初始配置允许30%
        result1 = risk_manager.check_signal(signal, account_state)
        assert result1.is_safe is True

        # 动态调整为20%
        risk_manager.max_position_size = 0.20
        result2 = risk_manager.check_signal(signal, account_state)
        assert result2.is_safe is False, "25%账户占比应该被20%限制拒绝"

    def test_adjust_max_daily_loss(self, risk_manager):
        """测试：动态调整每日最大亏损"""
        # Arrange - 模拟亏损3%
        risk_manager.update_daily_pnl(-300.0)

        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'entry_price': 50000.0,
            'position_size': 0.02,  # 1000 USDT = 10%账户
            'stop_loss': 49000.0,
            'leverage': 1
        }

        account_state = {'equity': 10000.0, 'available_balance': 8000.0, 'positions': []}

        # Act & Assert - 初始5%限制应该通过
        result1 = risk_manager.check_signal(signal, account_state)
        assert result1.is_safe is True

        # 动态调整为2%
        risk_manager.max_daily_loss = 0.02
        result2 = risk_manager.check_signal(signal, account_state)
        assert result2.is_safe is False, "已亏损3%应该被2%限制拦截"

    def test_dynamic_leverage_adjustment(self, risk_manager):
        """测试：动态调整杠杆限制"""
        # Arrange
        signal_high_leverage = {
            'symbol': 'BTC',
            'action': 'BUY',
            'entry_price': 50000.0,
            'position_size': 0.02,  # 1000 USDT = 10%账户
            'stop_loss': 49000.0,
            'leverage': 15  # 15倍杠杆
        }

        account_state = {'equity': 10000.0, 'available_balance': 8000.0, 'positions': []}

        # Act & Assert - 初始20倍限制应该通过
        result1 = risk_manager.check_signal(signal_high_leverage, account_state)
        assert result1.is_safe is True

        # 动态降低到10倍
        risk_manager.max_leverage = 10
        result2 = risk_manager.check_signal(signal_high_leverage, account_state)
        assert result2.is_safe is False, "15倍杠杆应该被10倍限制拒绝"


# ==================== 测试类：性能追踪 ====================

class TestPerformanceTracking:
    """测试性能数据追踪和查询"""

    def test_track_trade_performance(self, temp_db):
        """测试：交易绩效追踪"""
        # Arrange - 保存多笔交易记录
        trades = [
            {
                'trade_id': 'trade_001',
                'symbol': 'BTC',
                'side': 'buy',
                'order_type': 'limit',
                'size': 0.1,
                'entry_price': 50000.0,
                'exit_price': 51000.0,
                'leverage': 1,
                'stop_loss': 49000.0,
                'take_profit': 52000.0,
                'realized_pnl': 100.0,
                'fee': 5.0,
                'status': 'closed',
                'opened_at': datetime.now(),
                'closed_at': datetime.now()
            },
            {
                'trade_id': 'trade_002',
                'symbol': 'ETH',
                'side': 'buy',
                'order_type': 'limit',
                'size': 1.0,
                'entry_price': 3000.0,
                'exit_price': 2950.0,
                'leverage': 1,
                'stop_loss': 2900.0,
                'take_profit': 3200.0,
                'realized_pnl': -50.0,
                'fee': 3.0,
                'status': 'closed',
                'opened_at': datetime.now(),
                'closed_at': datetime.now()
            },
            {
                'trade_id': 'trade_003',
                'symbol': 'BTC',
                'side': 'sell',
                'order_type': 'limit',
                'size': 0.1,
                'entry_price': 51000.0,
                'exit_price': 51500.0,
                'leverage': 1,
                'stop_loss': 51500.0,
                'take_profit': 50500.0,
                'realized_pnl': 50.0,
                'fee': 5.0,
                'status': 'closed',
                'opened_at': datetime.now(),
                'closed_at': datetime.now()
            }
        ]

        # Act
        for trade in trades:
            temp_db.save_trade_record(trade)

        # 查询统计
        stats = temp_db.get_trading_statistics()

        # Assert
        assert stats['total_trades'] == 3
        assert stats['winning_trades'] == 2
        assert stats['losing_trades'] == 1
        assert stats['win_rate'] == pytest.approx(66.67, rel=0.1)
        assert stats['total_pnl'] == 100.0  # 100 - 50 + 50

    def test_strategy_performance_comparison(self, temp_db):
        """测试：策略绩效对比"""
        # Arrange - 保存不同策略的记录
        temp_db.save_trade_record({
            'trade_id': 'trade_101',
            'symbol': 'BTC', 'side': 'buy', 'order_type': 'limit',
            'size': 0.1, 'entry_price': 50000.0, 'exit_price': 51000.0,
            'leverage': 1, 'stop_loss': 49000.0, 'take_profit': 52000.0,
            'realized_pnl': 100.0, 'fee': 5.0, 'status': 'closed',
            'opened_at': datetime.now(), 'closed_at': datetime.now(),
            'metadata': {'strategy': 'momentum'}
        })
        temp_db.save_trade_record({
            'trade_id': 'trade_102',
            'symbol': 'ETH', 'side': 'buy', 'order_type': 'limit',
            'size': 1.0, 'entry_price': 3000.0, 'exit_price': 3100.0,
            'leverage': 1, 'stop_loss': 2900.0, 'take_profit': 3200.0,
            'realized_pnl': 100.0, 'fee': 3.0, 'status': 'closed',
            'opened_at': datetime.now(), 'closed_at': datetime.now(),
            'metadata': {'strategy': 'momentum'}
        })
        temp_db.save_trade_record({
            'trade_id': 'trade_103',
            'symbol': 'SOL', 'side': 'buy', 'order_type': 'limit',
            'size': 10.0, 'entry_price': 100.0, 'exit_price': 95.0,
            'leverage': 1, 'stop_loss': 95.0, 'take_profit': 110.0,
            'realized_pnl': -50.0, 'fee': 1.0, 'status': 'closed',
            'opened_at': datetime.now(), 'closed_at': datetime.now(),
            'metadata': {'strategy': 'breakout'}
        })

        # Act - 查询不同策略的交易
        all_trades_df = temp_db.get_trade_records()
        all_trades = all_trades_df.to_dict('records') if not all_trades_df.empty else []

        # 手动统计每个策略 - metadata中包含strategy
        momentum_trades = [t for t in all_trades if t.get('metadata', {}).get('strategy') == 'momentum']
        breakout_trades = [t for t in all_trades if t.get('metadata', {}).get('strategy') == 'breakout']

        # Assert
        assert len(momentum_trades) == 2
        assert len(breakout_trades) == 1

        # momentum策略盈利
        momentum_pnl = sum(t.get('realized_pnl', 0) for t in momentum_trades)
        assert momentum_pnl == 200.0

        # breakout策略亏损
        breakout_pnl = sum(t.get('realized_pnl', 0) for t in breakout_trades)
        assert breakout_pnl == -50.0

    def test_time_range_performance_query(self, temp_db):
        """测试：时间范围绩效查询"""
        # Arrange - 保存不同时间的交易
        now = datetime.now()
        temp_db.save_trade_record({
            'trade_id': 'trade_201',
            'symbol': 'BTC', 'side': 'buy', 'order_type': 'limit',
            'size': 0.1, 'entry_price': 50000.0, 'exit_price': 51000.0,
            'leverage': 1, 'stop_loss': 49000.0, 'take_profit': 52000.0,
            'realized_pnl': 100.0, 'fee': 5.0, 'status': 'closed',
            'opened_at': now - timedelta(days=3),
            'closed_at': now - timedelta(days=3)
        })
        temp_db.save_trade_record({
            'trade_id': 'trade_202',
            'symbol': 'ETH', 'side': 'buy', 'order_type': 'limit',
            'size': 1.0, 'entry_price': 3000.0, 'exit_price': 3100.0,
            'leverage': 1, 'stop_loss': 2900.0, 'take_profit': 3200.0,
            'realized_pnl': 100.0, 'fee': 3.0, 'status': 'closed',
            'opened_at': now - timedelta(days=1),
            'closed_at': now - timedelta(days=1)
        })
        temp_db.save_trade_record({
            'trade_id': 'trade_203',
            'symbol': 'SOL', 'side': 'buy', 'order_type': 'limit',
            'size': 10.0, 'entry_price': 100.0, 'exit_price': 105.0,
            'leverage': 1, 'stop_loss': 95.0, 'take_profit': 110.0,
            'realized_pnl': 50.0, 'fee': 1.0, 'status': 'closed',
            'opened_at': now,
            'closed_at': now
        })

        # Act - 查询最近2天的交易
        start_date = now - timedelta(days=2)
        recent_trades_df = temp_db.get_trade_records(start_date=start_date)

        # Assert
        assert len(recent_trades_df) == 2, "应该返回最近2天的2笔交易"


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
