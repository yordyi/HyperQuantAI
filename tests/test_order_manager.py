"""
OrderManager单元测试
测试订单管理系统的所有功能
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime
import time

from core.order_manager import (
    OrderManager, Order, OrderResult, OrderType, OrderSide,
    OrderStatus, TimeInForce
)


# ==================== Fixtures ====================

@pytest.fixture
def mock_exchange():
    """模拟交易所客户端"""
    exchange = Mock()

    # 模拟账户状态
    exchange.get_account_state.return_value = {
        'equity': 10000.0,
        'margin_used': 0.0,
        'available_balance': 10000.0,
        'positions': []
    }

    # 模拟市价单成功响应
    exchange.place_market_order.return_value = {
        'success': True,
        'order_id': 'exchange_123',
        'status': 'filled'
    }

    # 模拟限价单成功响应
    exchange.place_limit_order.return_value = {
        'success': True,
        'order_id': 'exchange_456',
        'status': 'open'
    }

    # 模拟订单状态查询
    exchange.get_order_status.return_value = {
        'status': 'filled',
        'filled_size': 0.1,
        'average_price': 50000.0,
        'fee': 5.0
    }

    # 模拟取消订单
    exchange.cancel_order.return_value = {'success': True}

    return exchange


@pytest.fixture
def mock_risk_manager():
    """模拟风险管理器"""
    risk_mgr = Mock()

    # 默认风控通过
    check_result = Mock()
    check_result.is_safe = True
    check_result.reason = ""
    risk_mgr.check_signal.return_value = check_result

    return risk_mgr


@pytest.fixture
def order_manager(mock_exchange, mock_risk_manager):
    """创建OrderManager实例"""
    config = {
        'monitor_interval': 0.1,
        'max_order_retry': 3,
        'order_timeout': 10
    }

    return OrderManager(
        exchange_client=mock_exchange,
        risk_manager=mock_risk_manager,
        config=config
    )


@pytest.fixture
def sample_signal():
    """示例交易信号"""
    return {
        'action': 'BUY',
        'symbol': 'BTC',
        'entry_price': 50000.0,
        'stop_loss': 49000.0,
        'take_profit': 52000.0,
        'position_size': 0.1,
        'leverage': 1,
        'confidence': 0.85,
        'strategy': 'test_strategy'
    }


@pytest.fixture
def sample_market_data():
    """示例市场数据"""
    return {
        'symbol': 'BTC',
        'last_price': 50000.0,
        'bid': 49990.0,
        'ask': 50010.0,
        'volume_24h': 1000000.0
    }


# ==================== 测试类：订单创建 ====================

class TestOrderCreation:
    """测试订单创建功能"""

    def test_create_market_order_buy(self, order_manager, sample_signal, sample_market_data):
        """测试创建市价买单"""
        # Arrange
        signal = sample_signal.copy()
        signal['entry_price'] = 50000.0  # 与市场价一致，触发市价单

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )

        # Assert
        assert result.success is True
        assert result.order is not None
        assert result.order.order_type == OrderType.MARKET
        assert result.order.side == OrderSide.BUY
        assert result.order.symbol == 'BTC'
        assert result.order.size == 0.1
        assert result.order.status == OrderStatus.SUBMITTED
        assert result.message == "订单已提交"

        # 验证订单已保存到订单簿
        assert result.order.order_id in order_manager.orders
        assert result.order.order_id in order_manager.active_orders

    def test_create_limit_order_sell(self, order_manager, sample_signal, sample_market_data):
        """测试创建限价卖单"""
        # Arrange
        signal = sample_signal.copy()
        signal['action'] = 'SELL'
        signal['entry_price'] = 51000.0  # 高于市场价，应该用限价单

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=51000.0
        )

        # Assert
        assert result.success is True
        assert result.order is not None
        assert result.order.order_type == OrderType.LIMIT
        assert result.order.side == OrderSide.SELL
        assert result.order.price == 51000.0
        assert result.order.symbol == 'BTC'
        assert result.order.size == 0.1
        assert result.order.status == OrderStatus.SUBMITTED

    def test_create_order_with_leverage(self, order_manager, sample_signal, sample_market_data):
        """测试创建带杠杆的订单"""
        # Arrange
        signal = sample_signal.copy()
        signal['leverage'] = 5

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )

        # Assert
        assert result.success is True
        assert result.order is not None
        assert result.order.leverage == 5
        assert result.order.metadata['stop_loss'] == 49000.0
        assert result.order.metadata['take_profit'] == 52000.0
        assert result.order.metadata['confidence'] == 0.85

    def test_create_order_invalid_size(self, order_manager, sample_signal, sample_market_data):
        """测试创建无效数量的订单"""
        # Arrange
        signal = sample_signal.copy()
        signal['position_size'] = 0  # 无效数量

        # 修改风控检查为拒绝
        order_manager.risk_manager.check_signal.return_value = Mock(
            is_safe=False,
            reason="订单数量必须大于0"
        )

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data
        )

        # Assert
        assert result.success is False
        assert "风控拒绝" in result.message
        assert result.error_code == "RISK_REJECTED"

    def test_create_order_missing_fields(self, order_manager, sample_market_data):
        """测试创建缺少必要字段的订单"""
        # Arrange
        incomplete_signal = {
            'action': 'BUY',
            'symbol': 'BTC'
            # 缺少 entry_price 和 position_size
        }

        # Act
        result = order_manager.place_order(
            signal=incomplete_signal,
            market_data=sample_market_data
        )

        # Assert
        assert result.success is False
        assert "信号验证失败" in result.message

    def test_generate_client_order_id(self, order_manager):
        """测试客户端订单ID生成"""
        # Act
        id1 = order_manager._generate_client_order_id()
        id2 = order_manager._generate_client_order_id()

        # Assert
        assert id1.startswith("ORDER_")
        assert id2.startswith("ORDER_")
        assert id1 != id2  # 每次生成的ID应该不同

        # 检查格式：ORDER_{timestamp}_{counter}
        parts1 = id1.split("_")
        parts2 = id2.split("_")
        assert len(parts1) == 3
        assert len(parts2) == 3
        assert parts1[0] == "ORDER"
        assert parts1[1].isdigit()  # timestamp
        assert parts1[2].isdigit()  # counter
        assert int(parts2[2]) == int(parts1[2]) + 1  # counter递增


# ==================== 测试类：订单提交 ====================

class TestOrderSubmission:
    """测试订单提交功能"""

    def test_submit_market_order_success(self, order_manager, sample_signal, sample_market_data):
        """测试市价单提交成功"""
        # Arrange
        signal = sample_signal.copy()

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )

        # Assert
        assert result.success is True
        assert result.order.status == OrderStatus.SUBMITTED
        assert result.order.order_type == OrderType.MARKET

        # 验证交易所API被正确调用
        order_manager.exchange.place_market_order.assert_called_once()
        call_args = order_manager.exchange.place_market_order.call_args
        assert call_args[1]['symbol'] == 'BTC'
        assert call_args[1]['is_buy'] is True
        assert call_args[1]['size'] == 0.1

    def test_submit_limit_order_success(self, order_manager, sample_signal, sample_market_data):
        """测试限价单提交成功"""
        # Arrange
        signal = sample_signal.copy()
        signal['entry_price'] = 51000.0

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=51000.0
        )

        # Assert
        assert result.success is True
        assert result.order.status == OrderStatus.SUBMITTED
        assert result.order.order_type == OrderType.LIMIT
        assert result.order.price == 51000.0

        # 验证交易所API被正确调用
        order_manager.exchange.place_limit_order.assert_called_once()
        call_args = order_manager.exchange.place_limit_order.call_args
        assert call_args[1]['symbol'] == 'BTC'
        assert call_args[1]['is_buy'] is True
        assert call_args[1]['size'] == 0.1
        assert call_args[1]['price'] == 51000.0

    def test_submit_order_exchange_rejection(self, order_manager, sample_signal, sample_market_data):
        """测试交易所拒绝订单"""
        # Arrange
        signal = sample_signal.copy()

        # 模拟交易所拒绝
        order_manager.exchange.place_market_order.return_value = {
            'success': False,
            'error': '账户余额不足'
        }

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )

        # Assert
        assert result.success is False
        assert "订单被拒绝" in result.message
        assert "账户余额不足" in result.message
        assert result.order.status == OrderStatus.REJECTED

    def test_submit_order_network_error(self, order_manager, sample_signal, sample_market_data):
        """测试网络错误"""
        # Arrange
        signal = sample_signal.copy()

        # 模拟网络异常
        order_manager.exchange.place_market_order.side_effect = Exception("网络连接失败")

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )

        # Assert
        assert result.success is False
        assert "提交异常" in result.message
        assert "网络连接失败" in result.message
        assert result.order.status == OrderStatus.FAILED

    def test_submit_order_risk_rejection(self, order_manager, sample_signal, sample_market_data):
        """测试风控拒绝"""
        # Arrange
        signal = sample_signal.copy()
        signal['leverage'] = 100  # 危险的高杠杆

        # 模拟风控拒绝
        check_result = Mock()
        check_result.is_safe = False
        check_result.reason = "杠杆倍数超过限制（最大10倍）"
        order_manager.risk_manager.check_signal.return_value = check_result

        # Act
        result = order_manager.place_order(
            signal=signal,
            market_data=sample_market_data
        )

        # Assert
        assert result.success is False
        assert "风控拒绝" in result.message
        assert "杠杆倍数超过限制" in result.message
        assert result.error_code == "RISK_REJECTED"

        # 验证没有调用交易所API
        order_manager.exchange.place_market_order.assert_not_called()
        order_manager.exchange.place_limit_order.assert_not_called()


# ==================== 测试类：订单监控 ====================

class TestOrderMonitoring:
    """测试订单监控功能"""

    def test_monitor_order_filled(self, order_manager, sample_signal, sample_market_data):
        """测试监控订单直到完全成交"""
        # Arrange - 先创建一个订单
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )
        order_id = result.order.order_id

        # 模拟订单状态变为已成交
        order_manager.exchange.get_order_status.return_value = {
            'status': 'filled',
            'filled_size': 0.1,
            'average_price': 50000.0,
            'fee': 5.0
        }

        # Act
        is_filled, message = order_manager.monitor_order(order_id, timeout=2)

        # Assert
        assert is_filled is True
        assert "订单已完全成交" in message
        assert order_id not in order_manager.active_orders  # 应从活跃订单中移除
        assert order_manager.orders[order_id].status == OrderStatus.FILLED
        assert order_manager.orders[order_id].filled_size == 0.1
        assert order_manager.orders[order_id].average_price == 50000.0
        assert order_manager.orders[order_id].fee == 5.0

    def test_monitor_order_partial_filled(self, order_manager, sample_signal, sample_market_data):
        """测试监控部分成交订单"""
        # Arrange
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=50000.0
        )
        order_id = result.order.order_id

        # 模拟订单部分成交后最终完全成交
        call_count = 0

        def get_status_side_effect(*args):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                return {
                    'status': 'partially_filled',
                    'filled_size': 0.05,
                    'average_price': 50000.0,
                    'fee': 2.5
                }
            else:
                return {
                    'status': 'filled',
                    'filled_size': 0.1,
                    'average_price': 50000.0,
                    'fee': 5.0
                }

        order_manager.exchange.get_order_status.side_effect = get_status_side_effect

        # Act
        is_filled, message = order_manager.monitor_order(order_id, timeout=3)

        # Assert
        assert is_filled is True
        assert order_manager.orders[order_id].status == OrderStatus.FILLED

    def test_monitor_order_canceled(self, order_manager, sample_signal, sample_market_data):
        """测试监控已取消订单"""
        # Arrange
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=50000.0
        )
        order_id = result.order.order_id

        # 模拟订单被取消
        order_manager.exchange.get_order_status.return_value = {
            'status': 'canceled',
            'filled_size': 0.0,
            'average_price': 0.0,
            'fee': 0.0
        }

        # Act
        is_filled, message = order_manager.monitor_order(order_id, timeout=2)

        # Assert
        assert is_filled is False
        assert "订单已取消" in message
        assert order_id not in order_manager.active_orders
        assert order_manager.orders[order_id].status == OrderStatus.CANCELED

    def test_monitor_order_rejected(self, order_manager, sample_signal, sample_market_data):
        """测试监控被拒绝订单"""
        # Arrange
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )
        order_id = result.order.order_id

        # 模拟订单被拒绝
        order_manager.exchange.get_order_status.return_value = {
            'status': 'rejected',
            'filled_size': 0.0,
            'average_price': 0.0,
            'fee': 0.0,
            'error': '价格超出限制'
        }

        # Act
        is_filled, message = order_manager.monitor_order(order_id, timeout=2)

        # Assert
        assert is_filled is False
        assert "订单被拒绝" in message
        assert order_id not in order_manager.active_orders
        assert order_manager.orders[order_id].status == OrderStatus.REJECTED

    def test_monitor_order_timeout(self, order_manager, sample_signal, sample_market_data):
        """测试监控超时"""
        # Arrange
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=50000.0
        )
        order_id = result.order.order_id

        # 模拟订单一直处于open状态
        order_manager.exchange.get_order_status.return_value = {
            'status': 'open',
            'filled_size': 0.0,
            'average_price': 0.0,
            'fee': 0.0
        }

        # Act - 设置很短的超时
        is_filled, message = order_manager.monitor_order(order_id, timeout=1)

        # Assert
        assert is_filled is False
        assert "监控超时" in message
        assert order_manager.orders[order_id].status == OrderStatus.OPEN

    def test_monitor_nonexistent_order(self, order_manager):
        """测试监控不存在的订单"""
        # Arrange
        fake_order_id = "nonexistent_order_123"

        # Act
        is_filled, message = order_manager.monitor_order(fake_order_id)

        # Assert
        assert is_filled is False
        assert "订单不存在" in message


# ==================== 测试类：订单修改和取消 ====================

class TestOrderModification:
    """测试订单修改和取消"""

    def test_modify_order_price(self, order_manager, sample_signal, sample_market_data):
        """测试修改订单价格"""
        # Arrange - 先创建限价单
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=50000.0
        )
        order_id = result.order.order_id

        # 模拟取消成功和新订单创建成功
        order_manager.exchange.cancel_order.return_value = {'success': True}
        order_manager.exchange.place_limit_order.return_value = {
            'success': True,
            'order_id': 'new_order_123',
            'status': 'open'
        }

        # Act - 修改价格为51000
        modify_result = order_manager.modify_order(order_id, new_price=51000.0)

        # Assert
        assert modify_result.success is True
        assert modify_result.order.price == 51000.0
        assert order_id in order_manager.orders  # 原订单应该被标记为已取消
        assert order_manager.orders[order_id].status == OrderStatus.CANCELED

    def test_modify_order_size(self, order_manager, sample_signal, sample_market_data):
        """测试修改订单数量"""
        # Arrange
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=50000.0
        )
        order_id = result.order.order_id

        # Act
        modify_result = order_manager.modify_order(order_id, new_size=0.2)

        # Assert
        assert modify_result.success is True
        assert modify_result.order.size == 0.2

    def test_modify_order_both(self, order_manager, sample_signal, sample_market_data):
        """测试同时修改价格和数量"""
        # Arrange
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=50000.0
        )
        order_id = result.order.order_id

        # Act
        modify_result = order_manager.modify_order(
            order_id,
            new_price=51000.0,
            new_size=0.2
        )

        # Assert
        assert modify_result.success is True
        assert modify_result.order.price == 51000.0
        assert modify_result.order.size == 0.2

    def test_cancel_order_success(self, order_manager, sample_signal, sample_market_data):
        """测试成功取消订单"""
        # Arrange
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.LIMIT,
            custom_price=50000.0
        )
        order_id = result.order.order_id

        # Act
        cancel_result = order_manager.cancel_order(order_id)

        # Assert
        assert cancel_result.success is True
        assert cancel_result.message == "订单已取消"
        assert order_manager.orders[order_id].status == OrderStatus.CANCELED
        assert order_id not in order_manager.active_orders

        # 验证交易所API被调用
        order_manager.exchange.cancel_order.assert_called()

    def test_cancel_nonexistent_order(self, order_manager):
        """测试取消不存在的订单"""
        # Arrange
        fake_order_id = "nonexistent_order_456"

        # Act
        cancel_result = order_manager.cancel_order(fake_order_id)

        # Assert
        assert cancel_result.success is False
        assert "订单不存在" in cancel_result.message

    def test_cancel_finished_order(self, order_manager, sample_signal, sample_market_data):
        """测试取消已完成的订单"""
        # Arrange - 创建订单并模拟其已成交
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )
        order_id = result.order.order_id

        # 手动设置为已成交状态
        order_manager.orders[order_id].status = OrderStatus.FILLED
        order_manager.active_orders.pop(order_id, None)

        # Act
        cancel_result = order_manager.cancel_order(order_id)

        # Assert
        assert cancel_result.success is False
        assert "订单状态不允许取消" in cancel_result.message

    def test_cancel_all_orders(self, order_manager, sample_signal, sample_market_data):
        """测试批量取消订单"""
        # Arrange - 创建3个订单，每个订单返回不同的exchange order_id
        order_ids = []
        order_counter = [0]  # 使用列表来避免闭包问题

        def place_limit_side_effect(*args, **kwargs):
            order_counter[0] += 1
            return {
                'success': True,
                'order_id': f'exchange_{order_counter[0]}',
                'status': 'open'
            }

        order_manager.exchange.place_limit_order.side_effect = place_limit_side_effect

        for i in range(3):
            signal = sample_signal.copy()
            signal['entry_price'] = 50000 + i * 1000
            result = order_manager.place_order(
                signal=signal,
                market_data=sample_market_data,
                order_type=OrderType.LIMIT,
                custom_price=signal['entry_price']
            )
            order_ids.append(result.order.order_id)

        # Act
        results = order_manager.cancel_all_orders()

        # Assert
        assert len(results) == 3
        assert all(results.values())  # 所有取消操作都成功
        assert len(order_manager.active_orders) == 0

    def test_cancel_all_orders_by_symbol(self, order_manager, sample_signal, sample_market_data):
        """测试按交易对批量取消"""
        # Arrange - 创建2个BTC订单和1个ETH订单
        order_counter = [0]

        def place_limit_side_effect(*args, **kwargs):
            order_counter[0] += 1
            return {
                'success': True,
                'order_id': f'exchange_{order_counter[0]}',
                'status': 'open'
            }

        order_manager.exchange.place_limit_order.side_effect = place_limit_side_effect

        btc_signal = sample_signal.copy()
        eth_signal = sample_signal.copy()
        eth_signal['symbol'] = 'ETH'

        order_manager.place_order(btc_signal, sample_market_data, OrderType.LIMIT, 50000.0)
        order_manager.place_order(btc_signal, sample_market_data, OrderType.LIMIT, 51000.0)

        eth_market_data = sample_market_data.copy()
        eth_market_data['symbol'] = 'ETH'
        order_manager.place_order(eth_signal, eth_market_data, OrderType.LIMIT, 3000.0)

        # Act - 只取消BTC订单
        results = order_manager.cancel_all_orders(symbol='BTC')

        # Assert
        assert len(results) == 2  # 只取消了2个BTC订单
        assert all(results.values())

        # ETH订单应该还在
        active_orders = order_manager.get_active_orders()
        assert len(active_orders) == 1
        assert active_orders[0].symbol == 'ETH'


# ==================== 测试类：订单查询和统计 ====================

class TestOrderQueries:
    """测试订单查询和统计"""

    def test_get_order_exists(self, order_manager, sample_signal, sample_market_data):
        """测试获取存在的订单"""
        # Arrange
        result = order_manager.place_order(
            signal=sample_signal,
            market_data=sample_market_data,
            order_type=OrderType.MARKET
        )
        order_id = result.order.order_id

        # Act
        order = order_manager.get_order(order_id)

        # Assert
        assert order is not None
        assert order.order_id == order_id
        assert order.symbol == 'BTC'
        assert order.side == OrderSide.BUY

    def test_get_order_not_exists(self, order_manager):
        """测试获取不存在的订单"""
        # Act
        order = order_manager.get_order("nonexistent_order_789")

        # Assert
        assert order is None

    def test_get_active_orders_all(self, order_manager, sample_signal, sample_market_data):
        """测试获取所有活跃订单"""
        # Arrange - 创建3个活跃订单
        order_counter = [0]

        def place_limit_side_effect(*args, **kwargs):
            order_counter[0] += 1
            return {
                'success': True,
                'order_id': f'exchange_{order_counter[0]}',
                'status': 'open'
            }

        order_manager.exchange.place_limit_order.side_effect = place_limit_side_effect

        for i in range(3):
            signal = sample_signal.copy()
            signal['entry_price'] = 50000 + i * 1000
            order_manager.place_order(
                signal=signal,
                market_data=sample_market_data,
                order_type=OrderType.LIMIT,
                custom_price=signal['entry_price']
            )

        # Act
        active_orders = order_manager.get_active_orders()

        # Assert
        assert len(active_orders) == 3
        assert all(order.is_active for order in active_orders)

    def test_get_active_orders_by_symbol(self, order_manager, sample_signal, sample_market_data):
        """测试按交易对获取活跃订单"""
        # Arrange
        order_counter = [0]

        def place_limit_side_effect(*args, **kwargs):
            order_counter[0] += 1
            return {
                'success': True,
                'order_id': f'exchange_{order_counter[0]}',
                'status': 'open'
            }

        order_manager.exchange.place_limit_order.side_effect = place_limit_side_effect

        # 创建2个BTC订单
        btc_signal = sample_signal.copy()
        order_manager.place_order(btc_signal, sample_market_data, OrderType.LIMIT, 50000.0)
        order_manager.place_order(btc_signal, sample_market_data, OrderType.LIMIT, 51000.0)

        # 创建1个ETH订单
        eth_signal = sample_signal.copy()
        eth_signal['symbol'] = 'ETH'
        eth_market_data = sample_market_data.copy()
        eth_market_data['symbol'] = 'ETH'
        order_manager.place_order(eth_signal, eth_market_data, OrderType.LIMIT, 3000.0)

        # Act
        btc_orders = order_manager.get_active_orders(symbol='BTC')
        eth_orders = order_manager.get_active_orders(symbol='ETH')

        # Assert
        assert len(btc_orders) == 2
        assert all(order.symbol == 'BTC' for order in btc_orders)
        assert len(eth_orders) == 1
        assert eth_orders[0].symbol == 'ETH'

    def test_get_order_history(self, order_manager, sample_signal, sample_market_data):
        """测试获取订单历史"""
        # Arrange - 创建多个订单（包括已完成的）
        order_counter = [0]

        def place_market_side_effect(*args, **kwargs):
            order_counter[0] += 1
            return {
                'success': True,
                'order_id': f'exchange_{order_counter[0]}',
                'status': 'filled'
            }

        order_manager.exchange.place_market_order.side_effect = place_market_side_effect

        for i in range(5):
            signal = sample_signal.copy()
            signal['entry_price'] = 50000 + i * 100
            order_manager.place_order(
                signal=signal,
                market_data=sample_market_data,
                order_type=OrderType.MARKET
            )

        # Act
        history = order_manager.get_order_history(limit=3)

        # Assert
        assert len(history) == 3  # 只返回最新的3个
        # 应该按时间倒序排列（最新的在前）
        assert history[0].created_at >= history[1].created_at
        assert history[1].created_at >= history[2].created_at

    def test_get_statistics_empty(self, order_manager):
        """测试空订单簿的统计"""
        # Act
        stats = order_manager.get_statistics()

        # Assert
        assert stats['total_orders'] == 0
        assert stats['active_orders'] == 0
        assert stats['filled_orders'] == 0
        assert stats['canceled_orders'] == 0
        assert stats['failed_orders'] == 0
        assert stats['success_rate'] == 0.0
        assert stats['total_fees'] == 0.0

    def test_get_statistics_with_orders(self, order_manager, sample_signal, sample_market_data):
        """测试有订单时的统计"""
        # Arrange - 创建多种状态的订单
        order_counter = [0]

        def place_side_effect(*args, **kwargs):
            order_counter[0] += 1
            return {
                'success': True,
                'order_id': f'exchange_{order_counter[0]}',
                'status': 'filled' if order_counter[0] <= 3 else 'open'
            }

        order_manager.exchange.place_market_order.side_effect = place_side_effect
        order_manager.exchange.place_limit_order.side_effect = place_side_effect

        # 创建5个订单
        for i in range(5):
            signal = sample_signal.copy()
            order_type = OrderType.MARKET if i < 3 else OrderType.LIMIT
            price = 50000 + i * 100 if i >= 3 else None
            order_manager.place_order(
                signal=signal,
                market_data=sample_market_data,
                order_type=order_type,
                custom_price=price
            )

        # 手动设置一些订单状态用于测试
        all_orders = list(order_manager.orders.values())
        if len(all_orders) >= 3:
            # 模拟第1个订单已成交，添加手续费
            all_orders[0].status = OrderStatus.FILLED
            all_orders[0].fee = 5.0
            order_manager.active_orders.pop(all_orders[0].order_id, None)

            # 模拟第2个订单已取消
            all_orders[1].status = OrderStatus.CANCELED
            order_manager.active_orders.pop(all_orders[1].order_id, None)

            # 模拟第3个订单失败
            all_orders[2].status = OrderStatus.FAILED
            order_manager.active_orders.pop(all_orders[2].order_id, None)

        # Act
        stats = order_manager.get_statistics()

        # Assert
        assert stats['total_orders'] == 5
        assert stats['active_orders'] == 2  # 只有后2个订单是活跃的
        assert stats['filled_orders'] == 1
        assert stats['canceled_orders'] == 1
        assert stats['failed_orders'] == 1
        assert stats['success_rate'] == 20.0  # 1/5 = 20%
        assert stats['total_fees'] == 5.0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
