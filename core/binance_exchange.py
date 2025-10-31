"""
Binance 交易接口实现
支持现货和合约交易，提供统一的交易接口
"""

import logging
import time
from decimal import Decimal
from typing import Dict, List, Optional, Tuple, Union, Any
from dataclasses import dataclass
from enum import Enum

from binance.client import Client
from binance.enums import *
from binance.exceptions import BinanceAPIException, BinanceRequestException


# ==================== 枚举类型 ====================

class OrderType(Enum):
    """订单类型"""
    LIMIT = "LIMIT"
    MARKET = "MARKET"
    STOP_LOSS = "STOP_LOSS"
    STOP_LOSS_LIMIT = "STOP_LOSS_LIMIT"
    TAKE_PROFIT = "TAKE_PROFIT"
    TAKE_PROFIT_LIMIT = "TAKE_PROFIT_LIMIT"


class OrderSide(Enum):
    """订单方向"""
    BUY = "BUY"
    SELL = "SELL"


class TimeInForce(Enum):
    """订单有效期"""
    GTC = "GTC"  # Good Till Cancel
    IOC = "IOC"  # Immediate Or Cancel
    FOK = "FOK"  # Fill Or Kill


class PositionSide(Enum):
    """持仓方向（合约）"""
    BOTH = "BOTH"  # 单向持仓
    LONG = "LONG"  # 多头
    SHORT = "SHORT"  # 空头


# ==================== 数据类 ====================

@dataclass
class OrderRequest:
    """订单请求"""
    symbol: str
    side: str  # BUY or SELL
    order_type: str  # LIMIT, MARKET, etc.
    quantity: float
    price: Optional[float] = None
    time_in_force: str = "GTC"
    reduce_only: bool = False
    position_side: Optional[str] = None  # 仅合约使用


@dataclass
class Position:
    """持仓信息"""
    symbol: str
    size: float  # 正数为多头，负数为空头
    entry_price: float
    leverage: int
    unrealized_pnl: float
    margin_used: float
    liquidation_price: Optional[float] = None
    position_side: Optional[str] = None  # LONG, SHORT, BOTH


@dataclass
class AccountState:
    """账户状态"""
    equity: float  # 总权益
    margin_used: float  # 已用保证金
    available_balance: float  # 可用余额
    unrealized_pnl: float  # 未实现盈亏
    positions: List[Position]


# ==================== 异常类 ====================

class BinanceExchangeError(Exception):
    """Binance 交易所错误基类"""
    pass


class InsufficientBalanceError(BinanceExchangeError):
    """余额不足"""
    pass


class InvalidOrderError(BinanceExchangeError):
    """无效订单"""
    pass


class RateLimitError(BinanceExchangeError):
    """速率限制"""
    pass


# ==================== Binance Exchange 类 ====================

class BinanceExchange:
    """
    Binance 交易所接口
    支持现货和 U 本位合约交易
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        testnet: bool = False,
        is_futures: bool = False
    ):
        """
        初始化 Binance 交易所接口

        Args:
            api_key: API Key
            api_secret: API Secret
            testnet: 是否使用测试网
            is_futures: 是否使用合约交易（False=现货，True=U本位合约）
        """
        self.api_key = api_key
        self.api_secret = api_secret
        self.testnet = testnet
        self.is_futures = is_futures
        self.logger = logging.getLogger(__name__)

        # 初始化客户端
        if testnet:
            if is_futures:
                # 合约测试网 - 使用正确的 testnet 配置
                self.client = Client(api_key, api_secret)
                # 设置 Futures Testnet URL
                self.client.FUTURES_URL = 'https://testnet.binancefuture.com/fapi'
                self.client.FUTURES_DATA_URL = 'https://testnet.binancefuture.com/fapi'
            else:
                # 现货测试网
                self.client = Client(
                    api_key,
                    api_secret,
                    testnet=True
                )
        else:
            # 主网
            self.client = Client(api_key, api_secret)

        self.logger.info(
            f"✅ Binance {'合约' if is_futures else '现货'} "
            f"{'测试网' if testnet else '主网'} 初始化成功"
        )

    # ==================== 账户信息 ====================

    def get_account_state(self) -> AccountState:
        """
        获取账户状态

        Returns:
            AccountState: 账户状态信息
        """
        try:
            if self.is_futures:
                return self._get_futures_account_state()
            else:
                return self._get_spot_account_state()
        except BinanceAPIException as e:
            self.logger.error(f"获取账户状态失败: {e}")
            raise BinanceExchangeError(f"API错误: {e}")
        except Exception as e:
            self.logger.error(f"获取账户状态异常: {e}")
            raise

    def _get_spot_account_state(self) -> AccountState:
        """获取现货账户状态"""
        account = self.client.get_account()

        # 计算总权益（USDT 本位）
        total_equity = 0.0
        for balance in account['balances']:
            free = float(balance['free'])
            locked = float(balance['locked'])
            if free + locked > 0:
                # 简化处理：只统计 USDT
                if balance['asset'] == 'USDT':
                    total_equity += free + locked

        return AccountState(
            equity=total_equity,
            margin_used=0.0,  # 现货无保证金概念
            available_balance=total_equity,
            unrealized_pnl=0.0,
            positions=[]  # 现货无持仓概念
        )

    def _get_futures_account_state(self) -> AccountState:
        """获取合约账户状态"""
        account = self.client.futures_account()
        positions_info = self.client.futures_position_information()

        # 账户信息
        total_equity = float(account['totalWalletBalance'])
        total_unrealized_pnl = float(account['totalUnrealizedProfit'])
        available_balance = float(account['availableBalance'])
        margin_used = total_equity - available_balance

        # 持仓信息
        positions = []
        for pos in positions_info:
            position_amt = float(pos['positionAmt'])
            if abs(position_amt) > 0:  # 有持仓
                entry_price = float(pos['entryPrice'])
                unrealized_pnl = float(pos['unRealizedProfit'])
                leverage = int(pos['leverage'])
                liquidation_price = float(pos['liquidationPrice']) if pos['liquidationPrice'] else None

                positions.append(Position(
                    symbol=pos['symbol'],
                    size=position_amt,  # 正数=多头，负数=空头
                    entry_price=entry_price,
                    leverage=leverage,
                    unrealized_pnl=unrealized_pnl,
                    margin_used=abs(position_amt * entry_price) / leverage,
                    liquidation_price=liquidation_price,
                    position_side=pos['positionSide']
                ))

        return AccountState(
            equity=total_equity,
            margin_used=margin_used,
            available_balance=available_balance,
            unrealized_pnl=total_unrealized_pnl,
            positions=positions
        )

    def get_balance(self, asset: str = "USDT") -> float:
        """
        获取指定资产余额

        Args:
            asset: 资产名称（默认 USDT）

        Returns:
            float: 余额
        """
        try:
            if self.is_futures:
                account = self.client.futures_account()
                for balance in account['assets']:
                    if balance['asset'] == asset:
                        return float(balance['walletBalance'])
                return 0.0
            else:
                balance = self.client.get_asset_balance(asset=asset)
                return float(balance['free']) if balance else 0.0
        except Exception as e:
            self.logger.error(f"获取余额失败: {e}")
            return 0.0

    # ==================== 订单操作 ====================

    def place_order(self, order_request: OrderRequest) -> Dict:
        """
        下单

        Args:
            order_request: 订单请求

        Returns:
            Dict: 订单信息
        """
        try:
            if self.is_futures:
                return self._place_futures_order(order_request)
            else:
                return self._place_spot_order(order_request)
        except BinanceAPIException as e:
            self.logger.error(f"下单失败: {e}")
            if e.code == -2010:
                raise InsufficientBalanceError(f"余额不足: {e}")
            elif e.code == -1111:
                raise InvalidOrderError(f"订单参数错误: {e}")
            else:
                raise BinanceExchangeError(f"API错误: {e}")
        except Exception as e:
            self.logger.error(f"下单异常: {e}")
            raise

    def _place_spot_order(self, order_request: OrderRequest) -> Dict:
        """下现货订单"""
        params = {
            'symbol': order_request.symbol,
            'side': order_request.side,
            'type': order_request.order_type,
            'quantity': order_request.quantity,
        }

        if order_request.order_type == "LIMIT":
            params['timeInForce'] = order_request.time_in_force
            params['price'] = str(order_request.price)

        order = self.client.create_order(**params)
        self.logger.info(f"✅ 现货订单已下达: {order['orderId']}")
        return order

    def _place_futures_order(self, order_request: OrderRequest) -> Dict:
        """下合约订单"""
        params = {
            'symbol': order_request.symbol,
            'side': order_request.side,
            'type': order_request.order_type,
            'quantity': order_request.quantity,
        }

        if order_request.position_side:
            params['positionSide'] = order_request.position_side

        if order_request.reduce_only:
            params['reduceOnly'] = 'true'

        if order_request.order_type == "LIMIT":
            params['timeInForce'] = order_request.time_in_force
            params['price'] = str(order_request.price)

        order = self.client.futures_create_order(**params)
        self.logger.info(f"✅ 合约订单已下达: {order['orderId']}")
        return order

    def cancel_order(self, symbol: str, order_id: int) -> Dict:
        """
        取消订单

        Args:
            symbol: 交易对
            order_id: 订单ID

        Returns:
            Dict: 取消结果
        """
        try:
            if self.is_futures:
                result = self.client.futures_cancel_order(
                    symbol=symbol,
                    orderId=order_id
                )
            else:
                result = self.client.cancel_order(
                    symbol=symbol,
                    orderId=order_id
                )
            self.logger.info(f"✅ 订单已取消: {order_id}")
            return result
        except BinanceAPIException as e:
            self.logger.error(f"取消订单失败: {e}")
            raise BinanceExchangeError(f"取消订单失败: {e}")

    def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        """
        获取未成交订单

        Args:
            symbol: 交易对（可选）

        Returns:
            List[Dict]: 订单列表
        """
        try:
            if self.is_futures:
                return self.client.futures_get_open_orders(symbol=symbol)
            else:
                return self.client.get_open_orders(symbol=symbol)
        except Exception as e:
            self.logger.error(f"获取未成交订单失败: {e}")
            return []

    # ==================== 市场数据 ====================

    def get_ticker(self, symbol: str) -> Dict:
        """
        获取完整的 Ticker 数据

        Args:
            symbol: 交易对

        Returns:
            Dict: Ticker 数据字典，包含以下字段:
                - last: 最新价
                - bid: 买一价
                - ask: 卖一价
                - high_24h: 24小时最高价
                - low_24h: 24小时最低价
                - volume_24h: 24小时成交量
                - quote_volume_24h: 24小时成交额
                - change_24h: 24小时涨跌幅
        """
        try:
            if self.is_futures:
                # 合约：获取 24 小时价格统计
                ticker_24h = self.client.futures_ticker(symbol=symbol)
                # 合约：获取最新订单簿 Ticker
                ticker_book = self.client.futures_orderbook_ticker(symbol=symbol)

                return {
                    'last': float(ticker_24h['lastPrice']),
                    'bid': float(ticker_book['bidPrice']),
                    'ask': float(ticker_book['askPrice']),
                    'high_24h': float(ticker_24h['highPrice']),
                    'low_24h': float(ticker_24h['lowPrice']),
                    'volume_24h': float(ticker_24h['volume']),
                    'quote_volume_24h': float(ticker_24h['quoteVolume']),
                    'change_24h': float(ticker_24h['priceChangePercent'])
                }
            else:
                # 现货：获取 24 小时价格统计
                ticker_24h = self.client.get_ticker(symbol=symbol)
                # 现货：获取最新订单簿 Ticker
                ticker_book = self.client.get_orderbook_ticker(symbol=symbol)

                return {
                    'last': float(ticker_24h['lastPrice']),
                    'bid': float(ticker_book['bidPrice']),
                    'ask': float(ticker_book['askPrice']),
                    'high_24h': float(ticker_24h['highPrice']),
                    'low_24h': float(ticker_24h['lowPrice']),
                    'volume_24h': float(ticker_24h['volume']),
                    'quote_volume_24h': float(ticker_24h['quoteVolume']),
                    'change_24h': float(ticker_24h['priceChangePercent'])
                }
        except Exception as e:
            self.logger.error(f"获取 Ticker 数据失败: {e}")
            return {}

    def get_ticker_price(self, symbol: str) -> float:
        """
        获取最新价格

        Args:
            symbol: 交易对

        Returns:
            float: 价格
        """
        try:
            if self.is_futures:
                ticker = self.client.futures_symbol_ticker(symbol=symbol)
            else:
                ticker = self.client.get_symbol_ticker(symbol=symbol)
            return float(ticker['price'])
        except Exception as e:
            self.logger.error(f"获取价格失败: {e}")
            return 0.0

    def get_klines(
        self,
        symbol: str,
        interval: str,
        limit: int = 100,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None
    ) -> List[List]:
        """
        获取K线数据

        Args:
            symbol: 交易对
            interval: 时间周期（1m, 5m, 15m, 1h, 4h, 1d等）
            limit: 数量限制
            start_time: 开始时间（毫秒时间戳）
            end_time: 结束时间（毫秒时间戳）

        Returns:
            List[List]: K线数据
        """
        try:
            params = {
                'symbol': symbol,
                'interval': interval,
                'limit': limit
            }
            if start_time:
                params['startTime'] = start_time
            if end_time:
                params['endTime'] = end_time

            if self.is_futures:
                return self.client.futures_klines(**params)
            else:
                return self.client.get_klines(**params)
        except Exception as e:
            self.logger.error(f"获取K线数据失败: {e}")
            return []

    def get_order_book(self, symbol: str, limit: int = 20) -> Dict:
        """
        获取订单簿

        Args:
            symbol: 交易对
            limit: 深度限制

        Returns:
            Dict: 订单簿数据
        """
        try:
            if self.is_futures:
                return self.client.futures_order_book(symbol=symbol, limit=limit)
            else:
                return self.client.get_order_book(symbol=symbol, limit=limit)
        except Exception as e:
            self.logger.error(f"获取订单簿失败: {e}")
            return {'bids': [], 'asks': []}

    # ==================== 合约特有功能 ====================

    def set_leverage(self, symbol: str, leverage: int) -> Dict:
        """
        设置杠杆倍数（仅合约）

        Args:
            symbol: 交易对
            leverage: 杠杆倍数

        Returns:
            Dict: 设置结果
        """
        if not self.is_futures:
            raise BinanceExchangeError("现货交易不支持杠杆设置")

        try:
            result = self.client.futures_change_leverage(
                symbol=symbol,
                leverage=leverage
            )
            self.logger.info(f"✅ 杠杆已设置: {symbol} = {leverage}x")
            return result
        except BinanceAPIException as e:
            self.logger.error(f"设置杠杆失败: {e}")
            raise BinanceExchangeError(f"设置杠杆失败: {e}")

    def set_margin_type(self, symbol: str, margin_type: str = "CROSSED") -> Dict:
        """
        设置保证金模式（仅合约）

        Args:
            symbol: 交易对
            margin_type: 保证金模式（CROSSED=全仓, ISOLATED=逐仓）

        Returns:
            Dict: 设置结果
        """
        if not self.is_futures:
            raise BinanceExchangeError("现货交易不支持保证金模式设置")

        try:
            result = self.client.futures_change_margin_type(
                symbol=symbol,
                marginType=margin_type
            )
            self.logger.info(f"✅ 保证金模式已设置: {symbol} = {margin_type}")
            return result
        except BinanceAPIException as e:
            # 如果已经是该模式，忽略错误
            if e.code == -4046:
                self.logger.info(f"保证金模式已经是 {margin_type}")
                return {'code': 200, 'msg': 'Already set'}
            else:
                self.logger.error(f"设置保证金模式失败: {e}")
                raise BinanceExchangeError(f"设置保证金模式失败: {e}")

    def set_position_mode(self, dual_side: bool = False) -> Dict:
        """
        设置持仓模式（仅合约）

        Args:
            dual_side: True=双向持仓, False=单向持仓

        Returns:
            Dict: 设置结果
        """
        if not self.is_futures:
            raise BinanceExchangeError("现货交易不支持持仓模式设置")

        try:
            result = self.client.futures_change_position_mode(
                dualSidePosition='true' if dual_side else 'false'
            )
            mode_str = "双向持仓" if dual_side else "单向持仓"
            self.logger.info(f"✅ 持仓模式已设置: {mode_str}")
            return result
        except BinanceAPIException as e:
            # 如果已经是该模式，忽略错误
            if e.code == -4059:
                self.logger.info(f"持仓模式已经是 {'双向' if dual_side else '单向'}")
                return {'code': 200, 'msg': 'Already set'}
            else:
                self.logger.error(f"设置持仓模式失败: {e}")
                raise BinanceExchangeError(f"设置持仓模式失败: {e}")

    # ==================== 工具方法 ====================

    def close_position(self, symbol: str, position_side: str = "BOTH") -> Dict:
        """
        平仓（仅合约）

        Args:
            symbol: 交易对
            position_side: 持仓方向（BOTH, LONG, SHORT）

        Returns:
            Dict: 订单信息
        """
        if not self.is_futures:
            raise BinanceExchangeError("现货交易无持仓概念")

        # 获取当前持仓
        positions = self.client.futures_position_information(symbol=symbol)

        for pos in positions:
            if pos['positionSide'] == position_side or position_side == "BOTH":
                position_amt = float(pos['positionAmt'])

                if abs(position_amt) > 0:
                    # 确定平仓方向
                    side = "SELL" if position_amt > 0 else "BUY"

                    # 平仓
                    order_request = OrderRequest(
                        symbol=symbol,
                        side=side,
                        order_type="MARKET",
                        quantity=abs(position_amt),
                        reduce_only=True,
                        position_side=position_side
                    )

                    return self.place_order(order_request)

        self.logger.info(f"没有需要平仓的持仓: {symbol}")
        return {}

    def format_symbol(self, symbol: str) -> str:
        """
        格式化交易对符号

        Args:
            symbol: 简化符号（如 BTC, ETH）

        Returns:
            str: Binance 格式符号
        """
        # 将简化符号转换为 Binance 格式
        # BTC -> BTCUSDT
        if not symbol.endswith('USDT'):
            return f"{symbol}USDT"
        return symbol
