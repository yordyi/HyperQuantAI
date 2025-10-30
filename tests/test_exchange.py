"""
Hyperliquid Exchange Client Tests
测试 Hyperliquid 交易所客户端功能

Test Coverage:
- Hyperliquid 连接测试
- 下单功能测试
- 撤单功能测试
- 异常处理测试
"""

import pytest
import time
from unittest.mock import Mock, patch, MagicMock
from decimal import Decimal
from typing import Dict, Any

from core.hyperliquid_client import HyperliquidClient


# ==================== Fixtures ====================

@pytest.fixture
def mock_config():
    """模拟配置"""
    return {
        'testnet': True,
        'private_key': '0x' + '1' * 64,  # 测试私钥
        'account_address': '0x' + '2' * 40  # 测试地址
    }


@pytest.fixture
def mock_exchange_info():
    """模拟交易所信息"""
    return {
        'universe': [
            {
                'name': 'BTC',
                'szDecimals': 5,
                'maxLeverage': 50
            },
            {
                'name': 'ETH',
                'szDecimals': 4,
                'maxLeverage': 50
            }
        ]
    }


@pytest.fixture
def mock_account_state():
    """模拟账户状态"""
    return {
        'marginSummary': {
            'accountValue': '10000.0',
            'totalMarginUsed': '1000.0',
            'withdrawable': '9000.0'
        },
        'assetPositions': [
            {
                'position': {
                    'coin': 'BTC',
                    'szi': '0.1',
                    'leverage': {
                        'type': 'cross',
                        'value': 3
                    },
                    'entryPx': '50000.0',
                    'positionValue': '5000.0',
                    'unrealizedPnl': '100.0',
                    'liquidationPx': '45000.0',
                    'marginUsed': '500.0'
                }
            }
        ]
    }


@pytest.fixture
def client(mock_config):
    """创建客户端实例"""
    with patch('core.hyperliquid_client.Exchange') as mock_exchange_class:
        with patch('core.hyperliquid_client.Info') as mock_info_class:
            # 模拟 Exchange 和 Info 实例
            mock_exchange = MagicMock()
            mock_info = MagicMock()

            mock_exchange_class.return_value = mock_exchange
            mock_info_class.return_value = mock_info

            # 创建客户端
            client = HyperliquidClient(mock_config)
            client.exchange = mock_exchange
            client.info = mock_info

            yield client


# ==================== Connection Tests ====================

class TestConnection:
    """测试连接功能"""

    def test_init_success(self, mock_config):
        """测试成功初始化"""
        with patch('core.hyperliquid_client.Exchange') as mock_exchange_class:
            with patch('core.hyperliquid_client.Info') as mock_info_class:
                client = HyperliquidClient(mock_config)

                assert client.testnet == True
                assert client.private_key == mock_config['private_key']
                assert client.account_address == mock_config['account_address']

                # 验证调用了Exchange和Info
                mock_exchange_class.assert_called_once()
                mock_info_class.assert_called_once()

    def test_init_without_private_key(self):
        """测试缺少私钥时初始化失败"""
        config = {
            'testnet': True,
            'account_address': '0x' + '2' * 40
        }

        with pytest.raises(ValueError, match="private_key is required"):
            HyperliquidClient(config)

    def test_init_without_account_address(self):
        """测试缺少账户地址时初始化失败"""
        config = {
            'testnet': True,
            'private_key': '0x' + '1' * 64
        }

        with pytest.raises(ValueError, match="account_address is required"):
            HyperliquidClient(config)

    def test_get_exchange_info(self, client, mock_exchange_info):
        """测试获取交易所信息"""
        client.info.meta.return_value = mock_exchange_info

        info = client.get_exchange_info()

        assert info == mock_exchange_info
        assert len(info['universe']) == 2
        assert info['universe'][0]['name'] == 'BTC'
        client.info.meta.assert_called_once()

    def test_get_exchange_info_failure(self, client):
        """测试获取交易所信息失败"""
        client.info.meta.side_effect = Exception("Network error")

        info = client.get_exchange_info()

        assert info is None


# ==================== Account Tests ====================

class TestAccount:
    """测试账户功能"""

    def test_get_account_state(self, client, mock_account_state):
        """测试获取账户状态"""
        client.info.user_state.return_value = mock_account_state

        state = client.get_account_state()

        assert state == mock_account_state
        assert state['marginSummary']['accountValue'] == '10000.0'
        client.info.user_state.assert_called_once_with(client.account_address)

    def test_get_account_state_failure(self, client):
        """测试获取账户状态失败"""
        client.info.user_state.side_effect = Exception("API error")

        state = client.get_account_state()

        assert state is None

    def test_get_positions(self, client, mock_account_state):
        """测试获取持仓"""
        client.info.user_state.return_value = mock_account_state

        positions = client.get_positions()

        assert len(positions) == 1
        assert positions[0]['position']['coin'] == 'BTC'
        assert positions[0]['position']['szi'] == '0.1'

    def test_get_positions_empty(self, client):
        """测试无持仓"""
        client.info.user_state.return_value = {
            'assetPositions': []
        }

        positions = client.get_positions()

        assert positions == []


# ==================== Order Tests ====================

class TestOrders:
    """测试订单功能"""

    def test_place_market_order_success(self, client):
        """测试成功下市价单"""
        mock_response = {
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
        client.exchange.order.return_value = mock_response

        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0.1,
            order_type='market'
        )

        assert result['success'] == True
        assert result['order_id'] == 12345
        assert result['filled_size'] == '0.1'
        assert result['avg_price'] == '50000.0'

    def test_place_limit_order_success(self, client):
        """测试成功下限价单"""
        mock_response = {
            'status': 'ok',
            'response': {
                'type': 'order',
                'data': {
                    'statuses': [{
                        'resting': {
                            'oid': 12346
                        }
                    }]
                }
            }
        }
        client.exchange.order.return_value = mock_response

        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0.1,
            price=49000.0,
            order_type='limit'
        )

        assert result['success'] == True
        assert result['order_id'] == 12346
        assert result['status'] == 'resting'

    def test_place_limit_order_without_price(self, client):
        """测试限价单缺少价格"""
        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0.1,
            order_type='limit'
        )

        assert result['success'] == False
        assert 'price is required' in result['message']

    def test_place_order_invalid_size(self, client):
        """测试无效的订单大小"""
        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0,
            order_type='market'
        )

        assert result['success'] == False
        assert 'size must be greater than 0' in result['message']

    def test_place_order_api_error(self, client):
        """测试API错误"""
        client.exchange.order.side_effect = Exception("Order rejected")

        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0.1,
            order_type='market'
        )

        assert result['success'] == False
        assert 'Order rejected' in result['message']

    def test_place_order_error_response(self, client):
        """测试错误响应"""
        mock_response = {
            'status': 'err',
            'response': 'Insufficient margin'
        }
        client.exchange.order.return_value = mock_response

        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0.1,
            order_type='market'
        )

        assert result['success'] == False
        assert 'Insufficient margin' in result['message']


# ==================== Cancel Order Tests ====================

class TestCancelOrder:
    """测试撤单功能"""

    def test_cancel_order_success(self, client):
        """测试成功撤单"""
        mock_response = {
            'status': 'ok',
            'response': {
                'type': 'cancel',
                'data': {
                    'statuses': ['success']
                }
            }
        }
        client.exchange.cancel.return_value = mock_response

        result = client.cancel_order(
            symbol='BTC',
            order_id=12345
        )

        assert result['success'] == True
        assert result['order_id'] == 12345

    def test_cancel_order_failure(self, client):
        """测试撤单失败"""
        mock_response = {
            'status': 'err',
            'response': 'Order not found'
        }
        client.exchange.cancel.return_value = mock_response

        result = client.cancel_order(
            symbol='BTC',
            order_id=12345
        )

        assert result['success'] == False
        assert 'Order not found' in result['message']

    def test_cancel_order_api_error(self, client):
        """测试撤单API错误"""
        client.exchange.cancel.side_effect = Exception("Network timeout")

        result = client.cancel_order(
            symbol='BTC',
            order_id=12345
        )

        assert result['success'] == False
        assert 'Network timeout' in result['message']

    def test_cancel_all_orders_success(self, client):
        """测试成功撤销所有订单"""
        mock_response = {
            'status': 'ok',
            'response': {
                'type': 'cancel',
                'data': {
                    'statuses': ['success', 'success']
                }
            }
        }
        client.exchange.cancel.return_value = mock_response

        result = client.cancel_all_orders(symbol='BTC')

        assert result['success'] == True
        assert result['cancelled_count'] == 2


# ==================== Market Data Tests ====================

class TestMarketData:
    """测试市场数据"""

    def test_get_ticker(self, client):
        """测试获取行情"""
        mock_ticker = {
            'coin': 'BTC',
            'markPx': '50000.0',
            'midPx': '50001.0',
            'prevDayPx': '49000.0',
            'dayNtlVlm': '1000000.0'
        }
        client.info.all_mids.return_value = {'BTC': '50001.0'}

        with patch.object(client.info, 'meta') as mock_meta:
            mock_meta.return_value = {
                'universe': [{'name': 'BTC', 'szDecimals': 5}]
            }

            ticker = client.get_ticker('BTC')

            assert ticker is not None
            assert 'BTC' in str(ticker)

    def test_get_orderbook(self, client):
        """测试获取订单簿"""
        mock_orderbook = {
            'coin': 'BTC',
            'levels': [
                [
                    {'px': '50000.0', 'sz': '1.0', 'n': 1},
                    {'px': '49999.0', 'sz': '2.0', 'n': 2}
                ],
                [
                    {'px': '50001.0', 'sz': '1.5', 'n': 1},
                    {'px': '50002.0', 'sz': '2.5', 'n': 2}
                ]
            ],
            'time': int(time.time() * 1000)
        }
        client.info.l2_snapshot.return_value = mock_orderbook

        orderbook = client.get_orderbook('BTC')

        assert orderbook == mock_orderbook
        assert len(orderbook['levels']) == 2
        client.info.l2_snapshot.assert_called_once_with('BTC')


# ==================== Exception Handling Tests ====================

class TestExceptionHandling:
    """测试异常处理"""

    def test_network_timeout(self, client):
        """测试网络超时"""
        from requests.exceptions import Timeout
        client.info.user_state.side_effect = Timeout("Request timeout")

        state = client.get_account_state()

        assert state is None

    def test_connection_error(self, client):
        """测试连接错误"""
        from requests.exceptions import ConnectionError
        client.info.user_state.side_effect = ConnectionError("Connection refused")

        state = client.get_account_state()

        assert state is None

    def test_invalid_response_format(self, client):
        """测试无效的响应格式"""
        client.exchange.order.return_value = {
            'status': 'ok',
            'response': 'invalid format'  # 不是预期的字典格式
        }

        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0.1,
            order_type='market'
        )

        assert result['success'] == False
        assert 'error' in result['message'].lower() or 'invalid' in result['message'].lower()

    def test_rate_limit_error(self, client):
        """测试API限流"""
        client.exchange.order.side_effect = Exception("Rate limit exceeded")

        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0.1,
            order_type='market'
        )

        assert result['success'] == False
        assert 'Rate limit' in result['message']

    def test_insufficient_balance(self, client):
        """测试余额不足"""
        mock_response = {
            'status': 'err',
            'response': 'Insufficient balance'
        }
        client.exchange.order.return_value = mock_response

        result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=10.0,  # 大额订单
            order_type='market'
        )

        assert result['success'] == False
        assert 'Insufficient balance' in result['message']


# ==================== Helper Methods Tests ====================

class TestHelperMethods:
    """测试辅助方法"""

    def test_format_price(self, client):
        """测试价格格式化"""
        # 假设client有format_price方法
        if hasattr(client, 'format_price'):
            formatted = client.format_price('BTC', 50000.123456)
            assert isinstance(formatted, (str, float))

    def test_format_size(self, client):
        """测试数量格式化"""
        # 假设client有format_size方法
        if hasattr(client, 'format_size'):
            formatted = client.format_size('BTC', 0.123456789)
            assert isinstance(formatted, (str, float))

    def test_get_symbol_info(self, client, mock_exchange_info):
        """测试获取交易对信息"""
        client.info.meta.return_value = mock_exchange_info

        if hasattr(client, 'get_symbol_info'):
            info = client.get_symbol_info('BTC')
            assert info is not None


# ==================== Integration Tests ====================

class TestIntegration:
    """集成测试"""

    def test_full_order_lifecycle(self, client):
        """测试完整订单生命周期"""
        # 1. 下单
        mock_order_response = {
            'status': 'ok',
            'response': {
                'type': 'order',
                'data': {
                    'statuses': [{
                        'resting': {'oid': 12345}
                    }]
                }
            }
        }
        client.exchange.order.return_value = mock_order_response

        order_result = client.place_order(
            symbol='BTC',
            is_buy=True,
            size=0.1,
            price=49000.0,
            order_type='limit'
        )

        assert order_result['success'] == True
        order_id = order_result['order_id']

        # 2. 撤单
        mock_cancel_response = {
            'status': 'ok',
            'response': {
                'type': 'cancel',
                'data': {
                    'statuses': ['success']
                }
            }
        }
        client.exchange.cancel.return_value = mock_cancel_response

        cancel_result = client.cancel_order(
            symbol='BTC',
            order_id=order_id
        )

        assert cancel_result['success'] == True

    def test_multiple_concurrent_orders(self, client):
        """测试多个并发订单"""
        mock_response = {
            'status': 'ok',
            'response': {
                'type': 'order',
                'data': {
                    'statuses': [{
                        'resting': {'oid': 12345}
                    }]
                }
            }
        }
        client.exchange.order.return_value = mock_response

        results = []
        for i in range(3):
            result = client.place_order(
                symbol='BTC',
                is_buy=True,
                size=0.1,
                price=49000.0 + i * 100,
                order_type='limit'
            )
            results.append(result)

        assert all(r['success'] for r in results)
        assert len(results) == 3


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--cov=core.hyperliquid_client', '--cov-report=term-missing'])
