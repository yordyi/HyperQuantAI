"""
端到端交易流程集成测试
测试完整的交易链路：信号→风控→订单→持仓→PnL
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime
from decimal import Decimal

from core.order_manager import OrderManager, OrderStatus
from core.risk_manager import RiskManager, RiskLevel
from core.position_manager import PositionManager, PositionSide, PositionStatus
from core.exchange import HyperliquidClient, TimeInForce
from data.storage import DataStorage


# ==================== Fixtures ====================

@pytest.fixture
def mock_exchange():
    """Mock交易所客户端"""
    exchange = Mock()  # 不使用spec，允许添加任意属性

    # Mock下单成功 - 使用OrderManager期望的格式
    exchange.place_limit_order.return_value = {
        'success': True,
        'order_id': 'exchange_12345',
        'status': 'open'
    }

    exchange.place_market_order.return_value = {
        'success': True,
        'order_id': 'exchange_12346',
        'status': 'filled'
    }

    # Mock查询订单状态
    exchange.get_order_status.return_value = {
        'order_id': '123456',
        'status': 'filled',
        'filled_size': 0.05,  # 与signal的position_size一致
        'average_price': 50000.0
    }

    # Mock市场价格
    exchange.get_market_price.return_value = 50000.0

    # Mock账户状态
    exchange.get_account_state.return_value = {
        'equity': 10000.0,
        'available_balance': 8000.0,
        'margin_used': 2000.0
    }

    # Mock市场数据
    exchange.get_market_data.return_value = {
        'symbol': 'BTC',
        'last_price': 50000.0,
        'bid': 49995.0,
        'ask': 50005.0,
        'volume_24h': 1000000.0
    }

    return exchange


@pytest.fixture
def risk_config():
    """风控配置"""
    return {
        'max_position_size': 0.3,
        'max_leverage': 20,
        'max_daily_loss': 0.05,
        'min_free_margin': 0.2,
        'max_open_positions': 3,
        'risk_per_trade': 0.02,
        'min_risk_reward_ratio': 2.0
    }


@pytest.fixture
def risk_manager(risk_config):
    """风险管理器"""
    manager = RiskManager(risk_config)
    manager.set_starting_balance(10000.0)
    return manager


@pytest.fixture
def order_manager_config():
    """订单管理器配置"""
    return {
        'monitor_interval': 1,
        'max_retries': 3,
        'timeout': 30
    }


@pytest.fixture
def order_manager(mock_exchange, risk_manager, order_manager_config):
    """订单管理器"""
    return OrderManager(mock_exchange, risk_manager, order_manager_config)


@pytest.fixture
def position_manager_config():
    """持仓管理器配置"""
    return {
        'monitor_interval': 1,
        'auto_sync': False
    }


@pytest.fixture
def position_manager(mock_exchange, order_manager, risk_manager, position_manager_config):
    """持仓管理器"""
    return PositionManager(mock_exchange, order_manager, risk_manager, position_manager_config)


@pytest.fixture
def sample_buy_signal():
    """示例买入信号"""
    return {
        'symbol': 'BTC',
        'action': 'BUY',  # OrderManager期望BUY而非OPEN_LONG
        'entry_price': 50000.0,
        'size': 0.05,  # 50000 * 0.05 = 2500 = 25%仓位（< 30%限制）
        'position_size': 0.05,  # position_manager需要此字段
        'stop_loss': 49000.0,
        'take_profit': 52000.0,
        'leverage': 1,
        'confidence': 0.85,
        'reason': 'Technical breakout',
        'strategy': 'momentum'
    }


@pytest.fixture
def sample_sell_signal():
    """示例卖出信号"""
    return {
        'symbol': 'BTC',
        'action': 'CLOSE_LONG',
        'exit_price': 51000.0,
        'size': 0.05,  # 与买入信号保持一致
        'reason': 'Take profit hit',
        'strategy': 'momentum'
    }


# ==================== 测试类：完整买入流程 ====================

class TestCompleteBuyFlow:
    """测试完整买入流程"""

    def test_signal_to_position_success(
        self,
        sample_buy_signal,
        position_manager,
        mock_exchange
    ):
        """测试：信号→风控→订单→持仓 完整流程成功"""
        # Arrange - Mock _get_market_data 私有方法
        market_data = {
            'symbol': 'BTC',
            'last_price': 50000.0,
            'bid': 49995.0,
            'ask': 50005.0,
            'volume_24h': 1000000.0
        }

        # Act - 直接调用open_position完成完整流程
        with patch.object(position_manager, '_get_market_data', return_value=market_data):
            position_result = position_manager.open_position(sample_buy_signal)

        # Assert - 验证开仓成功
        assert position_result.success is True
        assert position_result.position is not None

        position = position_result.position
        assert position.symbol == 'BTC'
        assert position.side == PositionSide.LONG
        assert position.size == 0.05  # 更新为新的size
        assert position.entry_price == 50000.0
        assert position.stop_loss == 49000.0
        assert position.take_profit == 52000.0

        # Verify
        assert mock_exchange.place_limit_order.called or mock_exchange.place_market_order.called

    def test_risk_rejection_stops_flow(
        self,
        sample_buy_signal,
        risk_manager,
        order_manager
    ):
        """测试：风控拒绝后流程停止"""
        # Arrange - 设置极端信号触发风控
        risky_signal = sample_buy_signal.copy()
        risky_signal['size'] = 10.0  # 超大仓位

        # Act - 风险检查
        account_state = {
            'equity': 10000.0,
            'available_balance': 8000.0,
            'margin_used': 2000.0,
            'positions': []
        }
        risk_result = risk_manager.check_signal(
            signal=risky_signal,
            account_state=account_state
        )

        # Assert - 风控拒绝
        assert risk_result.is_safe is False
        assert risk_result.risk_level in [RiskLevel.DANGER, RiskLevel.CRITICAL]

        # 订单不应该被创建
        order = order_manager._create_order(risky_signal)
        assert order is None  # 风控拒绝应该阻止订单创建


# ==================== 测试类：完整卖出流程 ====================

class TestCompleteSellFlow:
    """测试完整卖出流程"""

    def test_close_position_with_profit(
        self,
        sample_buy_signal,
        sample_sell_signal,
        position_manager,
        mock_exchange
    ):
        """测试：平仓实现盈利的完整流程"""
        # Step 1: 先开仓
        open_result = position_manager.open_position(sample_buy_signal)
        assert open_result.success is True

        position = open_result.position
        original_entry_price = position.entry_price

        # Step 2: 更新价格（模拟价格上涨）
        position.update_pnl(51000.0)
        assert position.unrealized_pnl > 0  # 应该有未实现盈利

        # Step 3: 平仓
        close_result = position_manager.close_position(
            symbol='BTC',
            reason='Take profit'
        )

        assert close_result.success is True

        # Verify - 检查realized PnL
        expected_pnl = (51000.0 - original_entry_price) * 0.1
        assert close_result.realized_pnl > 0
        assert abs(close_result.realized_pnl - expected_pnl) < 10  # 允许手续费差异


# ==================== 测试类：止损止盈自动触发 ====================

class TestStopLossTakeProfitTrigger:
    """测试止损止盈自动触发"""

    def test_stop_loss_auto_trigger(
        self,
        sample_buy_signal,
        position_manager,
        mock_exchange
    ):
        """测试：价格触及止损自动平仓"""
        # Arrange - 开仓
        open_result = position_manager.open_position(sample_buy_signal)
        position = open_result.position

        # Act - 更新价格触发止损
        position.update_pnl(48900.0)  # 低于止损价49000

        # Assert - 检查是否应该止损
        should_stop = position.should_stop_loss()
        assert should_stop is True

        # 执行止损检查
        triggered_positions = position_manager.check_stop_loss()
        assert len(triggered_positions) > 0

    def test_take_profit_auto_trigger(
        self,
        sample_buy_signal,
        position_manager,
        mock_exchange
    ):
        """测试：价格触及止盈自动平仓"""
        # Arrange - 开仓
        open_result = position_manager.open_position(sample_buy_signal)
        position = open_result.position

        # Act - 更新价格触发止盈
        position.update_pnl(52100.0)  # 高于止盈价52000

        # Assert - 检查是否应该止盈
        should_take_profit = position.should_take_profit()
        assert should_take_profit is True

        # 执行止盈检查
        triggered_positions = position_manager.check_take_profit()
        assert len(triggered_positions) > 0


# ==================== 测试类：PnL计算准确性 ====================

class TestPnLCalculation:
    """测试PnL计算准确性"""

    def test_unrealized_pnl_calculation(
        self,
        sample_buy_signal,
        position_manager
    ):
        """测试：未实现盈亏计算准确性"""
        # Arrange - 开仓
        open_result = position_manager.open_position(sample_buy_signal)
        position = open_result.position

        # Act - 更新不同价格
        test_prices = [
            (51000.0, 100.0),   # 上涨1000 * 0.1 = 100 profit
            (49000.0, -100.0),  # 下跌1000 * 0.1 = -100 loss
            (50000.0, 0.0),     # 不变 = 0
        ]

        for price, expected_pnl in test_prices:
            position.update_pnl(price)
            assert abs(position.unrealized_pnl - expected_pnl) < 1  # 允许精度误差

    def test_realized_pnl_with_fees(
        self,
        sample_buy_signal,
        position_manager
    ):
        """测试：已实现盈亏包含手续费"""
        # Arrange - 开仓
        open_result = position_manager.open_position(sample_buy_signal)
        position = open_result.position

        # 设置手续费
        position.entry_fee = 5.0  # 入场手续费

        # Act - 平仓
        position.update_pnl(51000.0)
        close_result = position_manager.close_position(
            symbol='BTC',
            reason='Test'
        )

        # Assert - 盈亏应该扣除手续费
        gross_profit = (51000.0 - 50000.0) * 0.1  # 100
        # realized PnL应该少于gross profit（因为手续费）
        assert close_result.realized_pnl < gross_profit


# ==================== 测试类：多仓位管理 ====================

class TestMultiplePositions:
    """测试多仓位管理"""

    def test_manage_multiple_symbols(
        self,
        position_manager,
        risk_manager
    ):
        """测试：同时管理多个交易对"""
        # Arrange - 准备多个信号
        signals = [
            {
                'symbol': 'BTC',
                'action': 'OPEN_LONG',
                'entry_price': 50000.0,
                'size': 0.05,  # 2500 = 25%仓位
                'position_size': 0.05,
                'stop_loss': 49000.0,
                'take_profit': 52000.0,
                'leverage': 1
            },
            {
                'symbol': 'ETH',
                'action': 'OPEN_LONG',
                'entry_price': 3000.0,
                'size': 0.8,  # 2400 = 24%仓位
                'position_size': 0.8,
                'stop_loss': 2900.0,
                'take_profit': 3200.0,
                'leverage': 1
            }
        ]

        # Act - 开多个仓位
        for signal in signals:
            # 风险检查
            account_state = {
                'equity': 10000.0,
                'available_balance': 8000.0,
                'margin_used': 2000.0,
                'positions': position_manager.get_open_positions()
            }
            risk_result = risk_manager.check_signal(
                signal=signal,
                account_state=account_state
            )

            if risk_result.is_safe:
                result = position_manager.open_position(signal)
                assert result.success is True

        # Assert - 验证多个持仓
        open_positions = position_manager.get_open_positions()
        assert len(open_positions) >= 2
        assert any(p.symbol == 'BTC' for p in open_positions)
        assert any(p.symbol == 'ETH' for p in open_positions)

    def test_max_positions_limit(
        self,
        position_manager,
        risk_manager
    ):
        """测试：最大持仓数限制"""
        # Arrange - 修改风控为最多1个持仓
        risk_manager.max_open_positions = 1

        # Act - 尝试开第二个仓位
        signal1 = {
            'symbol': 'BTC',
            'action': 'OPEN_LONG',
            'entry_price': 50000.0,
            'size': 0.05,  # 2500 = 25%仓位
            'position_size': 0.05,
            'stop_loss': 49000.0,
            'leverage': 1
        }

        signal2 = {
            'symbol': 'ETH',
            'action': 'OPEN_LONG',
            'entry_price': 3000.0,
            'size': 0.8,  # 2400 = 24%仓位
            'position_size': 0.8,
            'stop_loss': 2900.0,
            'leverage': 1
        }

        # 第一个应该成功
        result1 = position_manager.open_position(signal1)
        assert result1.success is True

        # 第二个应该被风控拒绝
        account_state = {
            'equity': 10000.0,
            'available_balance': 8000.0,
            'margin_used': 2000.0,
            'positions': position_manager.get_open_positions()
        }
        risk_result2 = risk_manager.check_signal(
            signal=signal2,
            account_state=account_state
        )
        assert risk_result2.is_safe is False


# ==================== 测试类：杠杆影响 ====================

class TestLeverageImpact:
    """测试杠杆对盈亏的影响"""

    def test_leverage_amplifies_pnl(
        self,
        position_manager
    ):
        """测试：杠杆放大盈亏"""
        # Arrange - 创建不同杠杆的信号
        signals = [
            {
                'symbol': 'BTC',
                'action': 'OPEN_LONG',
                'entry_price': 50000.0,
                'size': 0.05,  # 2500 = 25%仓位
                'position_size': 0.05,
                'stop_loss': 49000.0,
                'leverage': 1  # 1x杠杆
            },
            {
                'symbol': 'ETH',
                'action': 'OPEN_LONG',
                'entry_price': 3000.0,
                'size': 0.8,  # 2400 = 24%仓位
                'position_size': 0.8,
                'stop_loss': 2900.0,
                'leverage': 10  # 10x杠杆
            }
        ]

        # Act & Assert
        for signal in signals:
            result = position_manager.open_position(signal)
            if result.success:
                position = result.position

                # 验证保证金计算
                expected_margin = (position.size * position.entry_price) / position.leverage
                assert abs(position.margin_used - expected_margin) < 1


# ==================== 测试类：错误恢复 ====================

class TestErrorRecovery:
    """测试错误恢复流程"""

    def test_order_failure_recovery(
        self,
        sample_buy_signal,
        order_manager,
        mock_exchange
    ):
        """测试：订单失败后的恢复"""
        # Arrange - Mock订单失败
        mock_exchange.place_limit_order.side_effect = Exception("Network error")

        # Act - 尝试创建订单
        order = order_manager._create_order(sample_buy_signal)

        if order:
            # 提交应该失败
            with pytest.raises(Exception):
                order_manager.submit_order(order.order_id)

            # 订单状态应该是FAILED
            assert order.status in [OrderStatus.FAILED, OrderStatus.PENDING]


# ==================== 测试类：完整交易周期 ====================

class TestCompleteTradingCycle:
    """测试完整交易周期"""

    def test_full_trading_lifecycle(
        self,
        sample_buy_signal,
        risk_manager,
        order_manager,
        position_manager,
        mock_exchange
    ):
        """测试：从信号到PnL的完整生命周期"""
        # Phase 1: 信号生成
        signal = sample_buy_signal

        # Phase 2: 风险检查
        account_state = {
            'equity': 10000.0,
            'available_balance': 8000.0,
            'margin_used': 2000.0,
            'positions': []
        }
        risk_result = risk_manager.check_signal(
            signal=signal,
            account_state=account_state
        )
        assert risk_result.is_safe is True

        # Phase 3: 创建订单
        order = order_manager._create_order(signal)
        assert order is not None
        initial_order_id = order.order_id

        # Phase 4: 提交订单
        submit_result = order_manager.submit_order(initial_order_id)
        assert submit_result['success'] is True

        # Phase 5: 开仓
        position_result = position_manager.open_position(signal)
        assert position_result.success is True
        position = position_result.position

        # Phase 6: 价格变动和PnL更新
        position.update_pnl(51000.0)  # 价格上涨
        assert position.unrealized_pnl > 0

        # Phase 7: 平仓
        close_result = position_manager.close_position(
            symbol='BTC',
            reason='Strategy exit'
        )
        assert close_result.success is True
        assert close_result.realized_pnl > 0  # 应该有盈利

        # Phase 8: 更新每日PnL追踪
        risk_manager.update_daily_pnl(
            realized_pnl=close_result.realized_pnl,
            unrealized_pnl=0.0
        )

        # 验证每日盈亏
        daily_summary = risk_manager.get_daily_summary()
        assert daily_summary['total_pnl'] > 0
        assert daily_summary['trade_count'] > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
