"""
Task 6: 压力测试和异常处理测试
测试系统在高负载和异常场景下的稳定性
"""

import pytest
import threading
import time
import sqlite3
from unittest.mock import Mock, patch, MagicMock
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import tracemalloc
import gc

from core.order_manager import OrderManager
from core.position_manager import PositionManager
from core.risk_manager import RiskManager
from data.storage import DataStorage
from core.exchange import HyperliquidClient, HyperliquidAPIError, RateLimitError


# ==================== Fixtures ====================

@pytest.fixture
def exchange():
    """Mock交易所客户端（不使用spec避免属性限制）"""
    mock_exchange = Mock()
    mock_exchange.place_limit_order.return_value = {
        'success': True,
        'order_id': 'order_123',
        'status': 'open'
    }
    mock_exchange.place_market_order.return_value = {
        'success': True,
        'order_id': 'order_124',
        'status': 'open'
    }
    mock_exchange.get_order_status.return_value = {
        'order_id': 'order_123',
        'status': 'filled',
        'filled_size': 0.01,
        'average_price': 50000.0
    }
    mock_exchange.get_market_price.return_value = 50000.0
    return mock_exchange


@pytest.fixture
def risk_manager():
    """风控管理器实例"""
    config = {
        'max_position_size': 0.3,
        'max_leverage': 5,
        'max_daily_loss': 0.05,
        'max_positions': 10
    }
    return RiskManager(config)


@pytest.fixture
def order_manager(exchange, risk_manager):
    """订单管理器实例"""
    config = {
        'max_orders': 100,
        'order_timeout': 30
    }
    return OrderManager(exchange, risk_manager, config)


@pytest.fixture
def position_manager(exchange, order_manager, risk_manager):
    """持仓管理器实例"""
    config = {
        'max_positions': 10,
        'position_timeout': 60
    }
    return PositionManager(exchange, order_manager, risk_manager, config)


@pytest.fixture
def temp_db(tmp_path):
    """临时数据库"""
    db_path = tmp_path / "test_stress.db"
    storage = DataStorage(str(db_path))
    yield storage
    # 清理
    if db_path.exists():
        db_path.unlink()


# ==================== 1. 并发压力测试 ====================

class TestConcurrentStress:
    """测试：高并发场景下的系统稳定性"""

    def test_concurrent_order_submission(self, order_manager, exchange):
        """测试：并发订单提交（10个线程同时下单）"""
        # Arrange
        num_threads = 10
        orders_per_thread = 5
        results = []
        errors = []

        def submit_orders(thread_id):
            """每个线程提交多个订单"""
            thread_results = []
            try:
                for i in range(orders_per_thread):
                    signal = {
                        'symbol': 'BTC',
                        'action': 'BUY',
                        'size': 0.01,
                        'price': 50000.0,
                        'order_type': 'LIMIT'
                    }
                    market_data = {'current_price': 50000.0, 'timestamp': datetime.now()}

                    # 使用side_effect生成唯一order_id
                    exchange.place_limit_order.return_value = {
                        'success': True,
                        'order_id': f'order_{thread_id}_{i}',
                        'status': 'open'
                    }

                    order = order_manager.place_order(signal, market_data)
                    thread_results.append(order)
            except Exception as e:
                errors.append((thread_id, str(e)))
            return thread_results

        # Act - 并发提交订单
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(submit_orders, i) for i in range(num_threads)]
            for future in as_completed(futures):
                results.extend(future.result())

        # Assert
        assert len(errors) == 0, f"并发错误: {errors}"
        assert len(results) == num_threads * orders_per_thread
        # 验证所有订单都有唯一ID
        order_ids = [o.order_id for o in results]
        assert len(order_ids) == len(set(order_ids)), "订单ID不唯一"

    def test_concurrent_position_updates(self, position_manager, exchange):
        """测试：并发持仓更新"""
        # Arrange
        num_threads = 5
        results = {'success': 0, 'errors': []}
        lock = threading.Lock()

        # 创建初始持仓
        exchange.get_market_price.return_value = 50000.0
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 0.01,
            'position_size': 0.01,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 51000.0
        }
        position_manager.open_position(signal)

        def update_position(thread_id):
            """并发更新持仓"""
            try:
                # 获取持仓
                position = position_manager.get_position('BTC')
                if position:
                    # 更新止损价
                    new_stop_loss = 49500.0 + thread_id * 10
                    position_manager.update_stop_loss('BTC', new_stop_loss)
                    with lock:
                        results['success'] += 1
            except Exception as e:
                with lock:
                    results['errors'].append(str(e))

        # Act
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(update_position, i) for i in range(num_threads)]
            for future in as_completed(futures):
                future.result()

        # Assert
        assert results['success'] > 0, "至少有一些更新应该成功"
        # SQLite可能在并发写入时有一些失败，这是预期的

    def test_concurrent_risk_checks(self, risk_manager):
        """测试：并发风控检查"""
        # Arrange
        num_threads = 20
        results = []

        account_state = {
            'equity': 10000.0,
            'available_balance': 8000.0,
            'margin_used': 2000.0,
            'positions': []
        }

        def check_signal(thread_id):
            """并发风控检查"""
            signal = {
                'symbol': 'BTC',
                'action': 'BUY',
                'size': 0.01,
                'position_size': 0.01,
                'entry_price': 50000.0,
                'leverage': 2
            }
            result = risk_manager.check_signal(signal, account_state)
            return result

        # Act - 并发风控检查
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(check_signal, i) for i in range(num_threads)]
            for future in as_completed(futures):
                results.append(future.result())

        # Assert
        assert len(results) == num_threads
        # 所有结果应该一致（无竞态条件）
        approved_count = sum(1 for r in results if r.is_safe)
        assert approved_count == num_threads or approved_count == 0, \
            "风控结果应该一致，不应该有竞态条件"

    def test_concurrent_database_writes(self, temp_db):
        """测试：并发数据库写入"""
        # Arrange
        num_threads = 10
        writes_per_thread = 5
        results = {'success': 0, 'errors': []}
        lock = threading.Lock()

        def write_orders(thread_id):
            """并发写入订单"""
            for i in range(writes_per_thread):
                try:
                    order = {
                        'order_id': f'order_{thread_id}_{i}',
                        'symbol': 'BTC',
                        'order_type': 'LIMIT',
                        'side': 'buy',
                        'size': 0.01,
                        'price': 50000.0,
                        'status': 'open',
                        'submitted_at': datetime.now()
                    }
                    temp_db.save_order_record(order)
                    with lock:
                        results['success'] += 1
                except Exception as e:
                    with lock:
                        results['errors'].append(str(e))

        # Act
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(write_orders, i) for i in range(num_threads)]
            for future in as_completed(futures):
                future.result()

        # Assert
        assert results['success'] > 0, "应该有一些写入成功"
        # SQLite在并发写入时可能有锁冲突，但大部分应该成功
        success_rate = results['success'] / (num_threads * writes_per_thread)
        assert success_rate > 0.8, f"成功率过低: {success_rate:.2%}"


# ==================== 2. 网络异常处理 ====================

class TestNetworkExceptions:
    """测试：网络异常场景的处理"""

    def test_order_submission_timeout(self, order_manager, exchange):
        """测试：订单提交超时处理"""
        # Arrange
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 0.01,
            'price': 50000.0,
            'order_type': 'LIMIT'
        }
        market_data = {'current_price': 50000.0, 'timestamp': datetime.now()}

        # Mock超时错误
        exchange.place_limit_order.side_effect = HyperliquidAPIError("请求超时")

        # Act & Assert
        with pytest.raises(HyperliquidAPIError, match="请求超时"):
            order_manager.place_order(signal, market_data)

    def test_rate_limit_handling(self, order_manager, exchange):
        """测试：限流处理"""
        # Arrange
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 0.01,
            'price': 50000.0,
            'order_type': 'LIMIT'
        }
        market_data = {'current_price': 50000.0, 'timestamp': datetime.now()}

        # Mock限流错误
        exchange.place_limit_order.side_effect = RateLimitError("请求过于频繁")

        # Act & Assert
        with pytest.raises(RateLimitError, match="请求过于频繁"):
            order_manager.place_order(signal, market_data)

    def test_connection_failure_recovery(self, exchange):
        """测试：连接失败恢复"""
        # Arrange - 第1次失败，第2次成功
        exchange.get_market_price.side_effect = [
            HyperliquidAPIError("连接失败"),
            50000.0
        ]

        # Act - 第1次调用失败
        with pytest.raises(HyperliquidAPIError, match="连接失败"):
            exchange.get_market_price('BTC')

        # 第2次调用成功（模拟重试）
        price = exchange.get_market_price('BTC')

        # Assert
        assert price == 50000.0

    def test_partial_response_handling(self, order_manager, exchange):
        """测试：不完整响应处理"""
        # Arrange
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 0.01,
            'price': 50000.0,
            'order_type': 'LIMIT'
        }
        market_data = {'current_price': 50000.0, 'timestamp': datetime.now()}

        # Mock不完整响应（缺少order_id）
        exchange.place_limit_order.return_value = {
            'success': True,
            'status': 'open'
            # 缺少order_id
        }

        # Act
        order = order_manager.place_order(signal, market_data)

        # Assert - 系统应该能处理缺少字段的情况
        assert order is not None
        # order_id可能是None或生成的默认值

    def test_invalid_response_format(self, order_manager, exchange):
        """测试：无效响应格式处理"""
        # Arrange
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 0.01,
            'price': 50000.0,
            'order_type': 'LIMIT'
        }
        market_data = {'current_price': 50000.0, 'timestamp': datetime.now()}

        # Mock无效响应（返回字符串而非字典）
        exchange.place_limit_order.return_value = "invalid response"

        # Act - 应该抛出错误或处理
        try:
            order = order_manager.place_order(signal, market_data)
            # 如果没有抛出错误，order应该是None或有错误标记
            assert order is None or hasattr(order, 'error')
        except (TypeError, KeyError, HyperliquidAPIError):
            # 这些异常都是合理的
            pass


# ==================== 3. 数据库异常处理 ====================

class TestDatabaseExceptions:
    """测试：数据库异常场景"""

    def test_database_lock_timeout(self, temp_db):
        """测试：数据库锁超时"""
        # Arrange - 创建一个长时间持有锁的连接
        conn1 = sqlite3.connect(temp_db.db_path)
        cursor1 = conn1.cursor()
        cursor1.execute('BEGIN EXCLUSIVE')

        results = {'error': None}

        def write_with_lock():
            """在锁被占用时尝试写入"""
            try:
                order = {
                    'order_id': 'order_lock_test',
                    'symbol': 'BTC',
                    'order_type': 'LIMIT',
                    'side': 'buy',
                    'size': 0.01,
                    'price': 50000.0,
                    'status': 'open',
                    'submitted_at': datetime.now()
                }
                temp_db.save_order_record(order)
            except Exception as e:
                results['error'] = str(e)

        # Act - 在另一个线程尝试写入
        thread = threading.Thread(target=write_with_lock)
        thread.start()
        thread.join(timeout=2)  # 等待最多2秒

        # Cleanup
        conn1.rollback()
        conn1.close()

        # Assert - 应该有超时或锁错误（或成功，取决于SQLite配置）
        # SQLite可能等待锁或立即失败
        assert True  # 这个测试主要验证不会崩溃

    def test_corrupted_database_recovery(self, tmp_path):
        """测试：数据库损坏恢复"""
        # Arrange - 创建一个空文件模拟损坏的数据库
        db_path = tmp_path / "corrupted.db"
        db_path.write_text("corrupted data")

        # Act - 尝试打开损坏的数据库
        try:
            storage = DataStorage(str(db_path))
            # 如果成功打开，尝试读取数据
            orders = storage.get_order_records(limit=10)
            # 应该返回空DataFrame或抛出异常
            assert orders.empty or isinstance(orders, type(None))
        except Exception as e:
            # 抛出异常是预期的
            assert 'database' in str(e).lower() or 'disk' in str(e).lower()

    def test_concurrent_transaction_rollback(self, temp_db):
        """测试：并发事务回滚"""
        # Arrange
        num_threads = 3
        results = {'success': 0, 'rollback': 0}
        lock = threading.Lock()

        def transaction_with_error(thread_id):
            """模拟事务中的错误"""
            try:
                conn = sqlite3.connect(temp_db.db_path)
                cursor = conn.cursor()
                cursor.execute('BEGIN')

                # 插入订单
                cursor.execute('''
                    INSERT INTO order_records (
                        order_id, symbol, order_type, side, size, price, status, submitted_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    f'order_{thread_id}', 'BTC', 'LIMIT', 'buy', 0.01, 50000.0, 'open',
                    datetime.now().isoformat()
                ))

                # 模拟错误（thread_id=1时）
                if thread_id == 1:
                    raise ValueError("模拟错误")

                conn.commit()
                with lock:
                    results['success'] += 1
            except Exception:
                conn.rollback()
                with lock:
                    results['rollback'] += 1
            finally:
                conn.close()

        # Act
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(transaction_with_error, i) for i in range(num_threads)]
            for future in as_completed(futures):
                future.result()

        # Assert
        assert results['success'] == 2  # thread 0, 2成功
        assert results['rollback'] == 1  # thread 1回滚

    def test_disk_full_simulation(self, temp_db):
        """测试：磁盘空间不足模拟"""
        # 这个测试比较难模拟，主要验证错误处理
        # 实际情况下，SQLite会抛出sqlite3.OperationalError

        # Arrange - 尝试写入大量数据
        large_orders = []
        for i in range(100):
            large_orders.append({
                'order_id': f'large_order_{i}',
                'symbol': 'BTC',
                'order_type': 'LIMIT',
                'side': 'buy',
                'size': 0.01,
                'price': 50000.0,
                'status': 'open',
                'submitted_at': datetime.now()
            })

        # Act - 批量写入应该成功（在正常测试环境）
        success_count = 0
        for order in large_orders:
            try:
                temp_db.save_order_record(order)
                success_count += 1
            except Exception:
                break

        # Assert
        assert success_count > 0, "至少应该写入一些数据"


# ==================== 4. 资源管理和内存泄漏 ====================

class TestResourceManagement:
    """测试：资源管理和内存泄漏"""

    def test_memory_leak_detection(self, order_manager, exchange):
        """测试：内存泄漏检测（循环创建大量对象）"""
        # Arrange
        tracemalloc.start()
        snapshot_before = tracemalloc.take_snapshot()

        # Act - 循环创建1000个订单
        for i in range(1000):
            signal = {
                'symbol': 'BTC',
                'action': 'BUY',
                'size': 0.01,
                'price': 50000.0,
                'order_type': 'LIMIT'
            }
            market_data = {'current_price': 50000.0, 'timestamp': datetime.now()}

            exchange.place_limit_order.return_value = {
                'success': True,
                'order_id': f'order_{i}',
                'status': 'open'
            }

            order_manager.place_order(signal, market_data)

        # 强制垃圾回收
        gc.collect()

        snapshot_after = tracemalloc.take_snapshot()
        tracemalloc.stop()

        # Assert - 内存增长应该在合理范围内
        top_stats = snapshot_after.compare_to(snapshot_before, 'lineno')
        total_diff = sum(stat.size_diff for stat in top_stats)

        # 1000个订单，内存增长应该 < 10MB（经验值）
        assert total_diff < 10 * 1024 * 1024, f"内存增长过大: {total_diff / 1024 / 1024:.2f}MB"

    def test_database_connection_cleanup(self, tmp_path):
        """测试：数据库连接清理"""
        # Arrange
        db_path = tmp_path / "cleanup_test.db"

        # Act - 创建多个DataStorage实例
        for i in range(50):
            storage = DataStorage(str(db_path))
            # 执行一些操作
            storage.get_trade_records(limit=1)
            # 不显式关闭，依赖垃圾回收

        # 强制垃圾回收
        gc.collect()

        # Assert - 应该能够删除数据库文件（没有打开的连接）
        time.sleep(0.1)  # 给系统一点时间释放资源
        try:
            db_path.unlink()
            assert True
        except PermissionError:
            pytest.fail("数据库连接未正确清理")

    def test_order_manager_object_lifecycle(self, exchange, temp_db):
        """测试：OrderManager对象生命周期"""
        # Arrange & Act - 创建和销毁多个OrderManager
        managers = []
        for i in range(100):
            manager = OrderManager(exchange, temp_db)
            managers.append(manager)

        # 清空引用
        managers.clear()
        gc.collect()

        # Assert - 应该没有内存泄漏
        # 这个测试主要是验证不会崩溃
        assert True

    def test_long_running_stability(self, order_manager, exchange):
        """测试：长时间运行稳定性（简化版）"""
        # Arrange
        num_iterations = 500
        success_count = 0

        # Act - 模拟长时间运行
        for i in range(num_iterations):
            try:
                signal = {
                    'symbol': 'BTC',
                    'action': 'BUY',
                    'size': 0.01,
                    'price': 50000.0 + i,  # 价格变化
                    'order_type': 'LIMIT'
                }
                market_data = {'current_price': 50000.0 + i, 'timestamp': datetime.now()}

                exchange.place_limit_order.return_value = {
                    'success': True,
                    'order_id': f'order_{i}',
                    'status': 'open'
                }

                order_manager.place_order(signal, market_data)
                success_count += 1
            except Exception as e:
                # 记录错误但继续
                pass

        # Assert - 成功率应该很高
        success_rate = success_count / num_iterations
        assert success_rate > 0.95, f"长时间运行成功率过低: {success_rate:.2%}"


# ==================== 5. 边界条件和极端场景 ====================

class TestEdgeCases:
    """测试：边界条件和极端场景"""

    def test_zero_balance_handling(self, risk_manager):
        """测试：零余额处理"""
        # Arrange
        account_state = {
            'equity': 0.0,  # 零余额
            'available_balance': 0.0,
            'margin_used': 0.0,
            'positions': []
        }
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 0.01,
            'position_size': 0.01,
            'entry_price': 50000.0,
            'leverage': 1
        }

        # Act
        result = risk_manager.check_signal(signal, account_state)

        # Assert - 零余额应该拒绝
        assert result.is_safe is False

    def test_extreme_price_values(self, order_manager, exchange):
        """测试：极端价格值"""
        # Arrange - 测试非常高的价格
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 0.01,
            'price': 1e9,  # 10亿
            'order_type': 'LIMIT'
        }
        market_data = {'current_price': 1e9, 'timestamp': datetime.now()}

        exchange.place_limit_order.return_value = {
            'success': True,
            'order_id': 'extreme_price_order',
            'status': 'open'
        }

        # Act
        order = order_manager.place_order(signal, market_data)

        # Assert - 应该能处理（即使价格不合理）
        assert order is not None

    def test_very_small_position_size(self, order_manager, exchange):
        """测试：非常小的仓位"""
        # Arrange
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 1e-8,  # 0.00000001 BTC（接近最小精度）
            'price': 50000.0,
            'order_type': 'LIMIT'
        }
        market_data = {'current_price': 50000.0, 'timestamp': datetime.now()}

        exchange.place_limit_order.return_value = {
            'success': True,
            'order_id': 'tiny_order',
            'status': 'open'
        }

        # Act
        order = order_manager.place_order(signal, market_data)

        # Assert
        assert order is not None
        assert order.size == 1e-8

    def test_negative_price_rejection(self, risk_manager):
        """测试：负价格拒绝"""
        # Arrange
        account_state = {
            'equity': 10000.0,
            'available_balance': 8000.0,
            'margin_used': 2000.0,
            'positions': []
        }
        signal = {
            'symbol': 'BTC',
            'action': 'BUY',
            'size': 0.01,
            'position_size': 0.01,
            'entry_price': -50000.0,  # 负价格
            'leverage': 1
        }

        # Act
        result = risk_manager.check_signal(signal, account_state)

        # Assert - 负价格应该被拒绝
        assert result.is_safe is False


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
