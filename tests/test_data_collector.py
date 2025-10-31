"""
DataCollector单元测试
测试数据采集器的所有功能
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime, timedelta
import pandas as pd

from data.collector import (
    DataCollector, OHLCV, Ticker, OrderBook
)


# ==================== Fixtures ====================

@pytest.fixture
def mock_exchange():
    """Mock交易所客户端"""
    exchange = Mock()
    exchange.get_ticker.return_value = {
        'symbol': 'BTC',
        'last': 50000.0,
        'bid': 49990.0,
        'ask': 50010.0,
        'high_24h': 51000.0,
        'low_24h': 49000.0,
        'volume_24h': 1000.0,
        'quote_volume_24h': 50000000.0,
        'change_24h': 2.5
    }
    return exchange


@pytest.fixture
def collector_config():
    """采集器配置"""
    return {
        'cache_size': 100,
        'rate_limit': 0.01,  # 很短的限流时间用于测试
        'retry_times': 3,
        'websocket_reconnect': True
    }


@pytest.fixture
def data_collector(mock_exchange, collector_config):
    """创建DataCollector实例"""
    return DataCollector(mock_exchange, collector_config)


@pytest.fixture
def sample_ohlcv_data():
    """示例OHLCV数据"""
    return [
        OHLCV(
            timestamp=1609459200000,  # 2021-01-01 00:00:00
            open=29000.0,
            high=29500.0,
            low=28500.0,
            close=29200.0,
            volume=100.0
        ),
        OHLCV(
            timestamp=1609462800000,  # 2021-01-01 01:00:00
            open=29200.0,
            high=29800.0,
            low=29000.0,
            close=29500.0,
            volume=150.0
        )
    ]


# ==================== 测试类：初始化和配置 ====================

class TestInitialization:
    """测试初始化和配置"""

    def test_initialization_success(self, mock_exchange, collector_config):
        """测试成功初始化"""
        # Act
        collector = DataCollector(mock_exchange, collector_config)

        # Assert
        assert collector.exchange == mock_exchange
        assert collector.cache_size == 100
        assert collector.rate_limit == 0.01
        assert collector.retry_times == 3
        assert collector.websocket_reconnect is True
        assert isinstance(collector.ticker_cache, dict)
        assert isinstance(collector.ohlcv_cache, dict)
        assert isinstance(collector.orderbook_cache, dict)

    def test_initialization_default_config(self, mock_exchange):
        """测试使用默认配置初始化"""
        # Act
        collector = DataCollector(mock_exchange, {})

        # Assert
        assert collector.cache_size == 1000
        assert collector.rate_limit == 0.1
        assert collector.retry_times == 3
        assert collector.websocket_reconnect is True

    def test_initialization_custom_cache_size(self, mock_exchange):
        """测试自定义缓存大小"""
        # Arrange
        config = {'cache_size': 500}

        # Act
        collector = DataCollector(mock_exchange, config)

        # Assert
        assert collector.cache_size == 500


# ==================== 测试类：实时数据采集 ====================

class TestRealtimeData:
    """测试实时数据采集"""

    def test_collect_ticker_data(self, data_collector, mock_exchange):
        """测试采集行情数据"""
        # Act
        result = data_collector.collect_realtime_data(
            symbol='BTC',
            include_ticker=True,
            include_orderbook=False
        )

        # Assert
        assert 'ticker' in result
        assert result['ticker']['last'] == 50000.0
        assert result['ticker']['bid'] == 49990.0
        assert result['ticker']['ask'] == 50010.0

        # 验证缓存已更新
        assert 'BTC' in data_collector.ticker_cache

    def test_collect_orderbook_data(self, data_collector, mock_exchange):
        """测试采集订单簿数据"""
        # Arrange
        mock_exchange.get_orderbook.return_value = {
            'bids': [[50000.0, 0.5], [49990.0, 1.0]],
            'asks': [[50010.0, 0.5], [50020.0, 1.0]]
        }

        # Act
        with patch.object(data_collector, '_fetch_orderbook') as mock_fetch:
            mock_fetch.return_value = OrderBook(
                symbol='BTC',
                timestamp=int(datetime.now().timestamp() * 1000),
                bids=[[50000.0, 0.5], [49990.0, 1.0]],
                asks=[[50010.0, 0.5], [50020.0, 1.0]]
            )

            result = data_collector.collect_realtime_data(
                symbol='BTC',
                include_ticker=False,
                include_orderbook=True,
                orderbook_depth=10
            )

        # Assert
        assert 'orderbook' in result
        mock_fetch.assert_called_once_with('BTC', 10)

    def test_collect_both_ticker_and_orderbook(self, data_collector, mock_exchange):
        """测试同时采集行情和订单簿"""
        # Arrange
        mock_exchange.get_orderbook.return_value = {
            'bids': [[50000.0, 0.5]],
            'asks': [[50010.0, 0.5]]
        }

        with patch.object(data_collector, '_fetch_ticker') as mock_ticker:
            with patch.object(data_collector, '_fetch_orderbook') as mock_orderbook:
                mock_ticker.return_value = Ticker(
                    symbol='BTC',
                    timestamp=int(datetime.now().timestamp() * 1000),
                    last=50000.0,
                    bid=49990.0,
                    ask=50010.0,
                    high_24h=51000.0,
                    low_24h=49000.0,
                    volume_24h=1000.0,
                    quote_volume_24h=50000000.0,
                    change_24h=2.5
                )
                mock_orderbook.return_value = OrderBook(
                    symbol='BTC',
                    timestamp=int(datetime.now().timestamp() * 1000),
                    bids=[[50000.0, 0.5]],
                    asks=[[50010.0, 0.5]]
                )

                # Act
                result = data_collector.collect_realtime_data(
                    symbol='BTC',
                    include_ticker=True,
                    include_orderbook=True
                )

        # Assert
        assert 'ticker' in result
        assert 'orderbook' in result

    def test_collect_realtime_data_exception(self, data_collector, mock_exchange):
        """测试采集实时数据异常处理"""
        # Arrange
        mock_exchange.get_ticker.side_effect = Exception("网络错误")

        # Act
        result = data_collector.collect_realtime_data(symbol='BTC')

        # Assert
        assert result == {}  # 应返回空字典


# ==================== 测试类：历史数据采集 ====================

class TestHistoricalData:
    """测试历史数据采集"""

    def test_collect_historical_data_success(self, data_collector, sample_ohlcv_data):
        """测试成功采集历史数据"""
        # Arrange
        with patch.object(data_collector, '_fetch_ohlcv', return_value=sample_ohlcv_data):
            # Act
            df = data_collector.collect_historical_data(
                symbol='BTC',
                timeframe='1h',
                limit=100
            )

        # Assert
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert 'open' in df.columns
        assert 'high' in df.columns
        assert 'low' in df.columns
        assert 'close' in df.columns
        assert 'volume' in df.columns

    def test_collect_historical_data_with_time_range(self, data_collector, sample_ohlcv_data):
        """测试指定时间范围采集"""
        # Arrange
        start_time = datetime(2021, 1, 1)
        end_time = datetime(2021, 1, 2)

        with patch.object(data_collector, '_fetch_ohlcv', return_value=sample_ohlcv_data):
            # Act
            df = data_collector.collect_historical_data(
                symbol='BTC',
                timeframe='1h',
                limit=100,
                start_time=start_time,
                end_time=end_time
            )

        # Assert
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2

    def test_collect_historical_data_empty_result(self, data_collector):
        """测试采集历史数据返回空结果"""
        # Arrange
        with patch.object(data_collector, '_fetch_ohlcv', return_value=[]):
            # Act
            df = data_collector.collect_historical_data(
                symbol='BTC',
                timeframe='1h',
                limit=100
            )

        # Assert
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 0

    def test_collect_historical_data_caching(self, data_collector, sample_ohlcv_data):
        """测试历史数据缓存功能"""
        # Arrange
        with patch.object(data_collector, '_fetch_ohlcv', return_value=sample_ohlcv_data):
            # Act
            df = data_collector.collect_historical_data(
                symbol='BTC',
                timeframe='1h',
                limit=100
            )

        # Assert
        cache_key = "BTC_1h"
        assert cache_key in data_collector.ohlcv_cache
        assert len(data_collector.ohlcv_cache[cache_key]) == 2


# ==================== 测试类：缓存管理 ====================

class TestCacheManagement:
    """测试缓存管理"""

    def test_ticker_cache_update(self, data_collector):
        """测试行情缓存更新"""
        # Arrange
        ticker = Ticker(
            symbol='BTC',
            timestamp=int(datetime.now().timestamp() * 1000),
            last=50000.0,
            bid=49990.0,
            ask=50010.0,
            high_24h=51000.0,
            low_24h=49000.0,
            volume_24h=1000.0,
            quote_volume_24h=50000000.0,
            change_24h=2.5
        )

        with patch.object(data_collector, '_fetch_ticker', return_value=ticker):
            # Act
            data_collector.collect_realtime_data(symbol='BTC', include_ticker=True)

        # Assert
        assert 'BTC' in data_collector.ticker_cache
        assert data_collector.ticker_cache['BTC'].last == 50000.0

    def test_ohlcv_cache_size_limit(self, data_collector):
        """测试OHLCV缓存大小限制"""
        # Arrange - 创建超过缓存大小的数据
        large_data = [
            OHLCV(timestamp=i*1000, open=100.0, high=110.0, low=90.0, close=105.0, volume=100.0)
            for i in range(200)  # 超过cache_size=100
        ]

        with patch.object(data_collector, '_fetch_ohlcv', return_value=large_data):
            # Act
            data_collector.collect_historical_data(symbol='BTC', timeframe='1h', limit=200)

        # Assert
        cache_key = "BTC_1h"
        assert cache_key in data_collector.ohlcv_cache
        assert len(data_collector.ohlcv_cache[cache_key]) == 100  # 应被限制为cache_size

    def test_cache_get_method(self, data_collector):
        """测试获取缓存数据"""
        # Arrange
        ticker = Ticker(
            symbol='ETH',
            timestamp=int(datetime.now().timestamp() * 1000),
            last=3000.0,
            bid=2990.0,
            ask=3010.0,
            high_24h=3100.0,
            low_24h=2900.0,
            volume_24h=500.0,
            quote_volume_24h=1500000.0,
            change_24h=1.5
        )
        data_collector.ticker_cache['ETH'] = ticker

        # Act
        cached_ticker = data_collector.ticker_cache.get('ETH')

        # Assert
        assert cached_ticker is not None
        assert cached_ticker.symbol == 'ETH'
        assert cached_ticker.last == 3000.0


# ==================== 测试类：速率限制 ====================

class TestRateLimiting:
    """测试速率限制"""

    def test_rate_limit_applied(self, data_collector):
        """测试速率限制被应用"""
        # Arrange
        with patch.object(data_collector, '_fetch_ticker') as mock_fetch:
            mock_fetch.return_value = None

            # Act - 连续两次请求
            import time
            start_time = time.time()
            data_collector.collect_realtime_data(symbol='BTC')
            data_collector.collect_realtime_data(symbol='BTC')
            elapsed_time = time.time() - start_time

        # Assert - 第二次请求应该被延迟
        assert elapsed_time >= data_collector.rate_limit

    def test_rate_limit_lock(self, data_collector):
        """测试速率限制的线程锁"""
        # Assert
        assert data_collector._lock is not None
        assert hasattr(data_collector._lock, 'acquire')
        assert hasattr(data_collector._lock, 'release')


# ==================== 测试类：数据转换 ====================

class TestDataConversion:
    """测试数据转换"""

    def test_ohlcv_to_dict(self):
        """测试OHLCV转换为字典"""
        # Arrange
        ohlcv = OHLCV(
            timestamp=1609459200000,
            open=29000.0,
            high=29500.0,
            low=28500.0,
            close=29200.0,
            volume=100.0,
            quote_volume=2920000.0,
            trades=500
        )

        # Act
        result = ohlcv.to_dict()

        # Assert
        assert result['timestamp'] == 1609459200000
        assert result['open'] == 29000.0
        assert result['high'] == 29500.0
        assert result['low'] == 28500.0
        assert result['close'] == 29200.0
        assert result['volume'] == 100.0
        assert result['quote_volume'] == 2920000.0
        assert result['trades'] == 500
        assert 'datetime' in result

    def test_ticker_to_dict(self):
        """测试Ticker转换为字典"""
        # Arrange
        ticker = Ticker(
            symbol='BTC',
            timestamp=int(datetime.now().timestamp() * 1000),
            last=50000.0,
            bid=49990.0,
            ask=50010.0,
            high_24h=51000.0,
            low_24h=49000.0,
            volume_24h=1000.0,
            quote_volume_24h=50000000.0,
            change_24h=2.5
        )

        # Act
        result = ticker.to_dict()

        # Assert
        assert result['symbol'] == 'BTC'
        assert result['last'] == 50000.0
        assert result['bid'] == 49990.0
        assert result['ask'] == 50010.0
        assert 'datetime' in result

    def test_orderbook_properties(self):
        """测试OrderBook属性"""
        # Arrange
        orderbook = OrderBook(
            symbol='BTC',
            timestamp=int(datetime.now().timestamp() * 1000),
            bids=[[50000.0, 0.5], [49990.0, 1.0]],
            asks=[[50010.0, 0.5], [50020.0, 1.0]]
        )

        # Assert
        assert orderbook.best_bid == 50000.0
        assert orderbook.best_ask == 50010.0
        assert orderbook.spread == 10.0  # 50010 - 50000


# ==================== 测试类：WebSocket ====================

class TestWebSocket:
    """测试WebSocket功能"""

    def test_websocket_initialization(self, data_collector):
        """测试WebSocket初始化状态"""
        # Assert
        assert isinstance(data_collector.ws_connections, dict)
        assert isinstance(data_collector.ws_callbacks, dict)
        assert data_collector.ws_running is False

    def test_websocket_reconnect_config(self, mock_exchange):
        """测试WebSocket重连配置"""
        # Arrange
        config = {'websocket_reconnect': False}

        # Act
        collector = DataCollector(mock_exchange, config)

        # Assert
        assert collector.websocket_reconnect is False


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
