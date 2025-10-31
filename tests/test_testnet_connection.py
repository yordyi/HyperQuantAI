"""
测试网连接验证测试
验证Hyperliquid客户端的配置、初始化和基本API调用
"""

import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from eth_account import Account

from core.exchange import (
    HyperliquidClient, OrderRequest, OrderType, TimeInForce,
    HyperliquidAPIError, RateLimitError, InsufficientBalanceError
)


# ==================== Fixtures ====================

@pytest.fixture
def test_private_key():
    """生成测试用私钥"""
    # 使用一个固定的测试私钥（仅用于测试，不是真实账户）
    return "0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef"


@pytest.fixture
def testnet_config(test_private_key):
    """测试网配置"""
    return {
        'private_key': test_private_key,
        'testnet': True,
        'timeout': 30,
        'max_retries': 3
    }


@pytest.fixture
def mainnet_config(test_private_key):
    """主网配置"""
    return {
        'private_key': test_private_key,
        'testnet': False,
        'timeout': 30,
        'max_retries': 3
    }


@pytest.fixture
def mock_requests_post():
    """Mock requests.post"""
    with patch('requests.post') as mock_post:
        yield mock_post


@pytest.fixture
def mock_requests_get():
    """Mock requests.get"""
    with patch('requests.get') as mock_get:
        yield mock_get


# ==================== 测试类：客户端初始化 ====================

class TestClientInitialization:
    """测试客户端初始化功能"""

    def test_client_initialization_success(self, testnet_config):
        """测试客户端成功初始化"""
        # Act
        client = HyperliquidClient(testnet_config)

        # Assert
        assert client.testnet is True
        assert client.timeout == 30
        assert client.max_retries == 3
        assert client.base_url == "https://api.hyperliquid-testnet.xyz"
        assert client.address is not None
        assert len(client.address) == 42  # 以太坊地址长度
        assert client.address.startswith("0x")

    def test_client_initialization_missing_key(self):
        """测试缺少私钥时的错误"""
        # Arrange
        config = {
            'testnet': True,
            'timeout': 30
            # 故意不提供 private_key
        }

        # Act & Assert
        with pytest.raises(ValueError, match="未提供私钥"):
            HyperliquidClient(config)

    def test_testnet_url_configuration(self, testnet_config):
        """测试测试网URL配置正确"""
        # Act
        client = HyperliquidClient(testnet_config)

        # Assert
        assert client.base_url == "https://api.hyperliquid-testnet.xyz"
        assert client.testnet is True

    def test_mainnet_url_configuration(self, mainnet_config):
        """测试主网URL配置正确"""
        # Act
        client = HyperliquidClient(mainnet_config)

        # Assert
        assert client.base_url == "https://api.hyperliquid.xyz"
        assert client.testnet is False

    def test_wallet_address_generation(self, testnet_config):
        """测试钱包地址正确生成"""
        # Act
        client = HyperliquidClient(testnet_config)

        # Assert
        # 验证地址格式
        assert isinstance(client.address, str)
        assert len(client.address) == 42
        assert client.address.startswith("0x")

        # 验证地址是从私钥正确派生的
        expected_account = Account.from_key(testnet_config['private_key'])
        assert client.address == expected_account.address


# ==================== 测试类：API连接 ====================

class TestAPIConnection:
    """测试API连接功能"""

    def test_get_account_state_mock(self, testnet_config, mock_requests_post):
        """Mock测试账户状态查询"""
        # Arrange
        client = HyperliquidClient(testnet_config)

        # Mock API响应
        mock_requests_post.return_value.status_code = 200
        mock_requests_post.return_value.json.return_value = {
            'marginSummary': {
                'accountValue': '10000.0',
                'totalMarginUsed': '2000.0',
                'totalNtlPos': '5000.0',
                'totalRawUsd': '0.0'
            },
            'assetPositions': []
        }

        # Act
        with patch.object(client, '_request', return_value=mock_requests_post.return_value.json()):
            account_state = client.get_account_state()

        # Assert
        assert account_state is not None
        # 注意：实际断言需要根据get_account_state的返回格式调整

    def test_get_meta_mock(self, testnet_config, mock_requests_post):
        """Mock测试获取交易对元数据"""
        # Arrange
        client = HyperliquidClient(testnet_config)

        # Mock API响应
        mock_meta_response = {
            'universe': [
                {
                    'name': 'BTC',
                    'szDecimals': 5,
                    'maxLeverage': 50,
                    'onlyIsolated': False
                },
                {
                    'name': 'ETH',
                    'szDecimals': 4,
                    'maxLeverage': 50,
                    'onlyIsolated': False
                }
            ]
        }

        # Act - 调用私有方法 _get_meta
        with patch.object(client, '_request', return_value=mock_meta_response):
            meta = client._get_meta()

        # Assert
        assert meta is not None
        assert 'universe' in meta
        assert len(meta['universe']) == 2
        # 验证元数据缓存
        assert client._meta_cache is not None


# ==================== 测试类：订单操作 ====================

class TestOrderOperations:
    """测试订单操作功能"""

    def test_place_limit_order_mock(self, testnet_config, mock_requests_post):
        """Mock测试限价单下单"""
        # Arrange
        client = HyperliquidClient(testnet_config)

        # Mock API响应
        mock_order_response = {
            'status': 'ok',
            'response': {
                'type': 'order',
                'data': {
                    'statuses': [{'filled': {'totalSz': '0.1', 'avgPx': '50000.0'}}]
                }
            }
        }

        # Act - Mock _sign_action和_request避免签名问题
        with patch.object(client, '_sign_action', return_value={'signature': 'mock_sig'}):
            with patch.object(client, '_request', return_value=mock_order_response):
                result = client.place_limit_order(
                    symbol='BTC',
                    is_buy=True,
                    size=0.1,
                    price=50000.0,
                    reduce_only=False,
                    time_in_force=TimeInForce.GTC  # 使用枚举而非字符串
                )

        # Assert
        assert result is not None
        assert result.get('status') == 'ok'

    def test_place_market_order_mock(self, testnet_config, mock_requests_post):
        """Mock测试市价单下单"""
        # Arrange
        client = HyperliquidClient(testnet_config)

        # Mock API响应
        mock_order_response = {
            'status': 'ok',
            'response': {
                'type': 'order',
                'data': {
                    'statuses': [{'filled': {'totalSz': '0.1', 'avgPx': '50000.0'}}]
                }
            }
        }

        # Act - Mock所有依赖方法
        with patch.object(client, 'get_market_price', return_value=50000.0):
            with patch.object(client, '_sign_action', return_value={'signature': 'mock_sig'}):
                with patch.object(client, '_request', return_value=mock_order_response):
                    result = client.place_market_order(
                        symbol='BTC',
                        is_buy=True,
                        size=0.1,
                        slippage=0.05  # 使用slippage参数而非reduce_only
                    )

        # Assert
        assert result is not None
        assert result.get('status') == 'ok'

    def test_cancel_order_mock(self, testnet_config, mock_requests_post):
        """Mock测试取消订单"""
        # Arrange
        client = HyperliquidClient(testnet_config)

        # Mock API响应
        mock_cancel_response = {
            'status': 'ok',
            'response': {'type': 'cancel', 'data': {'statuses': ['success']}}
        }

        # Act - Mock _sign_action避免签名失败
        with patch.object(client, '_sign_action', return_value={'signature': 'mock_sig'}):
            with patch.object(client, '_request', return_value=mock_cancel_response):
                result = client.cancel_order(order_id='test_order_123', symbol='BTC')

        # Assert
        assert result is not None
        assert result.get('status') == 'ok'


# ==================== 测试类：错误处理 ====================

class TestErrorHandling:
    """测试错误处理功能"""

    def test_rate_limit_handling(self, testnet_config, mock_requests_post):
        """测试API限流处理"""
        # Arrange
        client = HyperliquidClient(testnet_config)

        # Act & Assert - 直接mock _request抛出RateLimitError
        with patch.object(client, '_request', side_effect=RateLimitError("速率限制")):
            with pytest.raises(RateLimitError, match="速率限制"):
                # 调用任何需要_request的方法都会触发错误
                client._get_meta()

    def test_insufficient_balance_error(self, testnet_config, mock_requests_post):
        """测试余额不足错误处理"""
        # Arrange
        client = HyperliquidClient(testnet_config)

        # Act & Assert - InsufficientBalanceError会被包装为HyperliquidAPIError
        with patch.object(client, '_sign_action', return_value={'signature': 'mock_sig'}):
            with patch.object(client, '_request', side_effect=InsufficientBalanceError("余额不足")):
                with pytest.raises(HyperliquidAPIError, match="下限价单失败"):
                    client.place_limit_order(
                        symbol='BTC',
                        is_buy=True,
                        size=100.0,  # 超大数量
                        price=50000.0,
                        time_in_force=TimeInForce.GTC
                    )

    def test_network_timeout_handling(self, testnet_config, mock_requests_post):
        """测试网络超时处理"""
        # Arrange
        client = HyperliquidClient(testnet_config)

        # Mock 网络超时
        import requests
        mock_requests_post.side_effect = requests.exceptions.Timeout()

        # Act & Assert
        with pytest.raises(Exception):  # 应该抛出超时异常
            with patch.object(client, '_request', side_effect=requests.exceptions.Timeout()):
                client.get_account_state()


# ==================== 集成测试标记 ====================

@pytest.mark.skipif(
    not os.getenv('HYPERLIQUID_TESTNET_PRIVATE_KEY'),
    reason="需要设置 HYPERLIQUID_TESTNET_PRIVATE_KEY 环境变量才能运行集成测试"
)
class TestRealConnection:
    """真实连接集成测试（需要有效的测试网配置）"""

    @pytest.fixture
    def real_client(self):
        """创建真实的测试网客户端"""
        config = {
            'private_key': os.getenv('HYPERLIQUID_TESTNET_PRIVATE_KEY'),
            'testnet': True,
            'timeout': 30,
            'max_retries': 3
        }
        return HyperliquidClient(config)

    def test_real_get_account_state(self, real_client):
        """真实测试：获取账户状态"""
        # Act
        account_state = real_client.get_account_state()

        # Assert
        assert account_state is not None
        print(f"账户权益: {account_state.equity}")
        print(f"已用保证金: {account_state.margin_used}")
        print(f"可用余额: {account_state.available_balance}")

    def test_real_get_market_data(self, real_client):
        """真实测试：获取市场数据"""
        # Act
        market_data = real_client.get_market_data('BTC')

        # Assert
        assert market_data is not None
        assert 'last_price' in market_data or 'markPx' in market_data
        print(f"BTC当前价格: {market_data}")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
