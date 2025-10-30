"""
订单管理系统
实现订单下单、监控、修改和生命周期管理
"""

import logging
import time
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import threading


# ==================== 枚举类型 ====================

class OrderType(Enum):
    """订单类型"""
    MARKET = "market"           # 市价单
    LIMIT = "limit"             # 限价单
    STOP_LOSS = "stop_loss"     # 止损单
    TAKE_PROFIT = "take_profit" # 止盈单


class OrderSide(Enum):
    """订单方向"""
    BUY = "buy"
    SELL = "sell"


class OrderStatus(Enum):
    """订单状态"""
    PENDING = "pending"         # 待提交
    SUBMITTED = "submitted"     # 已提交
    OPEN = "open"               # 已开单
    PARTIAL_FILLED = "partial_filled"  # 部分成交
    FILLED = "filled"           # 完全成交
    CANCELING = "canceling"     # 取消中
    CANCELED = "canceled"       # 已取消
    REJECTED = "rejected"       # 已拒绝
    FAILED = "failed"           # 失败


class TimeInForce(Enum):
    """订单有效期"""
    GTC = "gtc"  # Good Till Cancel
    IOC = "ioc"  # Immediate or Cancel
    FOK = "fok"  # Fill or Kill


# ==================== 数据类 ====================

@dataclass
class Order:
    """订单"""
    order_id: str                           # 订单ID
    client_order_id: str                    # 客户端订单ID
    symbol: str                             # 交易对
    side: OrderSide                         # 方向
    order_type: OrderType                   # 类型
    size: float                             # 数量
    price: Optional[float] = None           # 价格
    stop_price: Optional[float] = None      # 触发价
    time_in_force: TimeInForce = TimeInForce.GTC
    leverage: int = 1                       # 杠杆
    reduce_only: bool = False               # 只减仓

    # 状态字段
    status: OrderStatus = OrderStatus.PENDING
    filled_size: float = 0.0                # 已成交数量
    average_price: float = 0.0              # 成交均价
    fee: float = 0.0                        # 手续费

    # 时间字段
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    submitted_at: Optional[datetime] = None
    filled_at: Optional[datetime] = None

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)
    error_message: str = ""

    def __post_init__(self):
        """后处理"""
        if isinstance(self.side, str):
            self.side = OrderSide(self.side)
        if isinstance(self.order_type, str):
            self.order_type = OrderType(self.order_type)
        if isinstance(self.status, str):
            self.status = OrderStatus(self.status)
        if isinstance(self.time_in_force, str):
            self.time_in_force = TimeInForce(self.time_in_force)

    @property
    def is_active(self) -> bool:
        """是否活跃"""
        return self.status in [
            OrderStatus.SUBMITTED,
            OrderStatus.OPEN,
            OrderStatus.PARTIAL_FILLED,
            OrderStatus.CANCELING
        ]

    @property
    def is_finished(self) -> bool:
        """是否已完成"""
        return self.status in [
            OrderStatus.FILLED,
            OrderStatus.CANCELED,
            OrderStatus.REJECTED,
            OrderStatus.FAILED
        ]

    @property
    def fill_percent(self) -> float:
        """成交百分比"""
        if self.size == 0:
            return 0.0
        return (self.filled_size / self.size) * 100

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'order_id': self.order_id,
            'client_order_id': self.client_order_id,
            'symbol': self.symbol,
            'side': self.side.value,
            'order_type': self.order_type.value,
            'size': self.size,
            'price': self.price,
            'stop_price': self.stop_price,
            'time_in_force': self.time_in_force.value,
            'leverage': self.leverage,
            'reduce_only': self.reduce_only,
            'status': self.status.value,
            'filled_size': self.filled_size,
            'average_price': self.average_price,
            'fee': self.fee,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None,
            'filled_at': self.filled_at.isoformat() if self.filled_at else None,
            'metadata': self.metadata,
            'error_message': self.error_message
        }


@dataclass
class OrderResult:
    """订单执行结果"""
    success: bool                           # 是否成功
    order: Optional[Order] = None           # 订单对象
    message: str = ""                       # 消息
    error_code: str = ""                    # 错误码
    exchange_response: Dict[str, Any] = field(default_factory=dict)


# ==================== 订单管理器 ====================

class OrderManager:
    """
    订单管理器
    负责订单的下单、监控、修改和生命周期管理
    """

    def __init__(self, exchange_client: Any, risk_manager: Any, config: Dict[str, Any]):
        """
        初始化订单管理器

        Args:
            exchange_client: 交易所客户端
            risk_manager: 风险管理器
            config: 配置字典
        """
        self.exchange = exchange_client
        self.risk_manager = risk_manager
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 订单簿
        self.orders: Dict[str, Order] = {}          # order_id -> Order
        self.active_orders: Dict[str, Order] = {}   # order_id -> Order

        # 订单监控
        self.monitor_interval = config.get('monitor_interval', 1.0)  # 监控间隔（秒）
        self.max_retry = config.get('max_order_retry', 3)            # 最大重试次数
        self.order_timeout = config.get('order_timeout', 300)        # 订单超时（秒）

        # 订单ID计数器
        self._order_counter = 0
        self._lock = threading.Lock()

        self.logger.info("订单管理器初始化完成")

    def _generate_client_order_id(self) -> str:
        """生成客户端订单ID"""
        with self._lock:
            self._order_counter += 1
            timestamp = int(time.time() * 1000)
            return f"ORDER_{timestamp}_{self._order_counter}"

    def place_order(
        self,
        signal: Dict[str, Any],
        market_data: Dict[str, Any],
        order_type: Optional[OrderType] = None,
        custom_price: Optional[float] = None
    ) -> OrderResult:
        """
        根据信号下单

        Args:
            signal: 交易信号
                {
                    'action': str,           # BUY/SELL
                    'symbol': str,
                    'entry_price': float,
                    'stop_loss': float,
                    'take_profit': float,
                    'position_size': float,
                    'leverage': int,
                    'confidence': float
                }
            market_data: 市场数据
                {
                    'symbol': str,
                    'last_price': float,
                    'bid': float,
                    'ask': float,
                    'volume_24h': float
                }
            order_type: 订单类型（None则根据信号自动判断）
            custom_price: 自定义价格（None则使用信号价格）

        Returns:
            OrderResult: 订单执行结果
        """
        try:
            # 1. 验证信号
            if not self._validate_signal(signal):
                return OrderResult(
                    success=False,
                    message="信号验证失败：缺少必要字段"
                )

            # 2. 获取账户状态
            account_state = self.exchange.get_account_state()

            # 3. 风控检查
            risk_check = self.risk_manager.check_signal(signal, account_state)
            if not risk_check.is_safe:
                self.logger.warning(f"风控拒绝订单: {risk_check.reason}")
                return OrderResult(
                    success=False,
                    message=f"风控拒绝: {risk_check.reason}",
                    error_code="RISK_REJECTED"
                )

            # 4. 确定订单类型和价格
            if order_type is None:
                order_type = self._determine_order_type(signal, market_data)

            order_price = custom_price if custom_price else signal.get('entry_price')

            # 5. 创建订单对象
            order = self._create_order(
                signal=signal,
                order_type=order_type,
                price=order_price,
                market_data=market_data
            )

            # 6. 提交订单到交易所
            result = self._submit_order(order)

            if result.success:
                # 7. 保存订单
                self.orders[order.order_id] = order
                if order.is_active:
                    self.active_orders[order.order_id] = order

                self.logger.info(
                    f"订单已下达 - "
                    f"ID={order.order_id}, "
                    f"{order.symbol} {order.side.value.upper()} "
                    f"数量={order.size}, "
                    f"价格={order.price}, "
                    f"类型={order.order_type.value}"
                )
            else:
                self.logger.error(f"订单提交失败: {result.message}")

            return result

        except Exception as e:
            self.logger.error(f"下单失败: {e}", exc_info=True)
            return OrderResult(
                success=False,
                message=f"下单异常: {str(e)}",
                error_code="EXCEPTION"
            )

    def monitor_order(
        self,
        order_id: str,
        timeout: Optional[int] = None
    ) -> Tuple[bool, str]:
        """
        监控订单状态直到完成或超时

        Args:
            order_id: 订单ID
            timeout: 超时时间（秒），None使用默认值

        Returns:
            (is_filled: bool, message: str)
        """
        if order_id not in self.orders:
            return False, f"订单不存在: {order_id}"

        order = self.orders[order_id]
        timeout = timeout or self.order_timeout
        start_time = time.time()

        self.logger.info(f"开始监控订单 {order_id}，超时={timeout}秒")

        while True:
            # 检查超时
            elapsed = time.time() - start_time
            if elapsed > timeout:
                self.logger.warning(f"订单监控超时: {order_id}")
                return False, f"监控超时（{timeout}秒）"

            # 更新订单状态
            try:
                self._update_order_status(order)
            except Exception as e:
                self.logger.error(f"更新订单状态失败: {e}")
                time.sleep(self.monitor_interval)
                continue

            # 检查订单状态
            if order.status == OrderStatus.FILLED:
                self.logger.info(
                    f"订单完全成交 - ID={order_id}, "
                    f"均价={order.average_price}, "
                    f"手续费={order.fee}"
                )
                # 从活跃订单中移除
                self.active_orders.pop(order_id, None)
                return True, "订单已完全成交"

            elif order.status == OrderStatus.CANCELED:
                self.logger.info(f"订单已取消: {order_id}")
                self.active_orders.pop(order_id, None)
                return False, "订单已取消"

            elif order.status == OrderStatus.REJECTED:
                self.logger.warning(f"订单被拒绝: {order_id} - {order.error_message}")
                self.active_orders.pop(order_id, None)
                return False, f"订单被拒绝: {order.error_message}"

            elif order.status == OrderStatus.FAILED:
                self.logger.error(f"订单失败: {order_id} - {order.error_message}")
                self.active_orders.pop(order_id, None)
                return False, f"订单失败: {order.error_message}"

            elif order.status == OrderStatus.PARTIAL_FILLED:
                fill_pct = order.fill_percent
                self.logger.info(
                    f"订单部分成交 - ID={order_id}, "
                    f"进度={fill_pct:.1f}% ({order.filled_size}/{order.size})"
                )

            # 等待下次检查
            time.sleep(self.monitor_interval)

    def modify_order(
        self,
        order_id: str,
        new_price: Optional[float] = None,
        new_size: Optional[float] = None
    ) -> OrderResult:
        """
        修改订单

        Args:
            order_id: 订单ID
            new_price: 新价格
            new_size: 新数量

        Returns:
            OrderResult: 修改结果
        """
        if order_id not in self.orders:
            return OrderResult(
                success=False,
                message=f"订单不存在: {order_id}"
            )

        order = self.orders[order_id]

        # 检查订单状态
        if not order.is_active:
            return OrderResult(
                success=False,
                message=f"订单状态不允许修改: {order.status.value}"
            )

        try:
            # 调用交易所API修改订单
            # 注意：Hyperliquid不支持直接修改订单，需要先取消后重新下单
            self.logger.info(f"修改订单 {order_id}: 价格={new_price}, 数量={new_size}")

            # 1. 取消原订单
            cancel_result = self.cancel_order(order_id)
            if not cancel_result.success:
                return OrderResult(
                    success=False,
                    message=f"取消原订单失败: {cancel_result.message}"
                )

            # 2. 创建新订单
            signal = {
                'action': order.side.value.upper(),
                'symbol': order.symbol,
                'entry_price': new_price if new_price else order.price,
                'position_size': new_size if new_size else order.size,
                'leverage': order.leverage,
                'stop_loss': order.metadata.get('stop_loss'),
                'take_profit': order.metadata.get('take_profit')
            }

            market_data = {
                'symbol': order.symbol,
                'last_price': new_price if new_price else order.price
            }

            # 3. 下新订单
            new_result = self.place_order(
                signal=signal,
                market_data=market_data,
                order_type=order.order_type,
                custom_price=new_price
            )

            if new_result.success:
                self.logger.info(f"订单修改成功: 旧ID={order_id}, 新ID={new_result.order.order_id}")

            return new_result

        except Exception as e:
            self.logger.error(f"修改订单失败: {e}", exc_info=True)
            return OrderResult(
                success=False,
                message=f"修改异常: {str(e)}",
                error_code="EXCEPTION"
            )

    def cancel_order(self, order_id: str) -> OrderResult:
        """
        取消订单

        Args:
            order_id: 订单ID

        Returns:
            OrderResult: 取消结果
        """
        if order_id not in self.orders:
            return OrderResult(
                success=False,
                message=f"订单不存在: {order_id}"
            )

        order = self.orders[order_id]

        # 检查订单状态
        if not order.is_active:
            return OrderResult(
                success=False,
                message=f"订单状态不允许取消: {order.status.value}",
                order=order
            )

        try:
            self.logger.info(f"取消订单: {order_id}")

            # 更新订单状态
            order.status = OrderStatus.CANCELING
            order.updated_at = datetime.utcnow()

            # 调用交易所API取消订单
            try:
                exchange_order_id = order.metadata.get('exchange_order_id', order.order_id)
                self.exchange.cancel_order(order.symbol, exchange_order_id)

                # 更新为已取消
                order.status = OrderStatus.CANCELED
                order.updated_at = datetime.utcnow()

                # 从活跃订单中移除
                self.active_orders.pop(order_id, None)

                self.logger.info(f"订单已取消: {order_id}")

                return OrderResult(
                    success=True,
                    order=order,
                    message="订单已取消"
                )

            except Exception as e:
                self.logger.error(f"调用交易所取消订单失败: {e}")
                order.status = OrderStatus.FAILED
                order.error_message = str(e)
                return OrderResult(
                    success=False,
                    order=order,
                    message=f"取消失败: {str(e)}"
                )

        except Exception as e:
            self.logger.error(f"取消订单异常: {e}", exc_info=True)
            return OrderResult(
                success=False,
                message=f"取消异常: {str(e)}",
                error_code="EXCEPTION"
            )

    def cancel_all_orders(self, symbol: Optional[str] = None) -> Dict[str, bool]:
        """
        取消所有订单或指定交易对的所有订单

        Args:
            symbol: 交易对（None则取消所有）

        Returns:
            Dict[order_id, success]: 取消结果
        """
        results = {}

        # 获取要取消的订单
        orders_to_cancel = []
        for order_id, order in self.active_orders.items():
            if symbol is None or order.symbol == symbol:
                orders_to_cancel.append(order_id)

        self.logger.info(f"批量取消订单: {len(orders_to_cancel)} 个")

        # 逐个取消
        for order_id in orders_to_cancel:
            result = self.cancel_order(order_id)
            results[order_id] = result.success

        success_count = sum(results.values())
        self.logger.info(f"取消结果: {success_count}/{len(orders_to_cancel)} 成功")

        return results

    def get_order(self, order_id: str) -> Optional[Order]:
        """获取订单"""
        return self.orders.get(order_id)

    def get_active_orders(self, symbol: Optional[str] = None) -> List[Order]:
        """
        获取活跃订单

        Args:
            symbol: 交易对过滤（None返回全部）

        Returns:
            List[Order]: 活跃订单列表
        """
        if symbol:
            return [
                order for order in self.active_orders.values()
                if order.symbol == symbol
            ]
        return list(self.active_orders.values())

    def get_order_history(
        self,
        symbol: Optional[str] = None,
        limit: int = 100
    ) -> List[Order]:
        """
        获取订单历史

        Args:
            symbol: 交易对过滤
            limit: 返回数量

        Returns:
            List[Order]: 订单列表（按时间倒序）
        """
        orders = list(self.orders.values())

        # 过滤交易对
        if symbol:
            orders = [o for o in orders if o.symbol == symbol]

        # 按创建时间倒序排序
        orders.sort(key=lambda x: x.created_at, reverse=True)

        return orders[:limit]

    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息

        Returns:
            统计字典
        """
        all_orders = list(self.orders.values())

        if not all_orders:
            return {
                'total_orders': 0,
                'active_orders': 0,
                'filled_orders': 0,
                'canceled_orders': 0,
                'failed_orders': 0,
                'success_rate': 0.0,
                'total_fees': 0.0
            }

        filled = [o for o in all_orders if o.status == OrderStatus.FILLED]
        canceled = [o for o in all_orders if o.status == OrderStatus.CANCELED]
        failed = [o for o in all_orders if o.status in [OrderStatus.REJECTED, OrderStatus.FAILED]]

        return {
            'total_orders': len(all_orders),
            'active_orders': len(self.active_orders),
            'filled_orders': len(filled),
            'canceled_orders': len(canceled),
            'failed_orders': len(failed),
            'success_rate': len(filled) / len(all_orders) * 100 if all_orders else 0,
            'total_fees': sum(o.fee for o in filled),
            'average_fill_time': self._calculate_average_fill_time(filled)
        }

    # ==================== 私有方法 ====================

    def _validate_signal(self, signal: Dict[str, Any]) -> bool:
        """验证信号完整性"""
        required_fields = ['action', 'symbol', 'entry_price', 'position_size']
        return all(field in signal for field in required_fields)

    def _determine_order_type(
        self,
        signal: Dict[str, Any],
        market_data: Dict[str, Any]
    ) -> OrderType:
        """
        确定订单类型

        根据信号和市场数据自动判断使用市价单还是限价单
        """
        entry_price = signal.get('entry_price')
        last_price = market_data.get('last_price', entry_price)

        # 如果入场价格与当前价格相差超过1%，使用限价单
        if abs(entry_price - last_price) / last_price > 0.01:
            return OrderType.LIMIT

        # 否则使用市价单快速成交
        return OrderType.MARKET

    def _create_order(
        self,
        signal: Dict[str, Any],
        order_type: OrderType,
        price: float,
        market_data: Dict[str, Any]
    ) -> Order:
        """创建订单对象"""
        client_order_id = self._generate_client_order_id()

        return Order(
            order_id=client_order_id,  # 初始使用客户端ID
            client_order_id=client_order_id,
            symbol=signal['symbol'],
            side=OrderSide.BUY if signal['action'].upper() == 'BUY' else OrderSide.SELL,
            order_type=order_type,
            size=signal['position_size'],
            price=price if order_type == OrderType.LIMIT else None,
            leverage=signal.get('leverage', 1),
            reduce_only=signal.get('reduce_only', False),
            metadata={
                'stop_loss': signal.get('stop_loss'),
                'take_profit': signal.get('take_profit'),
                'confidence': signal.get('confidence'),
                'strategy': signal.get('strategy'),
                'market_price': market_data.get('last_price')
            }
        )

    def _submit_order(self, order: Order) -> OrderResult:
        """
        提交订单到交易所

        Args:
            order: 订单对象

        Returns:
            OrderResult: 提交结果
        """
        try:
            # 根据订单类型调用不同的API
            if order.order_type == OrderType.MARKET:
                response = self._submit_market_order(order)
            elif order.order_type == OrderType.LIMIT:
                response = self._submit_limit_order(order)
            else:
                return OrderResult(
                    success=False,
                    message=f"不支持的订单类型: {order.order_type.value}"
                )

            # 解析响应
            if response.get('success'):
                # 更新订单信息
                order.order_id = response.get('order_id', order.client_order_id)
                order.status = OrderStatus.SUBMITTED
                order.submitted_at = datetime.utcnow()
                order.metadata['exchange_order_id'] = response.get('order_id')
                order.metadata['exchange_response'] = response

                return OrderResult(
                    success=True,
                    order=order,
                    message="订单已提交",
                    exchange_response=response
                )
            else:
                order.status = OrderStatus.REJECTED
                order.error_message = response.get('error', 'Unknown error')

                return OrderResult(
                    success=False,
                    order=order,
                    message=f"订单被拒绝: {order.error_message}",
                    exchange_response=response
                )

        except Exception as e:
            order.status = OrderStatus.FAILED
            order.error_message = str(e)

            return OrderResult(
                success=False,
                order=order,
                message=f"提交异常: {str(e)}",
                error_code="EXCEPTION"
            )

    def _submit_market_order(self, order: Order) -> Dict[str, Any]:
        """提交市价单"""
        return self.exchange.place_market_order(
            symbol=order.symbol,
            is_buy=(order.side == OrderSide.BUY),
            size=order.size,
            reduce_only=order.reduce_only
        )

    def _submit_limit_order(self, order: Order) -> Dict[str, Any]:
        """提交限价单"""
        return self.exchange.place_limit_order(
            symbol=order.symbol,
            is_buy=(order.side == OrderSide.BUY),
            size=order.size,
            price=order.price,
            reduce_only=order.reduce_only,
            time_in_force=order.time_in_force.value.upper()
        )

    def _update_order_status(self, order: Order) -> None:
        """
        更新订单状态（从交易所查询）

        Args:
            order: 订单对象
        """
        try:
            # 获取交易所订单ID
            exchange_order_id = order.metadata.get('exchange_order_id', order.order_id)

            # 查询订单状态
            order_info = self.exchange.get_order_status(order.symbol, exchange_order_id)

            if not order_info:
                return

            # 更新订单状态
            old_status = order.status

            # 解析交易所状态
            exchange_status = order_info.get('status', '').lower()
            if exchange_status in ['filled', 'closed']:
                order.status = OrderStatus.FILLED
                order.filled_at = datetime.utcnow()
            elif exchange_status in ['canceled', 'cancelled']:
                order.status = OrderStatus.CANCELED
            elif exchange_status == 'rejected':
                order.status = OrderStatus.REJECTED
            elif exchange_status in ['open', 'new']:
                order.status = OrderStatus.OPEN
            elif exchange_status == 'partially_filled':
                order.status = OrderStatus.PARTIAL_FILLED

            # 更新成交信息
            order.filled_size = order_info.get('filled_size', 0.0)
            order.average_price = order_info.get('average_price', 0.0)
            order.fee = order_info.get('fee', 0.0)
            order.updated_at = datetime.utcnow()

            # 记录状态变化
            if old_status != order.status:
                self.logger.info(
                    f"订单状态变化: {order.order_id} "
                    f"{old_status.value} -> {order.status.value}"
                )

        except Exception as e:
            self.logger.error(f"更新订单状态失败: {e}")
            raise

    def _calculate_average_fill_time(self, filled_orders: List[Order]) -> float:
        """计算平均成交时间（秒）"""
        if not filled_orders:
            return 0.0

        fill_times = []
        for order in filled_orders:
            if order.submitted_at and order.filled_at:
                delta = (order.filled_at - order.submitted_at).total_seconds()
                fill_times.append(delta)

        return sum(fill_times) / len(fill_times) if fill_times else 0.0
