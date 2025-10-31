"""
数据采集器
实时数据、历史数据采集和WebSocket订阅
"""

import logging
import time
import asyncio
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import pandas as pd
import threading
import json


# ==================== 数据类 ====================

@dataclass
class OHLCV:
    """OHLCV数据（开高低收量）"""
    timestamp: int                  # 时间戳（毫秒）
    open: float                     # 开盘价
    high: float                     # 最高价
    low: float                      # 最低价
    close: float                    # 收盘价
    volume: float                   # 成交量

    # 可选字段
    quote_volume: Optional[float] = None    # 成交额
    trades: Optional[int] = None            # 交易次数

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'timestamp': self.timestamp,
            'datetime': datetime.fromtimestamp(self.timestamp / 1000).isoformat(),
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'volume': self.volume,
            'quote_volume': self.quote_volume,
            'trades': self.trades
        }


@dataclass
class Ticker:
    """行情数据"""
    symbol: str                     # 交易对
    timestamp: int                  # 时间戳
    last: float                     # 最新价
    bid: float                      # 买一价
    ask: float                      # 卖一价
    high_24h: float                 # 24h最高价
    low_24h: float                  # 24h最低价
    volume_24h: float               # 24h成交量
    quote_volume_24h: float         # 24h成交额
    change_24h: float               # 24h涨跌幅

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'symbol': self.symbol,
            'timestamp': self.timestamp,
            'datetime': datetime.fromtimestamp(self.timestamp / 1000).isoformat(),
            'last': self.last,
            'bid': self.bid,
            'ask': self.ask,
            'high_24h': self.high_24h,
            'low_24h': self.low_24h,
            'volume_24h': self.volume_24h,
            'quote_volume_24h': self.quote_volume_24h,
            'change_24h': self.change_24h
        }


@dataclass
class OrderBook:
    """订单簿"""
    symbol: str                     # 交易对
    timestamp: int                  # 时间戳
    bids: List[List[float]]         # 买单 [[price, size], ...]
    asks: List[List[float]]         # 卖单 [[price, size], ...]

    @property
    def best_bid(self) -> Optional[float]:
        """最佳买价"""
        return self.bids[0][0] if self.bids else None

    @property
    def best_ask(self) -> Optional[float]:
        """最佳卖价"""
        return self.asks[0][0] if self.asks else None

    @property
    def spread(self) -> Optional[float]:
        """买卖价差"""
        if self.best_bid and self.best_ask:
            return self.best_ask - self.best_bid
        return None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'symbol': self.symbol,
            'timestamp': self.timestamp,
            'datetime': datetime.fromtimestamp(self.timestamp / 1000).isoformat(),
            'bids': self.bids,
            'asks': self.asks,
            'best_bid': self.best_bid,
            'best_ask': self.best_ask,
            'spread': self.spread
        }


# ==================== 数据采集器 ====================

class DataCollector:
    """
    数据采集器
    支持实时数据、历史数据采集和WebSocket订阅
    """

    def __init__(self, exchange_client: Any, config: Dict[str, Any]):
        """
        初始化数据采集器

        Args:
            exchange_client: 交易所客户端
            config: 配置字典
                {
                    'cache_size': int,           # 缓存大小
                    'rate_limit': float,         # 请求速率限制（秒）
                    'retry_times': int,          # 重试次数
                    'websocket_reconnect': bool  # WebSocket自动重连
                }
        """
        self.exchange = exchange_client
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 配置参数
        self.cache_size = config.get('cache_size', 1000)
        self.rate_limit = config.get('rate_limit', 0.1)
        self.retry_times = config.get('retry_times', 3)
        self.websocket_reconnect = config.get('websocket_reconnect', True)

        # 数据缓存
        self.ticker_cache: Dict[str, Ticker] = {}
        self.ohlcv_cache: Dict[str, List[OHLCV]] = {}
        self.orderbook_cache: Dict[str, OrderBook] = {}

        # WebSocket管理
        self.ws_connections: Dict[str, Any] = {}
        self.ws_callbacks: Dict[str, List[Callable]] = {}
        self.ws_running = False

        # 速率限制
        self.last_request_time = 0
        self._lock = threading.Lock()

        self.logger.info("数据采集器初始化完成")

    def collect_realtime_data(
        self,
        symbol: str,
        include_ticker: bool = True,
        include_orderbook: bool = False,
        orderbook_depth: int = 10
    ) -> Dict[str, Any]:
        """
        采集实时数据

        Args:
            symbol: 交易对
            include_ticker: 是否包含行情
            include_orderbook: 是否包含订单簿
            orderbook_depth: 订单簿深度

        Returns:
            实时数据字典
        """
        try:
            self.logger.info(f"采集实时数据: {symbol}")
            result = {}

            # 速率限制
            self._apply_rate_limit()

            # 采集行情数据
            if include_ticker:
                ticker = self._fetch_ticker(symbol)
                if ticker:
                    result['ticker'] = ticker.to_dict()
                    self.ticker_cache[symbol] = ticker

            # 采集订单簿
            if include_orderbook:
                orderbook = self._fetch_orderbook(symbol, orderbook_depth)
                if orderbook:
                    result['orderbook'] = orderbook.to_dict()
                    self.orderbook_cache[symbol] = orderbook

            return result

        except Exception as e:
            self.logger.error(f"采集实时数据失败 {symbol}: {e}", exc_info=True)
            return {}

    def collect_historical_data(
        self,
        symbol: str,
        timeframe: str = '1h',
        limit: int = 500,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> pd.DataFrame:
        """
        采集历史数据（K线）

        Args:
            symbol: 交易对
            timeframe: 时间周期 (1m, 5m, 15m, 1h, 4h, 1d, etc.)
            limit: 数量限制
            start_time: 开始时间
            end_time: 结束时间

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
        """
        try:
            self.logger.info(
                f"采集历史数据: {symbol} {timeframe} "
                f"limit={limit} start={start_time} end={end_time}"
            )

            # 速率限制
            self._apply_rate_limit()

            # 转换时间为毫秒时间戳
            start_ms = int(start_time.timestamp() * 1000) if start_time else None
            end_ms = int(end_time.timestamp() * 1000) if end_time else None

            # 从交易所获取K线数据
            ohlcv_list = self._fetch_ohlcv(
                symbol=symbol,
                timeframe=timeframe,
                limit=limit,
                start_time=start_ms,
                end_time=end_ms
            )

            if not ohlcv_list:
                self.logger.warning(f"未获取到数据: {symbol}")
                return pd.DataFrame()

            # 转换为DataFrame
            df = self._ohlcv_list_to_dataframe(ohlcv_list)

            # 缓存数据
            cache_key = f"{symbol}_{timeframe}"
            self.ohlcv_cache[cache_key] = ohlcv_list[-self.cache_size:]

            self.logger.info(f"采集成功: {len(df)} 条数据")
            return df

        except Exception as e:
            self.logger.error(f"采集历史数据失败 {symbol}: {e}", exc_info=True)
            return pd.DataFrame()

    def subscribe_websocket(
        self,
        symbol: str,
        channels: List[str],
        callback: Callable[[Dict[str, Any]], None]
    ) -> bool:
        """
        订阅WebSocket数据流

        Args:
            symbol: 交易对
            channels: 订阅频道列表 ['ticker', 'trades', 'orderbook', 'kline']
            callback: 数据回调函数

        Returns:
            是否成功订阅
        """
        try:
            self.logger.info(f"订阅WebSocket: {symbol} channels={channels}")

            # 保存回调函数
            ws_key = f"{symbol}_{'+'.join(channels)}"
            if ws_key not in self.ws_callbacks:
                self.ws_callbacks[ws_key] = []
            self.ws_callbacks[ws_key].append(callback)

            # 如果已有连接，直接返回
            if ws_key in self.ws_connections:
                self.logger.info(f"WebSocket已连接: {ws_key}")
                return True

            # 创建WebSocket连接
            success = self._create_websocket_connection(symbol, channels, ws_key)

            return success

        except Exception as e:
            self.logger.error(f"订阅WebSocket失败 {symbol}: {e}", exc_info=True)
            return False

    def unsubscribe_websocket(self, symbol: str, channels: List[str]) -> bool:
        """
        取消订阅WebSocket

        Args:
            symbol: 交易对
            channels: 频道列表

        Returns:
            是否成功取消
        """
        try:
            ws_key = f"{symbol}_{'+'.join(channels)}"

            if ws_key in self.ws_connections:
                # 关闭连接
                self._close_websocket_connection(ws_key)

                # 清理回调
                self.ws_callbacks.pop(ws_key, None)

                self.logger.info(f"取消订阅成功: {ws_key}")
                return True
            else:
                self.logger.warning(f"WebSocket连接不存在: {ws_key}")
                return False

        except Exception as e:
            self.logger.error(f"取消订阅失败: {e}", exc_info=True)
            return False

    def get_cached_ticker(self, symbol: str) -> Optional[Ticker]:
        """获取缓存的行情数据"""
        return self.ticker_cache.get(symbol)

    def get_cached_orderbook(self, symbol: str) -> Optional[OrderBook]:
        """获取缓存的订单簿"""
        return self.orderbook_cache.get(symbol)

    def get_cached_ohlcv(
        self,
        symbol: str,
        timeframe: str = '1h'
    ) -> List[OHLCV]:
        """获取缓存的K线数据"""
        cache_key = f"{symbol}_{timeframe}"
        return self.ohlcv_cache.get(cache_key, [])

    def clear_cache(self, symbol: Optional[str] = None) -> None:
        """
        清空缓存

        Args:
            symbol: 交易对（None则清空全部）
        """
        if symbol:
            # 清空指定交易对
            self.ticker_cache.pop(symbol, None)
            self.orderbook_cache.pop(symbol, None)

            # 清空K线缓存
            keys_to_remove = [k for k in self.ohlcv_cache.keys() if k.startswith(symbol)]
            for key in keys_to_remove:
                self.ohlcv_cache.pop(key, None)

            self.logger.info(f"清空缓存: {symbol}")
        else:
            # 清空全部
            self.ticker_cache.clear()
            self.orderbook_cache.clear()
            self.ohlcv_cache.clear()

            self.logger.info("清空所有缓存")

    def get_multiple_symbols_data(
        self,
        symbols: List[str],
        timeframe: str = '1h',
        limit: int = 100
    ) -> Dict[str, pd.DataFrame]:
        """
        批量采集多个交易对的历史数据

        Args:
            symbols: 交易对列表
            timeframe: 时间周期
            limit: 数量限制

        Returns:
            {symbol: DataFrame} 字典
        """
        result = {}

        for symbol in symbols:
            try:
                df = self.collect_historical_data(symbol, timeframe, limit)
                if not df.empty:
                    result[symbol] = df

                # 速率限制
                time.sleep(self.rate_limit)

            except Exception as e:
                self.logger.error(f"采集失败 {symbol}: {e}")
                continue

        self.logger.info(f"批量采集完成: {len(result)}/{len(symbols)} 成功")
        return result

    # ==================== 私有方法 ====================

    def _apply_rate_limit(self) -> None:
        """应用速率限制"""
        with self._lock:
            current_time = time.time()
            time_diff = current_time - self.last_request_time

            if time_diff < self.rate_limit:
                sleep_time = self.rate_limit - time_diff
                time.sleep(sleep_time)

            self.last_request_time = time.time()

    def _fetch_ticker(self, symbol: str) -> Optional[Ticker]:
        """获取行情数据"""
        try:
            ticker_data = self.exchange.get_ticker(symbol)

            if not ticker_data:
                return None

            return Ticker(
                symbol=symbol,
                timestamp=int(time.time() * 1000),
                last=ticker_data.get('last', 0),
                bid=ticker_data.get('bid', 0),
                ask=ticker_data.get('ask', 0),
                high_24h=ticker_data.get('high_24h', 0),
                low_24h=ticker_data.get('low_24h', 0),
                volume_24h=ticker_data.get('volume_24h', 0),
                quote_volume_24h=ticker_data.get('quote_volume_24h', 0),
                change_24h=ticker_data.get('change_24h', 0)
            )

        except Exception as e:
            self.logger.error(f"获取行情失败 {symbol}: {e}")
            return None

    def _fetch_orderbook(
        self,
        symbol: str,
        depth: int = 10
    ) -> Optional[OrderBook]:
        """获取订单簿"""
        try:
            orderbook_data = self.exchange.get_orderbook(symbol, depth)

            if not orderbook_data:
                return None

            return OrderBook(
                symbol=symbol,
                timestamp=int(time.time() * 1000),
                bids=orderbook_data.get('bids', []),
                asks=orderbook_data.get('asks', [])
            )

        except Exception as e:
            self.logger.error(f"获取订单簿失败 {symbol}: {e}")
            return None

    def _fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None
    ) -> List[OHLCV]:
        """获取K线数据"""
        try:
            # 调用交易所API
            klines = self.exchange.get_klines(
                symbol=symbol,
                interval=timeframe,
                limit=limit,
                start_time=start_time,
                end_time=end_time
            )

            if not klines:
                return []

            # 转换为OHLCV对象
            ohlcv_list = []
            for kline in klines:
                ohlcv = OHLCV(
                    timestamp=kline[0],      # 时间戳
                    open=float(kline[1]),    # 开盘价
                    high=float(kline[2]),    # 最高价
                    low=float(kline[3]),     # 最低价
                    close=float(kline[4]),   # 收盘价
                    volume=float(kline[5]),  # 成交量
                    quote_volume=float(kline[6]) if len(kline) > 6 else None,
                    trades=int(float(kline[7])) if len(kline) > 7 else None  # 修复：先转float再转int
                )
                ohlcv_list.append(ohlcv)

            return ohlcv_list

        except Exception as e:
            self.logger.error(f"获取K线失败 {symbol}: {e}")
            return []

    def _ohlcv_list_to_dataframe(self, ohlcv_list: List[OHLCV]) -> pd.DataFrame:
        """
        将OHLCV列表转换为DataFrame

        Args:
            ohlcv_list: OHLCV对象列表

        Returns:
            DataFrame
        """
        data = {
            'timestamp': [o.timestamp for o in ohlcv_list],
            'datetime': [datetime.fromtimestamp(o.timestamp / 1000) for o in ohlcv_list],
            'open': [o.open for o in ohlcv_list],
            'high': [o.high for o in ohlcv_list],
            'low': [o.low for o in ohlcv_list],
            'close': [o.close for o in ohlcv_list],
            'volume': [o.volume for o in ohlcv_list]
        }

        df = pd.DataFrame(data)
        df.set_index('datetime', inplace=True)

        return df

    def _create_websocket_connection(
        self,
        symbol: str,
        channels: List[str],
        ws_key: str
    ) -> bool:
        """
        创建WebSocket连接

        注意：这是简化实现，实际需要根据具体交易所的WebSocket API实现
        """
        try:
            self.logger.info(f"创建WebSocket连接: {ws_key}")

            # 这里是模拟实现
            # 实际需要使用websockets库或交易所SDK

            ws_conn = {
                'symbol': symbol,
                'channels': channels,
                'connected': True,
                'created_at': datetime.utcnow()
            }

            self.ws_connections[ws_key] = ws_conn

            # 启动数据接收线程
            thread = threading.Thread(
                target=self._websocket_receive_loop,
                args=(ws_key,),
                daemon=True
            )
            thread.start()

            self.logger.info(f"WebSocket连接成功: {ws_key}")
            return True

        except Exception as e:
            self.logger.error(f"创建WebSocket连接失败: {e}", exc_info=True)
            return False

    def _websocket_receive_loop(self, ws_key: str) -> None:
        """WebSocket数据接收循环"""
        self.logger.info(f"WebSocket接收循环启动: {ws_key}")

        while ws_key in self.ws_connections:
            try:
                # 这里是模拟实现
                # 实际需要从WebSocket接收数据

                # 模拟接收数据
                time.sleep(1)

                # 获取连接信息
                conn = self.ws_connections.get(ws_key)
                if not conn:
                    break

                # 模拟数据
                mock_data = {
                    'type': 'ticker',
                    'symbol': conn['symbol'],
                    'data': {
                        'last': 50000,
                        'volume': 100
                    },
                    'timestamp': int(time.time() * 1000)
                }

                # 调用回调函数
                callbacks = self.ws_callbacks.get(ws_key, [])
                for callback in callbacks:
                    try:
                        callback(mock_data)
                    except Exception as e:
                        self.logger.error(f"WebSocket回调异常: {e}")

            except Exception as e:
                self.logger.error(f"WebSocket接收异常: {e}")

                # 自动重连
                if self.websocket_reconnect:
                    self.logger.info(f"尝试重连: {ws_key}")
                    time.sleep(5)
                    continue
                else:
                    break

        self.logger.info(f"WebSocket接收循环结束: {ws_key}")

    def _close_websocket_connection(self, ws_key: str) -> None:
        """关闭WebSocket连接"""
        try:
            if ws_key in self.ws_connections:
                # 移除连接
                self.ws_connections.pop(ws_key)

                self.logger.info(f"WebSocket连接已关闭: {ws_key}")

        except Exception as e:
            self.logger.error(f"关闭WebSocket连接失败: {e}")


# ==================== 工具函数 ====================

def resample_ohlcv(
    df: pd.DataFrame,
    target_timeframe: str
) -> pd.DataFrame:
    """
    重采样OHLCV数据到不同时间周期

    Args:
        df: 原始DataFrame (需要有datetime索引和OHLCV列)
        target_timeframe: 目标时间周期 ('5T', '15T', '1H', '4H', '1D')

    Returns:
        重采样后的DataFrame
    """
    try:
        resampled = df.resample(target_timeframe).agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        })

        # 移除NaN行
        resampled = resampled.dropna()

        return resampled

    except Exception as e:
        logging.error(f"重采样失败: {e}")
        return pd.DataFrame()


def merge_multiple_timeframes(
    data_dict: Dict[str, pd.DataFrame],
    base_timeframe: str = '1h'
) -> pd.DataFrame:
    """
    合并多个时间周期的数据

    Args:
        data_dict: {symbol: DataFrame} 字典
        base_timeframe: 基准时间周期

    Returns:
        合并后的DataFrame
    """
    try:
        if not data_dict:
            return pd.DataFrame()

        # 以第一个为基准
        base_symbol = list(data_dict.keys())[0]
        result = data_dict[base_symbol].copy()
        result.columns = [f"{base_symbol}_{col}" for col in result.columns]

        # 合并其他交易对
        for symbol, df in list(data_dict.items())[1:]:
            df_renamed = df.copy()
            df_renamed.columns = [f"{symbol}_{col}" for col in df.columns]

            result = result.join(df_renamed, how='outer')

        return result

    except Exception as e:
        logging.error(f"合并数据失败: {e}")
        return pd.DataFrame()
