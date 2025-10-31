"""
Position Manager Tests
测试仓位管理器的高级策略功能

Test Coverage:
- 试仓策略测试
- 分批加仓测试
- 分批止盈测试
- 追踪止损测试
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock, patch
from typing import Dict, Any
from dataclasses import dataclass

from core.position_manager import (
    PositionManager, Position, PositionStatus, PositionResult,
    ScaleInLevel, TakeProfitLevel
)


# ==================== Fixtures ====================

@pytest.fixture
def mock_config():
    """模拟配置"""
    return {
        'check_interval': 5,
        'max_positions': 5,
        'default_leverage': 3
    }


@pytest.fixture
def mock_exchange():
    """模拟交易所客户端"""
    exchange = Mock()

    # 模拟账户状态
    exchange.get_account_state.return_value = Mock(
        equity=10000.0,
        balance=9000.0,
        margin_used=1000.0
    )

    # 模拟市场数据
    exchange.get_market_data.return_value = {
        'last_price': 50000.0,
        'bid': 49950.0,
        'ask': 50050.0,
        'volume': 1000.0
    }

    # 模拟下单
    exchange.place_order.return_value = {
        'order_id': 'test_order_123',
        'status': 'filled',
        'filled_size': 0.1
    }

    return exchange


@pytest.fixture
def mock_order_manager():
    """模拟订单管理器"""
    order_mgr = Mock()

    # 模拟下单结果
    order_mgr.place_order.return_value = Mock(
        success=True,
        order_id='test_order_123',
        message='Order placed successfully'
    )

    # 模拟监控订单结果
    order_mgr.monitor_order.return_value = (True, '订单已成交')

    # 模拟加减仓和平仓
    order_mgr.add_to_position.return_value = Mock(success=True, order_id='add_order_123')
    order_mgr.reduce_position.return_value = Mock(success=True, order_id='reduce_order_123')
    order_mgr.close_position.return_value = Mock(success=True, order_id='close_order_123')

    return order_mgr


@pytest.fixture
def mock_risk_manager():
    """模拟风险管理器"""
    risk_mgr = Mock()

    # 默认通过风控检查
    risk_mgr.check_position_size.return_value = Mock(
        is_safe=True,
        reason='Position size is acceptable'
    )

    # 检查信号
    risk_mgr.check_signal.return_value = Mock(
        is_safe=True,
        reason='Signal passed all checks'
    )

    # 记录PnL变化
    risk_mgr.update_daily_pnl.return_value = None

    return risk_mgr


@pytest.fixture
def position_manager(mock_config, mock_exchange, mock_order_manager, mock_risk_manager):
    """创建仓位管理器实例"""
    pm = PositionManager(
        exchange_client=mock_exchange,
        order_manager=mock_order_manager,
        risk_manager=mock_risk_manager,
        config=mock_config
    )
    return pm


@pytest.fixture
def sample_signal():
    """示例交易信号"""
    return {
        'symbol': 'BTC',
        'action': 'BUY',
        'entry_price': 50000.0,
        'stop_loss': 49000.0,
        'take_profit': 52000.0,
        'position_size': 0.1,
        'leverage': 3,
        'confidence': 0.75
    }


# ==================== Test Position Tests ====================

class TestTestPosition:
    """测试试仓策略"""

    def test_open_test_position_success(self, position_manager, sample_signal):
        """测试成功开启试仓"""
        result = position_manager.open_test_position(
            signal=sample_signal,
            test_percentage=3.0,
            test_duration_minutes=10,
            profit_threshold=2.0
        )

        assert result.success == True
        assert result.position is not None

        position = result.position
        assert position.is_test_position == True
        assert position.status == PositionStatus.TESTING
        assert position.test_duration_minutes == 10
        assert position.test_profit_threshold == 2.0
        assert position.test_size is not None
        assert position.test_start_time is not None

    def test_open_test_position_size_calculation(self, position_manager, sample_signal):
        """测试试仓大小计算"""
        test_percentage = 3.0
        result = position_manager.open_test_position(
            signal=sample_signal,
            test_percentage=test_percentage
        )

        assert result.success == True
        position = result.position

        # 试仓大小应该是账户权益的3%
        account_equity = 10000.0
        entry_price = sample_signal['entry_price']
        expected_test_size = (account_equity * test_percentage / 100.0) / entry_price

        assert abs(position.test_size - expected_test_size) < 0.001

    def test_evaluate_test_position_profit_threshold_met(self, position_manager, sample_signal):
        """测试试仓评估 - 盈利达到阈值"""
        # 开启试仓
        result = position_manager.open_test_position(sample_signal, profit_threshold=2.0)
        position = result.position

        # 设置盈利超过阈值
        position.unrealized_pnl_percent = 2.5

        decision = position_manager._evaluate_test_position(position)

        # 应该返回继续加仓
        assert decision == "continue"

    def test_evaluate_test_position_time_expired_profitable(self, position_manager, sample_signal):
        """测试试仓评估 - 时间到期且盈利"""
        result = position_manager.open_test_position(sample_signal, test_duration_minutes=10)
        position = result.position

        # 设置时间已过期
        position.test_start_time = datetime.utcnow() - timedelta(minutes=11)
        position.unrealized_pnl_percent = 0.5  # 小幅盈利

        decision = position_manager._evaluate_test_position(position)

        # 应该继续加仓
        assert decision == "continue"

    def test_evaluate_test_position_time_expired_loss(self, position_manager, sample_signal):
        """测试试仓评估 - 时间到期且亏损"""
        result = position_manager.open_test_position(sample_signal, test_duration_minutes=10)
        position = result.position

        # 设置时间已过期且亏损
        position.test_start_time = datetime.utcnow() - timedelta(minutes=11)
        position.unrealized_pnl_percent = -0.5

        decision = position_manager._evaluate_test_position(position)

        # 应该平仓退出
        assert decision == "close"

    def test_evaluate_test_position_still_observing(self, position_manager, sample_signal):
        """测试试仓评估 - 继续观察"""
        result = position_manager.open_test_position(sample_signal, test_duration_minutes=10)
        position = result.position

        # 时间未到且盈利未达标
        position.unrealized_pnl_percent = 1.0

        decision = position_manager._evaluate_test_position(position)

        # 应该继续观察
        assert decision is None


# ==================== Scale-in Tests ====================

class TestScaleIn:
    """测试分批加仓策略"""

    def test_setup_scale_in_levels_long(self, position_manager, sample_signal):
        """测试设置分批加仓 - 多头"""
        # 先开仓
        result = position_manager.open_position(sample_signal)
        position = result.position

        # 设置分批加仓级别
        base_price = 50000.0
        levels = [
            (30, 2),  # 回撤2%加仓30%
            (30, 4),  # 回撤4%加仓30%
            (20, 6),  # 回撤6%加仓20%
            (20, 8),  # 回撤8%加仓20%
        ]

        success = position_manager.setup_scale_in_levels(
            symbol='BTC',
            base_price=base_price,
            levels=levels
        )

        assert success == True
        assert len(position.scale_in_levels) == 4

        # 验证触发价格计算
        assert position.scale_in_levels[0].trigger_price == base_price * 0.98  # 2% 回撤
        assert position.scale_in_levels[1].trigger_price == base_price * 0.96  # 4% 回撤
        assert position.scale_in_levels[0].percentage == 30
        assert position.scale_in_levels[0].executed == False

    def test_setup_scale_in_levels_short(self, position_manager):
        """测试设置分批加仓 - 空头"""
        # 开空头仓位
        short_signal = {
            'symbol': 'BTC',
            'action': 'SELL',
            'entry_price': 50000.0,
            'stop_loss': 51000.0,
            'take_profit': 48000.0,
            'position_size': 0.1,
            'leverage': 3
        }

        result = position_manager.open_position(short_signal)
        position = result.position

        # 设置分批加仓
        base_price = 50000.0
        levels = [(30, 2), (30, 4)]

        success = position_manager.setup_scale_in_levels('BTC', base_price, levels)

        assert success == True
        # 空头触发价格应该高于基准价
        assert position.scale_in_levels[0].trigger_price == base_price * 1.02

    def test_check_scale_in_triggers_long(self, position_manager, sample_signal):
        """测试分批加仓触发 - 多头"""
        # 开仓并设置分批加仓
        result = position_manager.open_position(sample_signal)
        position = result.position

        base_price = 50000.0
        position_manager.setup_scale_in_levels('BTC', base_price, [(30, 2)])

        # 模拟价格回撤到触发价格
        current_price = 49000.0  # 2% 回撤

        position_manager._check_scale_in_triggers(position, current_price)

        # 应该触发加仓
        assert position.scale_in_levels[0].executed == True

    def test_check_scale_in_triggers_not_triggered(self, position_manager, sample_signal):
        """测试分批加仓未触发"""
        result = position_manager.open_position(sample_signal)
        position = result.position

        position_manager.setup_scale_in_levels('BTC', 50000.0, [(30, 2)])

        # 价格未达到触发条件
        current_price = 49500.0  # 仅1% 回撤

        position_manager._check_scale_in_triggers(position, current_price)

        # 不应该触发
        assert position.scale_in_levels[0].executed == False


# ==================== Take Profit Levels Tests ====================

class TestTakeProfitLevels:
    """测试分批止盈策略"""

    def test_setup_take_profit_levels_long(self, position_manager, sample_signal):
        """测试设置分批止盈 - 多头"""
        result = position_manager.open_position(sample_signal)
        position = result.position

        levels = [
            (25, 5),   # 盈利5%平25%
            (30, 10),  # 盈利10%平30%
            (25, 15),  # 盈利15%平25%
            (20, 20),  # 盈利20%平20%
        ]

        success = position_manager.setup_take_profit_levels('BTC', levels)

        assert success == True
        assert len(position.take_profit_levels) == 4

        entry_price = 50000.0
        assert position.take_profit_levels[0].target_price == entry_price * 1.05
        assert position.take_profit_levels[1].target_price == entry_price * 1.10
        assert position.take_profit_levels[0].percentage == 25

    def test_setup_take_profit_levels_short(self, position_manager):
        """测试设置分批止盈 - 空头"""
        short_signal = {
            'symbol': 'BTC',
            'action': 'SELL',
            'entry_price': 50000.0,
            'stop_loss': 51000.0,
            'take_profit': 48000.0,
            'position_size': 0.1,
            'leverage': 3
        }

        result = position_manager.open_position(short_signal)
        position = result.position

        levels = [(25, 5), (30, 10)]
        success = position_manager.setup_take_profit_levels('BTC', levels)

        assert success == True
        # 空头目标价应该低于入场价
        entry_price = 50000.0
        assert position.take_profit_levels[0].target_price == entry_price * 0.95

    def test_check_take_profit_level_triggers_long(self, position_manager, sample_signal):
        """测试分批止盈触发 - 多头"""
        result = position_manager.open_position(sample_signal)
        position = result.position

        position_manager.setup_take_profit_levels('BTC', [(25, 5)])

        # 价格达到止盈目标
        current_price = 52500.0  # 5% 盈利

        position_manager._check_take_profit_level_triggers(position, current_price)

        # 应该触发止盈
        assert position.take_profit_levels[0].executed == True

    def test_check_take_profit_level_triggers_not_triggered(self, position_manager, sample_signal):
        """测试分批止盈未触发"""
        result = position_manager.open_position(sample_signal)
        position = result.position

        position_manager.setup_take_profit_levels('BTC', [(25, 5)])

        # 价格未达到目标
        current_price = 51000.0  # 仅2% 盈利

        position_manager._check_take_profit_level_triggers(position, current_price)

        # 不应该触发
        assert position.take_profit_levels[0].executed == False


# ==================== Trailing Stop Tests ====================

class TestTrailingStop:
    """测试追踪止损策略"""

    def test_setup_trailing_stop_long(self, position_manager, sample_signal):
        """测试设置追踪止损 - 多头"""
        result = position_manager.open_position(sample_signal)
        position = result.position

        success = position_manager.setup_trailing_stop(
            symbol='BTC',
            trailing_distance=3.0,
            activation_gain=5.0
        )

        assert success == True
        assert position.trailing_stop_distance == 3.0

        entry_price = 50000.0
        expected_activation = entry_price * 1.05
        assert position.trailing_stop_activation_price == expected_activation

    def test_setup_trailing_stop_short(self, position_manager):
        """测试设置追踪止损 - 空头"""
        short_signal = {
            'symbol': 'BTC',
            'action': 'SELL',
            'entry_price': 50000.0,
            'stop_loss': 51000.0,
            'take_profit': 48000.0,
            'position_size': 0.1,
            'leverage': 3
        }

        result = position_manager.open_position(short_signal)
        position = result.position

        success = position_manager.setup_trailing_stop('BTC', 3.0, 5.0)

        assert success == True
        # 空头激活价应该低于入场价
        entry_price = 50000.0
        expected_activation = entry_price * 0.95
        assert position.trailing_stop_activation_price == expected_activation

    def test_check_trailing_stop_activation_long(self, position_manager, sample_signal):
        """测试追踪止损激活 - 多头"""
        result = position_manager.open_position(sample_signal)
        position = result.position

        position_manager.setup_trailing_stop('BTC', 3.0, 5.0)

        # 价格上涨激活追踪止损
        current_price = 52500.0  # 5% 盈利

        position_manager._check_trailing_stop_trigger(position, current_price)

        # 应该激活
        assert position.trailing_stop_activated == True
        assert position.highest_price == current_price

    def test_check_trailing_stop_trigger_long(self, position_manager, sample_signal):
        """测试追踪止损触发 - 多头"""
        result = position_manager.open_position(sample_signal)
        position = result.position

        position_manager.setup_trailing_stop('BTC', 3.0, 5.0)

        # 先激活
        position.trailing_stop_activated = True
        position.highest_price = 55000.0

        # 价格回撤触发止损
        current_price = 53000.0  # 从55000回撤到53000，超过3%

        with patch.object(position_manager, 'close_position') as mock_close:
            position_manager._check_trailing_stop_trigger(position, current_price)
            mock_close.assert_called_once()

    def test_check_trailing_stop_not_activated(self, position_manager, sample_signal):
        """测试追踪止损未激活"""
        result = position_manager.open_position(sample_signal)
        position = result.position

        position_manager.setup_trailing_stop('BTC', 3.0, 5.0)

        # 价格未达到激活条件
        current_price = 51000.0  # 仅2% 盈利

        position_manager._check_trailing_stop_trigger(position, current_price)

        # 不应该激活
        assert position.trailing_stop_activated == False


# ==================== Integration Tests ====================

class TestIntegration:
    """集成测试"""

    def test_full_test_position_to_scale_in_flow(self, position_manager, sample_signal):
        """测试完整流程：试仓 -> 盈利 -> 加仓"""
        # 1. 开启试仓
        result = position_manager.open_test_position(sample_signal)
        position = result.position

        assert position.status == PositionStatus.TESTING

        # 2. 设置分批加仓
        position_manager.setup_scale_in_levels('BTC', 50000.0, [(50, 2), (50, 4)])

        # 3. 试仓盈利达标，转为正式仓位
        position.unrealized_pnl_percent = 2.5
        decision = position_manager._evaluate_test_position(position)

        assert decision == "continue"

        # 4. 价格回撤，触发加仓
        current_price = 49000.0
        position_manager._check_scale_in_triggers(position, current_price)

        assert position.scale_in_levels[0].executed == True

    def test_full_position_lifecycle_with_strategies(self, position_manager, sample_signal):
        """测试带高级策略的完整仓位生命周期"""
        # 1. 开仓
        result = position_manager.open_position(sample_signal)
        position = result.position

        # 2. 设置所有策略
        position_manager.setup_scale_in_levels('BTC', 50000.0, [(30, 2)])
        position_manager.setup_take_profit_levels('BTC', [(50, 10)])
        position_manager.setup_trailing_stop('BTC', 3.0, 5.0)

        # 3. 价格上涨，触发止盈
        current_price = 55000.0
        position_manager._check_take_profit_level_triggers(position, current_price)

        assert position.take_profit_levels[0].executed == True

        # 4. 继续上涨，激活追踪止损
        current_price = 56000.0
        position_manager._check_trailing_stop_trigger(position, current_price)

        assert position.trailing_stop_activated == True


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--cov=core.position_manager', '--cov-report=term-missing'])
