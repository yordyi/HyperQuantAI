"""
Hyperliquid 交易接口实现
基于官方 Python SDK 封装，提供统一的交易接口
"""

import logging
import time
from decimal import Decimal
from typing import Dict, List, Optional, Tuple, Union, Any
from dataclasses import dataclass
from enum import Enum

import requests
from eth_account import Account
from eth_account.signers.local import LocalAccount

# 导入签名工具
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))
from utils.hyperliquid_signing import (
    sign_order_action,
    order_request_to_dict,
    order_type_to_wire,
    cancel_request_to_dict,
    leverage_request_to_dict
)


# ==================== 常量定义 ====================

MAINNET_API_URL = "https://api.hyperliquid.xyz"
TESTNET_API_URL = "https://api.hyperliquid-testnet.xyz"

INFO_ENDPOINT = "/info"
EXCHANGE_ENDPOINT = "/exchange"


# ==================== 枚举类型 ====================

class OrderType(Enum):
    """订单类型"""
    LIMIT = "limit"
    MARKET = "market"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"


class OrderSide(Enum):
    """订单方向"""
    BUY = "buy"
    SELL = "sell"


class TimeInForce(Enum):
    """订单有效期"""
    GTC = "Gtc"  # Good Till Cancel
    IOC = "Ioc"  # Immediate Or Cancel
    ALO = "Alo"  # Add Liquidity Only


# ==================== 数据类 ====================

@dataclass
class OrderRequest:
    """订单请求"""
    symbol: str
    is_buy: bool
    size: float
    price: Optional[float] = None
    reduce_only: bool = False
    order_type: OrderType = OrderType.LIMIT
    time_in_force: TimeInForce = TimeInForce.GTC
    client_order_id: Optional[str] = None


@dataclass
class Position:
    """持仓信息"""
    symbol: str
    size: float
    entry_price: float
    leverage: int
    unrealized_pnl: float
    margin_used: float
    liquidation_price: Optional[float] = None


@dataclass
class AccountState:
    """账户状态"""
    equity: float
    margin_used: float
    available_balance: float
    unrealized_pnl: float
    positions: List[Position]


# ==================== 异常类 ====================

class HyperliquidAPIError(Exception):
    """Hyperliquid API 错误基类"""
    pass


class InsufficientBalanceError(HyperliquidAPIError):
    """余额不足"""
    pass


class InvalidOrderError(HyperliquidAPIError):
    """无效订单"""
    pass


class RateLimitError(HyperliquidAPIError):
    """速率限制"""
    pass


# ==================== 安全检查类 ====================

class SafetyChecker:
    """
    安全检查类
    在下单前进行风险检查
    """

    def __init__(
        self,
        max_position_size: float = 1000.0,
        max_leverage: int = 20,
        min_order_size: float = 0.001,
        max_order_value: float = 100000.0
    ):
        """
        初始化安全检查器

        Args:
            max_position_size: 最大持仓规模
            max_leverage: 最大杠杆倍数
            min_order_size: 最小下单数量
            max_order_value: 最大订单价值
        """
        self.max_position_size = max_position_size
        self.max_leverage = max_leverage
        self.min_order_size = min_order_size
        self.max_order_value = max_order_value
        self.logger = logging.getLogger(__name__)

    def check_order(
        self,
        account_state: AccountState,
        symbol: str,
        size: float,
        price: Optional[float] = None,
        leverage: int = 1
    ) -> Tuple[bool, Optional[str]]:
        """
        检查订单是否安全

        Args:
            account_state: 账户状态
            symbol: 交易对
            size: 订单数量
            price: 订单价格（市价单为None）
            leverage: 杠杆倍数

        Returns:
            (是否通过, 错误信息)
        """
        # 1. 检查订单数量
        if size < self.min_order_size:
            return False, f"订单数量 {size} 小于最小值 {self.min_order_size}"

        # 2. 检查杠杆倍数
        if leverage > self.max_leverage:
            return False, f"杠杆倍数 {leverage} 超过最大值 {self.max_leverage}"

        # 3. 检查订单价值
        if price is not None:
            order_value = size * price
            if order_value > self.max_order_value:
                return False, f"订单价值 {order_value} 超过最大值 {self.max_order_value}"

            # 4. 检查账户余额
            required_margin = order_value / leverage
            if required_margin > account_state.available_balance:
                return False, f"保证金不足: 需要 {required_margin}, 可用 {account_state.available_balance}"

        # 5. 检查持仓规模
        current_position_size = 0.0
        for pos in account_state.positions:
            if pos.symbol == symbol:
                current_position_size = abs(pos.size)
                break

        total_position_size = current_position_size + size
        if total_position_size > self.max_position_size:
            return False, f"持仓规模 {total_position_size} 超过最大值 {self.max_position_size}"

        self.logger.info(f"订单安全检查通过: {symbol} {size}@{price}")
        return True, None


# ==================== Hyperliquid 客户端 ====================

class HyperliquidClient:
    """
    Hyperliquid 交易客户端
    封装官方 SDK，提供统一的交易接口
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化客户端

        Args:
            config: 配置字典
                {
                    'private_key': str,  # 私钥
                    'testnet': bool,     # 是否使用测试网
                    'timeout': int,      # 请求超时时间（秒）
                    'max_retries': int,  # 最大重试次数
                }
        """
        self.config = config
        self.testnet = config.get('testnet', True)
        self.timeout = config.get('timeout', 30)
        self.max_retries = config.get('max_retries', 3)

        # 设置 API URL
        self.base_url = TESTNET_API_URL if self.testnet else MAINNET_API_URL

        # 初始化账户
        private_key = config.get('private_key')
        if not private_key:
            raise ValueError("未提供私钥")

        self.wallet: LocalAccount = Account.from_key(private_key)
        self.address = self.wallet.address

        # 日志
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"初始化 Hyperliquid 客户端 - 地址: {self.address}, 测试网: {self.testnet}")

        # 初始化元数据缓存
        self._meta_cache: Optional[Dict] = None
        self._meta_cache_time: float = 0
        self._meta_cache_ttl: int = 300  # 5分钟

    # ==================== 辅助方法 ====================

    def _request(
        self,
        endpoint: str,
        payload: Dict,
        retries: int = 0
    ) -> Dict:
        """
        发送 HTTP 请求

        Args:
            endpoint: API 端点
            payload: 请求负载
            retries: 当前重试次数

        Returns:
            响应数据

        Raises:
            HyperliquidAPIError: API 错误
        """
        url = f"{self.base_url}{endpoint}"

        try:
            response = requests.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=self.timeout
            )

            response.raise_for_status()
            data = response.json()

            # 检查响应状态
            if isinstance(data, dict) and data.get('status') == 'error':
                error_msg = data.get('response', 'Unknown error')
                raise HyperliquidAPIError(f"API 错误: {error_msg}")

            return data

        except requests.exceptions.Timeout as e:
            self.logger.warning(f"请求超时: {e}")
            if retries < self.max_retries:
                time.sleep(2 ** retries)  # 指数退避
                return self._request(endpoint, payload, retries + 1)
            raise HyperliquidAPIError(f"请求超时，已重试 {retries} 次")

        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 429:  # Rate limit
                self.logger.warning("遇到速率限制")
                if retries < self.max_retries:
                    time.sleep(5 * (retries + 1))
                    return self._request(endpoint, payload, retries + 1)
                raise RateLimitError("超过速率限制")

            raise HyperliquidAPIError(f"HTTP 错误: {e}")

        except Exception as e:
            self.logger.error(f"请求失败: {e}")
            raise HyperliquidAPIError(f"请求失败: {e}")

    def _get_meta(self) -> Dict:
        """
        获取市场元数据（带缓存）

        Returns:
            元数据字典
        """
        current_time = time.time()

        if self._meta_cache and (current_time - self._meta_cache_time) < self._meta_cache_ttl:
            return self._meta_cache

        payload = {"type": "meta"}
        meta = self._request(INFO_ENDPOINT, payload)

        self._meta_cache = meta
        self._meta_cache_time = current_time

        return meta

    def _get_symbol_info(self, symbol: str) -> Optional[Dict]:
        """
        获取交易对信息

        Args:
            symbol: 交易对符号

        Returns:
            交易对信息
        """
        meta = self._get_meta()

        # 查找交易对
        for asset in meta.get('universe', []):
            if asset.get('name') == symbol:
                return asset

        return None

    def _sign_action(self, action: Dict, vault_address: str = None) -> Dict:
        """
        签名交易动作

        Args:
            action: 交易动作
            vault_address: 金库地址（可选）

        Returns:
            签名后的动作
        """
        nonce = int(time.time() * 1000)
        is_mainnet = not self.testnet

        try:
            signed = sign_order_action(
                wallet=self.wallet,
                action=action,
                vault_address=vault_address or "",
                nonce=nonce,
                is_mainnet=is_mainnet
            )
            return signed

        except Exception as e:
            self.logger.error(f"签名失败: {e}")
            raise HyperliquidAPIError(f"签名失败: {e}")

    # ==================== 账户相关 ====================

    def get_account_state(self) -> AccountState:
        """
        获取账户状态

        Returns:
            账户状态

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.info("获取账户状态...")

        payload = {
            "type": "clearinghouseState",
            "user": self.address
        }

        try:
            data = self._request(INFO_ENDPOINT, payload)

            # 解析账户数据
            margin_summary = data.get('marginSummary', {})
            equity = float(margin_summary.get('accountValue', 0))
            margin_used = float(margin_summary.get('totalMarginUsed', 0))
            unrealized_pnl = float(margin_summary.get('totalNtlPos', 0))

            # 解析持仓
            positions = []
            for pos_data in data.get('assetPositions', []):
                position = pos_data.get('position', {})
                if float(position.get('szi', 0)) != 0:  # 只保留有持仓的
                    positions.append(Position(
                        symbol=position.get('coin', ''),
                        size=float(position.get('szi', 0)),
                        entry_price=float(position.get('entryPx', 0)),
                        leverage=int(position.get('leverage', {}).get('value', 1)),
                        unrealized_pnl=float(position.get('unrealizedPnl', 0)),
                        margin_used=float(position.get('marginUsed', 0)),
                        liquidation_price=float(position.get('liquidationPx')) if position.get('liquidationPx') else None
                    ))

            account_state = AccountState(
                equity=equity,
                margin_used=margin_used,
                available_balance=equity - margin_used,
                unrealized_pnl=unrealized_pnl,
                positions=positions
            )

            self.logger.info(f"账户状态: 权益={equity}, 可用={account_state.available_balance}, 持仓数={len(positions)}")
            return account_state

        except Exception as e:
            self.logger.error(f"获取账户状态失败: {e}")
            raise HyperliquidAPIError(f"获取账户状态失败: {e}")

    # ==================== 市场数据 ====================

    def get_market_price(self, symbol: str) -> float:
        """
        获取市场价格

        Args:
            symbol: 交易对符号

        Returns:
            当前价格

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.debug(f"获取 {symbol} 市场价格...")

        payload = {
            "type": "allMids"
        }

        try:
            data = self._request(INFO_ENDPOINT, payload)

            # allMids 返回的是字典 {"BTC": "110897.0", "ETH": "3862.75", ...}
            # 直接使用 symbol 作为键获取价格
            price_str = data.get(symbol)
            if price_str:
                price = float(price_str)
                self.logger.debug(f"{symbol} 价格: {price}")
                return price

            raise HyperliquidAPIError(f"未找到交易对 {symbol}")

        except Exception as e:
            self.logger.error(f"获取市场价格失败: {e}")
            raise HyperliquidAPIError(f"获取市场价格失败: {e}")

    def get_market_data(self, symbol: str, interval: str = "1h", lookback: int = 100) -> Dict:
        """
        获取完整市场数据（K线、订单簿等）

        Args:
            symbol: 交易对符号
            interval: K线周期
            lookback: 回溯数量

        Returns:
            市场数据字典
                {
                    'klines': List[Dict],  # K线数据
                    'orderbook': Dict,     # 订单簿
                    'price': float,        # 当前价格
                    'volume_24h': float    # 24小时成交量
                }

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.info(f"获取 {symbol} 市场数据...")

        result = {}

        try:
            # 1. 获取 K 线数据
            klines_payload = {
                "type": "candleSnapshot",
                "req": {
                    "coin": symbol,
                    "interval": interval,
                    "startTime": int((time.time() - lookback * 3600) * 1000),
                    "endTime": int(time.time() * 1000)
                }
            }
            result['klines'] = self._request(INFO_ENDPOINT, klines_payload)

            # 2. 获取订单簿
            orderbook_payload = {
                "type": "l2Book",
                "coin": symbol
            }
            result['orderbook'] = self._request(INFO_ENDPOINT, orderbook_payload)

            # 3. 获取当前价格
            result['price'] = self.get_market_price(symbol)

            # 4. 获取 24 小时成交量（从元数据）
            symbol_info = self._get_symbol_info(symbol)
            result['volume_24h'] = float(symbol_info.get('dayNtlVlm', 0)) if symbol_info else 0.0

            self.logger.info(f"市场数据获取成功: {symbol}")
            return result

        except Exception as e:
            self.logger.error(f"获取市场数据失败: {e}")
            raise HyperliquidAPIError(f"获取市场数据失败: {e}")

    def get_ticker(self, symbol: str) -> Dict:
        """
        获取行情数据

        Args:
            symbol: 交易对符号

        Returns:
            行情数据字典
                {
                    'last': float,           # 最新价
                    'bid': float,            # 买一价
                    'ask': float,            # 卖一价
                    'high_24h': float,       # 24h最高
                    'low_24h': float,        # 24h最低
                    'volume_24h': float,     # 24h成交量
                    'quote_volume_24h': float, # 24h成交额
                    'change_24h': float      # 24h涨跌幅
                }
        """
        try:
            self.logger.debug(f"获取 {symbol} 行情数据...")

            # 获取当前价格
            price = self.get_market_price(symbol)

            # 获取订单簿（用于买卖价）
            orderbook_payload = {
                "type": "l2Book",
                "coin": symbol
            }
            orderbook = self._request(INFO_ENDPOINT, orderbook_payload)

            # 提取买卖价
            levels = orderbook.get('levels', [[]])
            bid = float(levels[0][0]['px']) if levels and levels[0] else price
            ask = float(levels[1][0]['px']) if len(levels) > 1 and levels[1] else price

            # 获取24h数据（从元数据）
            symbol_info = self._get_symbol_info(symbol)
            if symbol_info:
                prev_day_px = float(symbol_info.get('prevDayPx', price))
                change_24h = ((price - prev_day_px) / prev_day_px * 100) if prev_day_px > 0 else 0.0
                volume_24h = float(symbol_info.get('dayNtlVlm', 0))
            else:
                change_24h = 0.0
                volume_24h = 0.0

            ticker = {
                'last': price,
                'bid': bid,
                'ask': ask,
                'high_24h': price,  # Hyperliquid API不直接提供，使用当前价
                'low_24h': price,   # Hyperliquid API不直接提供，使用当前价
                'volume_24h': volume_24h,
                'quote_volume_24h': volume_24h * price,
                'change_24h': change_24h
            }

            self.logger.debug(f"{symbol} 行情: 价格={price}, 涨跌={change_24h:.2f}%")
            return ticker

        except Exception as e:
            self.logger.error(f"获取行情失败 {symbol}: {e}")
            raise HyperliquidAPIError(f"获取行情失败: {e}")

    def get_orderbook(self, symbol: str, depth: int = 20) -> Dict:
        """
        获取订单簿

        Args:
            symbol: 交易对符号
            depth: 深度（档位数量）

        Returns:
            订单簿数据字典
                {
                    'bids': [[price, size], ...],  # 买单
                    'asks': [[price, size], ...]   # 卖单
                }
        """
        try:
            self.logger.debug(f"获取 {symbol} 订单簿 (深度={depth})...")

            payload = {
                "type": "l2Book",
                "coin": symbol
            }

            data = self._request(INFO_ENDPOINT, payload)

            # 解析订单簿数据
            levels = data.get('levels', [[], []])

            # 买单（bids）- levels[0]
            bids = []
            if levels and len(levels) > 0:
                for level in levels[0][:depth]:
                    bids.append([float(level['px']), float(level['sz'])])

            # 卖单（asks）- levels[1]
            asks = []
            if len(levels) > 1:
                for level in levels[1][:depth]:
                    asks.append([float(level['px']), float(level['sz'])])

            orderbook = {
                'bids': bids,
                'asks': asks
            }

            self.logger.debug(f"{symbol} 订单簿: {len(bids)}档买单, {len(asks)}档卖单")
            return orderbook

        except Exception as e:
            self.logger.error(f"获取订单簿失败 {symbol}: {e}")
            raise HyperliquidAPIError(f"获取订单簿失败: {e}")

    def get_klines(
        self,
        symbol: str,
        interval: str = "1h",
        limit: int = 500,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None
    ) -> List[List]:
        """
        获取K线数据

        Args:
            symbol: 交易对符号
            interval: K线周期 (1m, 5m, 15m, 1h, 4h, 1d)
            limit: 数量限制
            start_time: 开始时间（毫秒时间戳）
            end_time: 结束时间（毫秒时间戳）

        Returns:
            K线数据列表 [[timestamp, open, high, low, close, volume], ...]
        """
        try:
            self.logger.debug(f"获取 {symbol} K线: {interval}, limit={limit}")

            # 计算时间范围
            if not end_time:
                end_time = int(time.time() * 1000)

            if not start_time:
                # 根据interval和limit计算开始时间
                interval_ms = self._interval_to_ms(interval)
                start_time = end_time - (limit * interval_ms)

            payload = {
                "type": "candleSnapshot",
                "req": {
                    "coin": symbol,
                    "interval": interval,
                    "startTime": start_time,
                    "endTime": end_time
                }
            }

            data = self._request(INFO_ENDPOINT, payload)

            # 解析K线数据
            klines = []
            if isinstance(data, list):
                for candle in data:
                    # Hyperliquid返回格式: {t: timestamp, o: open, h: high, l: low, c: close, v: volume}
                    klines.append([
                        int(candle['t']),          # 时间戳
                        float(candle['o']),        # 开盘价
                        float(candle['h']),        # 最高价
                        float(candle['l']),        # 最低价
                        float(candle['c']),        # 收盘价
                        float(candle['v']),        # 成交量
                        float(candle['v']) * float(candle['c']),  # 成交额（估算）
                        0  # 交易次数（Hyperliquid不提供）
                    ])

            self.logger.debug(f"{symbol} 获取到 {len(klines)} 条K线")
            return klines

        except Exception as e:
            self.logger.error(f"获取K线失败 {symbol}: {e}")
            raise HyperliquidAPIError(f"获取K线失败: {e}")

    def _interval_to_ms(self, interval: str) -> int:
        """将时间周期转换为毫秒"""
        intervals = {
            '1m': 60 * 1000,
            '5m': 5 * 60 * 1000,
            '15m': 15 * 60 * 1000,
            '30m': 30 * 60 * 1000,
            '1h': 60 * 60 * 1000,
            '2h': 2 * 60 * 60 * 1000,
            '4h': 4 * 60 * 60 * 1000,
            '6h': 6 * 60 * 60 * 1000,
            '8h': 8 * 60 * 60 * 1000,
            '12h': 12 * 60 * 60 * 1000,
            '1d': 24 * 60 * 60 * 1000,
            '3d': 3 * 24 * 60 * 60 * 1000,
            '1w': 7 * 24 * 60 * 60 * 1000,
        }
        return intervals.get(interval, 60 * 60 * 1000)  # 默认1小时

    # ==================== 订单管理 ====================

    def place_limit_order(
        self,
        symbol: str,
        is_buy: bool,
        size: float,
        price: float,
        reduce_only: bool = False,
        time_in_force: TimeInForce = TimeInForce.GTC,
        client_order_id: Optional[str] = None
    ) -> Dict:
        """
        下限价单

        Args:
            symbol: 交易对符号
            is_buy: 是否买入
            size: 数量
            price: 价格
            reduce_only: 是否只减仓
            time_in_force: 订单有效期
            client_order_id: 客户端订单ID

        Returns:
            订单响应

        Raises:
            HyperliquidAPIError: API 错误
        """
        side = "买入" if is_buy else "卖出"
        self.logger.info(f"下限价单: {side} {symbol} {size}@{price}")

        try:
            order_request = {
                "coin": symbol,
                "is_buy": is_buy,
                "sz": size,
                "limit_px": price,
                "order_type": {"limit": {"tif": time_in_force.value}},
                "reduce_only": reduce_only
            }

            if client_order_id:
                order_request["cloid"] = client_order_id

            action = {
                "type": "order",
                "orders": [order_request],
                "grouping": "na"
            }

            # 签名并发送
            signed_action = self._sign_action(action)
            payload = {
                "action": signed_action,
                "nonce": int(time.time() * 1000),
                "signature": signed_action.get('signature')
            }

            response = self._request(EXCHANGE_ENDPOINT, payload)

            self.logger.info(f"限价单已提交: {response}")
            return response

        except Exception as e:
            self.logger.error(f"下限价单失败: {e}")
            raise HyperliquidAPIError(f"下限价单失败: {e}")

    def place_market_order(
        self,
        symbol: str,
        is_buy: bool,
        size: float,
        slippage: float = 0.05
    ) -> Dict:
        """
        下市价单

        Args:
            symbol: 交易对符号
            is_buy: 是否买入
            size: 数量
            slippage: 滑点容忍度（默认5%）

        Returns:
            订单响应

        Raises:
            HyperliquidAPIError: API 错误
        """
        side = "买入" if is_buy else "卖出"
        self.logger.info(f"下市价单: {side} {symbol} {size}")

        try:
            # 获取当前价格
            current_price = self.get_market_price(symbol)

            # 计算限价（考虑滑点）
            if is_buy:
                limit_price = current_price * (1 + slippage)
            else:
                limit_price = current_price * (1 - slippage)

            # 使用 IOC 订单模拟市价单
            return self.place_limit_order(
                symbol=symbol,
                is_buy=is_buy,
                size=size,
                price=limit_price,
                time_in_force=TimeInForce.IOC
            )

        except Exception as e:
            self.logger.error(f"下市价单失败: {e}")
            raise HyperliquidAPIError(f"下市价单失败: {e}")

    def cancel_order(self, order_id: Union[int, str], symbol: str) -> Dict:
        """
        撤销订单

        Args:
            order_id: 订单ID
            symbol: 交易对符号

        Returns:
            撤单响应

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.info(f"撤销订单: {symbol} {order_id}")

        try:
            action = {
                "type": "cancel",
                "cancels": [{
                    "coin": symbol,
                    "oid": order_id
                }]
            }

            signed_action = self._sign_action(action)
            payload = {
                "action": signed_action,
                "nonce": int(time.time() * 1000),
                "signature": signed_action.get('signature')
            }

            response = self._request(EXCHANGE_ENDPOINT, payload)

            self.logger.info(f"订单已撤销: {response}")
            return response

        except Exception as e:
            self.logger.error(f"撤销订单失败: {e}")
            raise HyperliquidAPIError(f"撤销订单失败: {e}")

    def cancel_all_orders(self, symbol: Optional[str] = None) -> Dict:
        """
        撤销所有订单

        Args:
            symbol: 交易对符号（None表示撤销所有交易对）

        Returns:
            撤单响应

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.info(f"撤销所有订单: {symbol or '全部'}")

        try:
            # 获取所有挂单
            open_orders = self.get_open_orders(symbol)

            if not open_orders:
                self.logger.info("没有挂单需要撤销")
                return {"status": "ok", "cancelled": 0}

            # 批量撤单
            cancels = []
            for order in open_orders:
                cancels.append({
                    "coin": order.get('coin'),
                    "oid": order.get('oid')
                })

            action = {
                "type": "cancel",
                "cancels": cancels
            }

            signed_action = self._sign_action(action)
            payload = {
                "action": signed_action,
                "nonce": int(time.time() * 1000),
                "signature": signed_action.get('signature')
            }

            response = self._request(EXCHANGE_ENDPOINT, payload)

            self.logger.info(f"已撤销 {len(cancels)} 个订单")
            return response

        except Exception as e:
            self.logger.error(f"撤销所有订单失败: {e}")
            raise HyperliquidAPIError(f"撤销所有订单失败: {e}")

    def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        """
        获取挂单列表

        Args:
            symbol: 交易对符号（None表示所有）

        Returns:
            挂单列表

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.debug(f"获取挂单: {symbol or '全部'}")

        try:
            payload = {
                "type": "openOrders",
                "user": self.address
            }

            orders = self._request(INFO_ENDPOINT, payload)

            # 过滤交易对
            if symbol:
                orders = [o for o in orders if o.get('coin') == symbol]

            self.logger.debug(f"挂单数量: {len(orders)}")
            return orders

        except Exception as e:
            self.logger.error(f"获取挂单失败: {e}")
            raise HyperliquidAPIError(f"获取挂单失败: {e}")

    # ==================== 持仓管理 ====================

    def get_positions(self) -> List[Position]:
        """
        获取所有持仓

        Returns:
            持仓列表

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.info("获取持仓列表...")

        try:
            account_state = self.get_account_state()
            return account_state.positions

        except Exception as e:
            self.logger.error(f"获取持仓失败: {e}")
            raise HyperliquidAPIError(f"获取持仓失败: {e}")

    def close_position(
        self,
        symbol: str,
        size: Optional[float] = None,
        slippage: float = 0.05
    ) -> Dict:
        """
        平仓

        Args:
            symbol: 交易对符号
            size: 平仓数量（None表示全部）
            slippage: 滑点容忍度

        Returns:
            平仓响应

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.info(f"平仓: {symbol} {size or '全部'}")

        try:
            # 获取当前持仓
            positions = self.get_positions()
            current_position = None

            for pos in positions:
                if pos.symbol == symbol:
                    current_position = pos
                    break

            if not current_position:
                raise InvalidOrderError(f"没有 {symbol} 的持仓")

            # 确定平仓数量和方向
            position_size = abs(current_position.size)
            close_size = size if size else position_size

            if close_size > position_size:
                raise InvalidOrderError(f"平仓数量 {close_size} 超过持仓 {position_size}")

            # 判断平仓方向（持仓为正则卖出，持仓为负则买入）
            is_buy = current_position.size < 0

            # 下市价单平仓
            return self.place_market_order(
                symbol=symbol,
                is_buy=is_buy,
                size=close_size,
                slippage=slippage
            )

        except Exception as e:
            self.logger.error(f"平仓失败: {e}")
            raise HyperliquidAPIError(f"平仓失败: {e}")

    def update_leverage(self, symbol: str, leverage: int, is_cross: bool = True) -> Dict:
        """
        更新杠杆倍数

        Args:
            symbol: 交易对符号
            leverage: 杠杆倍数
            is_cross: 是否全仓模式

        Returns:
            响应数据

        Raises:
            HyperliquidAPIError: API 错误
        """
        self.logger.info(f"更新杠杆: {symbol} {leverage}x {'全仓' if is_cross else '逐仓'}")

        try:
            action = {
                "type": "updateLeverage",
                "coin": symbol,
                "is_cross": is_cross,
                "leverage": leverage
            }

            signed_action = self._sign_action(action)
            payload = {
                "action": signed_action,
                "nonce": int(time.time() * 1000),
                "signature": signed_action.get('signature')
            }

            response = self._request(EXCHANGE_ENDPOINT, payload)

            self.logger.info(f"杠杆已更新: {response}")
            return response

        except Exception as e:
            self.logger.error(f"更新杠杆失败: {e}")
            raise HyperliquidAPIError(f"更新杠杆失败: {e}")
