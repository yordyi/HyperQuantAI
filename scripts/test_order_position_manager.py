"""
订单和仓位管理器测试脚本
测试所有订单和仓位管理功能
"""

import sys
import logging
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
import time

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.order_manager import OrderManager, Order, OrderType, OrderSide, OrderStatus
from core.position_manager import PositionManager, Position, PositionSide
from core.risk_manager import RiskManager


# ==================== Mock类（用于测试） ====================

class MockExchangeClient:
    """模拟交易所客户端"""

    def __init__(self):
        self.orders = {}
        self.positions = {}
        self.order_counter = 0

    def get_account_state(self) -> Dict[str, Any]:
        """获取账户状态"""
        return {
            'equity': 10000,
            'available_balance': 8000,
            'margin_used': 2000,
            'positions': list(self.positions.values())
        }

    def place_market_order(self, symbol, is_buy, size, reduce_only=False):
        """下市价单"""
        self.order_counter += 1
        order_id = f"MOCK_ORDER_{self.order_counter}"

        self.orders[order_id] = {
            'order_id': order_id,
            'symbol': symbol,
            'side': 'buy' if is_buy else 'sell',
            'type': 'market',
            'size': size,
            'status': 'filled',
            'filled_size': size,
            'average_price': 50000 if symbol == 'BTC' else 3000,
            'fee': size * 50000 * 0.001 if symbol == 'BTC' else size * 3000 * 0.001
        }

        return {
            'success': True,
            'order_id': order_id
        }

    def place_limit_order(self, symbol, is_buy, size, price, reduce_only=False, time_in_force='GTC'):
        """下限价单"""
        self.order_counter += 1
        order_id = f"MOCK_ORDER_{self.order_counter}"

        self.orders[order_id] = {
            'order_id': order_id,
            'symbol': symbol,
            'side': 'buy' if is_buy else 'sell',
            'type': 'limit',
            'size': size,
            'price': price,
            'status': 'open',
            'filled_size': 0,
            'average_price': 0,
            'fee': 0
        }

        return {
            'success': True,
            'order_id': order_id
        }

    def get_order_status(self, symbol, order_id):
        """查询订单状态"""
        order = self.orders.get(order_id)
        if not order:
            return None

        # 模拟限价单成交
        if order['status'] == 'open':
            order['status'] = 'filled'
            order['filled_size'] = order['size']
            order['average_price'] = order.get('price', 50000)
            order['fee'] = order['size'] * order['average_price'] * 0.001

        return order

    def cancel_order(self, symbol, order_id):
        """取消订单"""
        if order_id in self.orders:
            self.orders[order_id]['status'] = 'canceled'
            return {'success': True}
        return {'success': False, 'error': 'Order not found'}

    def get_all_positions(self):
        """获取所有持仓"""
        return list(self.positions.values())

    def get_ticker(self, symbol):
        """获取行情"""
        price = 50000 if symbol == 'BTC' else 3000
        return {
            'symbol': symbol,
            'last': price,
            'bid': price - 10,
            'ask': price + 10,
            'volume_24h': 1000000
        }


# ==================== 测试函数 ====================

def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def create_test_managers():
    """创建测试用的管理器"""
    # 创建模拟客户端
    exchange = MockExchangeClient()

    # 创建风险管理器
    risk_config = {
        'max_position_size': 0.3,
        'max_leverage': 20,
        'max_daily_loss': 0.05,
        'min_free_margin': 0.2,
        'max_open_positions': 3,
        'risk_per_trade': 0.02,
        'min_risk_reward_ratio': 2.0
    }
    risk_manager = RiskManager(risk_config)
    risk_manager.set_starting_balance(10000)

    # 创建订单管理器
    order_config = {
        'monitor_interval': 0.5,
        'max_order_retry': 3,
        'order_timeout': 60
    }
    order_manager = OrderManager(exchange, risk_manager, order_config)

    # 创建仓位管理器
    position_config = {
        'enable_auto_sl_tp': False,  # 测试时手动控制
        'position_check_interval': 1.0,
        'enable_trailing_stop': True
    }
    position_manager = PositionManager(
        exchange,
        order_manager,
        risk_manager,
        position_config
    )

    return exchange, order_manager, position_manager, risk_manager


def test_order_manager_initialization():
    """测试 1: 订单管理器初始化"""
    print("\n" + "=" * 50)
    print("测试 1: 订单管理器初始化")
    print("=" * 50)

    try:
        exchange, order_manager, _, _ = create_test_managers()
        print(f"✅ 订单管理器初始化成功")
        print(f"   监控间隔: {order_manager.monitor_interval}秒")
        print(f"   最大重试: {order_manager.max_retry}次")
        print(f"   订单超时: {order_manager.order_timeout}秒")
        return True
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        return False


def test_place_market_order():
    """测试 2: 下市价单"""
    print("\n" + "=" * 50)
    print("测试 2: 下市价单")
    print("=" * 50)

    try:
        exchange, order_manager, _, _ = create_test_managers()

        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 50000,
            'stop_loss': 48000,
            'take_profit': 55000,
            'position_size': 0.1,
            'leverage': 5
        }

        market_data = {
            'symbol': 'BTC',
            'last_price': 50000,
            'bid': 49990,
            'ask': 50010
        }

        result = order_manager.place_order(signal, market_data, OrderType.MARKET)

        if result.success:
            print(f"✅ 市价单下单成功")
            print(f"   订单ID: {result.order.order_id}")
            print(f"   交易对: {result.order.symbol}")
            print(f"   方向: {result.order.side.value}")
            print(f"   数量: {result.order.size}")
            print(f"   状态: {result.order.status.value}")
            return True
        else:
            print(f"❌ 下单失败: {result.message}")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_place_limit_order():
    """测试 3: 下限价单"""
    print("\n" + "=" * 50)
    print("测试 3: 下限价单")
    print("=" * 50)

    try:
        exchange, order_manager, _, _ = create_test_managers()

        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 49500,
            'stop_loss': 48000,
            'take_profit': 52000,
            'position_size': 0.1,
            'leverage': 5
        }

        market_data = {
            'symbol': 'BTC',
            'last_price': 50000,
            'bid': 49990,
            'ask': 50010
        }

        result = order_manager.place_order(signal, market_data, OrderType.LIMIT)

        if result.success:
            print(f"✅ 限价单下单成功")
            print(f"   订单ID: {result.order.order_id}")
            print(f"   限价: ${result.order.price}")
            print(f"   状态: {result.order.status.value}")
            return True
        else:
            print(f"❌ 下单失败: {result.message}")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_monitor_order():
    """测试 4: 订单监控"""
    print("\n" + "=" * 50)
    print("测试 4: 订单监控")
    print("=" * 50)

    try:
        exchange, order_manager, _, _ = create_test_managers()

        # 先下单
        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 49500,
            'position_size': 0.1,
            'leverage': 5
        }

        market_data = {'symbol': 'BTC', 'last_price': 50000}
        result = order_manager.place_order(signal, market_data, OrderType.LIMIT)

        if not result.success:
            print(f"❌ 下单失败")
            return False

        order_id = result.order.order_id
        print(f"订单 {order_id} 已创建，开始监控...")

        # 监控订单
        is_filled, message = order_manager.monitor_order(order_id, timeout=10)

        if is_filled:
            print(f"✅ 订单监控成功 - 订单已成交")
            order = order_manager.get_order(order_id)
            print(f"   成交均价: ${order.average_price}")
            print(f"   成交数量: {order.filled_size}")
            print(f"   手续费: ${order.fee:.2f}")
            return True
        else:
            print(f"⚠️  订单未成交: {message}")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_cancel_order():
    """测试 5: 取消订单"""
    print("\n" + "=" * 50)
    print("测试 5: 取消订单")
    print("=" * 50)

    try:
        exchange, order_manager, _, _ = create_test_managers()

        # 下单
        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 48000,  # 远离市价
            'position_size': 0.1,
            'leverage': 5
        }

        market_data = {'symbol': 'BTC', 'last_price': 50000}
        result = order_manager.place_order(signal, market_data, OrderType.LIMIT)

        if not result.success:
            print(f"❌ 下单失败")
            return False

        order_id = result.order.order_id
        print(f"订单 {order_id} 已创建")

        # 立即取消
        cancel_result = order_manager.cancel_order(order_id)

        if cancel_result.success:
            print(f"✅ 订单取消成功")
            print(f"   状态: {cancel_result.order.status.value}")
            return True
        else:
            print(f"❌ 取消失败: {cancel_result.message}")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_position_manager_initialization():
    """测试 6: 仓位管理器初始化"""
    print("\n" + "=" * 50)
    print("测试 6: 仓位管理器初始化")
    print("=" * 50)

    try:
        _, _, position_manager, _ = create_test_managers()
        print(f"✅ 仓位管理器初始化成功")
        print(f"   自动止损止盈: {position_manager.enable_auto_sl_tp}")
        print(f"   检查间隔: {position_manager.check_interval}秒")
        return True
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        return False


def test_open_position():
    """测试 7: 开仓"""
    print("\n" + "=" * 50)
    print("测试 7: 开仓")
    print("=" * 50)

    try:
        _, order_manager, position_manager, _ = create_test_managers()

        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 50000,
            'stop_loss': 48000,
            'take_profit': 55000,
            'position_size': 0.1,
            'leverage': 5
        }

        result = position_manager.open_position(signal)

        if result.success:
            print(f"✅ 开仓成功")
            position = result.position
            print(f"   仓位ID: {position.position_id}")
            print(f"   交易对: {position.symbol}")
            print(f"   方向: {position.side.value}")
            print(f"   数量: {position.size}")
            print(f"   入场价: ${position.entry_price}")
            print(f"   杠杆: {position.leverage}x")
            print(f"   止损: ${position.stop_loss}")
            print(f"   止盈: ${position.take_profit}")
            return True
        else:
            print(f"❌ 开仓失败: {result.message}")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_close_position():
    """测试 8: 平仓"""
    print("\n" + "=" * 50)
    print("测试 8: 平仓")
    print("=" * 50)

    try:
        _, _, position_manager, _ = create_test_managers()

        # 先开仓
        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 50000,
            'stop_loss': 48000,
            'take_profit': 55000,
            'position_size': 0.1,
            'leverage': 5
        }

        open_result = position_manager.open_position(signal)
        if not open_result.success:
            print(f"❌ 开仓失败")
            return False

        print(f"开仓成功，等待1秒后平仓...")
        time.sleep(1)

        # 平仓
        close_result = position_manager.close_position('BTC', reason="测试平仓")

        if close_result.success:
            print(f"✅ 平仓成功")
            position = close_result.position
            print(f"   已实现盈亏: ${position.realized_pnl:.2f}")
            print(f"   状态: {position.status.value}")
            print(f"   原因: {position.metadata.get('close_reason')}")
            return True
        else:
            print(f"❌ 平仓失败: {close_result.message}")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_add_to_position():
    """测试 9: 加仓"""
    print("\n" + "=" * 50)
    print("测试 9: 加仓")
    print("=" * 50)

    try:
        _, _, position_manager, _ = create_test_managers()

        # 先开仓
        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 50000,
            'stop_loss': 48000,
            'take_profit': 55000,
            'position_size': 0.1,
            'leverage': 5
        }

        open_result = position_manager.open_position(signal)
        if not open_result.success:
            print(f"❌ 开仓失败")
            return False

        old_size = open_result.position.size
        old_price = open_result.position.entry_price

        print(f"初始仓位: 数量={old_size}, 均价=${old_price}")
        print(f"加仓 0.05...")

        # 加仓
        add_result = position_manager.add_to_position('BTC', 0.05, price=51000)

        if add_result.success:
            print(f"✅ 加仓成功")
            position = add_result.position
            print(f"   新仓位: 数量={position.size}, 均价=${position.entry_price:.2f}")
            print(f"   仓位增加: {position.size - old_size}")
            return True
        else:
            print(f"❌ 加仓失败: {add_result.message}")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_reduce_position():
    """测试 10: 减仓"""
    print("\n" + "=" * 50)
    print("测试 10: 减仓")
    print("=" * 50)

    try:
        _, _, position_manager, _ = create_test_managers()

        # 先开仓
        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 50000,
            'position_size': 0.2,
            'leverage': 5
        }

        open_result = position_manager.open_position(signal)
        if not open_result.success:
            print(f"❌ 开仓失败")
            return False

        old_size = open_result.position.size
        print(f"初始仓位: {old_size}")
        print(f"减仓 0.1...")

        # 减仓
        reduce_result = position_manager.reduce_position('BTC', 0.1, price=52000)

        if reduce_result.success:
            print(f"✅ 减仓成功")
            position = reduce_result.position
            print(f"   剩余仓位: {position.size}")
            print(f"   已实现盈亏: ${position.realized_pnl:.2f}")
            return True
        else:
            print(f"❌ 减仓失败: {reduce_result.message}")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_stop_loss_trigger():
    """测试 11: 止损触发"""
    print("\n" + "=" * 50)
    print("测试 11: 止损触发")
    print("=" * 50)

    try:
        exchange, _, position_manager, _ = create_test_managers()

        # 开仓
        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 50000,
            'stop_loss': 48000,
            'take_profit': 55000,
            'position_size': 0.1,
            'leverage': 5
        }

        open_result = position_manager.open_position(signal)
        if not open_result.success:
            print(f"❌ 开仓失败")
            return False

        position = open_result.position
        print(f"仓位已开: 止损价=${position.stop_loss}")

        # 模拟价格跌破止损
        print(f"模拟价格下跌至 $47500...")
        current_prices = {'BTC': 47500}

        # 检查止损
        sl_results = position_manager.check_stop_loss(
            positions=[position],
            current_prices=current_prices
        )

        if sl_results and sl_results[0].success:
            print(f"✅ 止损触发并执行成功")
            closed_position = sl_results[0].position
            print(f"   平仓价: ${closed_position.metadata.get('close_price')}")
            print(f"   亏损: ${closed_position.realized_pnl:.2f}")
            return True
        else:
            print(f"❌ 止损未触发或执行失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_take_profit_trigger():
    """测试 12: 止盈触发"""
    print("\n" + "=" * 50)
    print("测试 12: 止盈触发")
    print("=" * 50)

    try:
        exchange, _, position_manager, _ = create_test_managers()

        # 开仓
        signal = {
            'action': 'BUY',
            'symbol': 'BTC',
            'entry_price': 50000,
            'stop_loss': 48000,
            'take_profit': 55000,
            'position_size': 0.1,
            'leverage': 5
        }

        open_result = position_manager.open_position(signal)
        if not open_result.success:
            print(f"❌ 开仓失败")
            return False

        position = open_result.position
        print(f"仓位已开: 止盈价=${position.take_profit}")

        # 模拟价格突破止盈
        print(f"模拟价格上涨至 $55500...")
        current_prices = {'BTC': 55500}

        # 检查止盈
        tp_results = position_manager.check_take_profit(
            positions=[position],
            current_prices=current_prices
        )

        if tp_results and tp_results[0].success:
            print(f"✅ 止盈触发并执行成功")
            closed_position = tp_results[0].position
            print(f"   平仓价: ${closed_position.metadata.get('close_price')}")
            print(f"   盈利: ${closed_position.realized_pnl:.2f}")
            return True
        else:
            print(f"❌ 止盈未触发或执行失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_order_statistics():
    """测试 13: 订单统计"""
    print("\n" + "=" * 50)
    print("测试 13: 订单统计")
    print("=" * 50)

    try:
        _, order_manager, _, _ = create_test_managers()

        # 下几个订单
        for i in range(3):
            signal = {
                'action': 'BUY',
                'symbol': 'BTC',
                'entry_price': 50000 + i * 100,
                'position_size': 0.1,
                'leverage': 5
            }
            market_data = {'symbol': 'BTC', 'last_price': 50000}
            order_manager.place_order(signal, market_data)

        # 获取统计
        stats = order_manager.get_statistics()

        print(f"订单统计:")
        print(f"  总订单数: {stats['total_orders']}")
        print(f"  活跃订单: {stats['active_orders']}")
        print(f"  已成交: {stats['filled_orders']}")
        print(f"  已取消: {stats['canceled_orders']}")
        print(f"  成功率: {stats['success_rate']:.1f}%")
        print(f"  总手续费: ${stats['total_fees']:.2f}")

        print(f"\n✅ 统计获取成功")
        return True

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_position_statistics():
    """测试 14: 仓位统计"""
    print("\n" + "=" * 50)
    print("测试 14: 仓位统计")
    print("=" * 50)

    try:
        _, _, position_manager, _ = create_test_managers()

        # 开平几个仓位
        symbols = ['BTC', 'ETH']
        for symbol in symbols:
            signal = {
                'action': 'BUY',
                'symbol': symbol,
                'entry_price': 50000 if symbol == 'BTC' else 3000,
                'position_size': 0.1,
                'leverage': 5
            }
            position_manager.open_position(signal)

        # 平掉一个
        position_manager.close_position('BTC')

        # 获取统计
        stats = position_manager.get_statistics()

        print(f"仓位统计:")
        print(f"  总仓位数: {stats['total_positions']}")
        print(f"  开仓数: {stats['open_positions']}")
        print(f"  已平仓: {stats['closed_positions']}")
        print(f"  已实现盈亏: ${stats['total_realized_pnl']:.2f}")
        print(f"  未实现盈亏: ${stats['total_unrealized_pnl']:.2f}")
        print(f"  总盈亏: ${stats['total_pnl']:.2f}")
        print(f"  胜率: {stats['win_rate']:.1f}%")

        print(f"\n✅ 统计获取成功")
        return True

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 50)
    print("订单和仓位管理器测试")
    print("=" * 50)

    # 设置日志
    setup_logging()

    # 运行测试
    results = {
        "订单管理器初始化": test_order_manager_initialization(),
        "下市价单": test_place_market_order(),
        "下限价单": test_place_limit_order(),
        "订单监控": test_monitor_order(),
        "取消订单": test_cancel_order(),
        "仓位管理器初始化": test_position_manager_initialization(),
        "开仓": test_open_position(),
        "平仓": test_close_position(),
        "加仓": test_add_to_position(),
        "减仓": test_reduce_position(),
        "止损触发": test_stop_loss_trigger(),
        "止盈触发": test_take_profit_trigger(),
        "订单统计": test_order_statistics(),
        "仓位统计": test_position_statistics(),
    }

    # 输出测试结果
    print("\n" + "=" * 50)
    print("测试结果汇总")
    print("=" * 50)

    passed = sum(results.values())
    total = len(results)

    for test_name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{test_name}: {status}")

    print(f"\n总通过率: {passed}/{total} ({passed/total*100:.1f}%)")

    if passed == total:
        print("\n🎉 所有测试通过！")
    else:
        print(f"\n⚠️  有 {total - passed} 个测试失败")


if __name__ == "__main__":
    main()
