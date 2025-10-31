"""
仓位管理系统
实现开平仓、加减仓、止损止盈自动执行和仓位追踪
"""

import logging
import time
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import threading


# ==================== 枚举类型 ====================

class PositionSide(Enum):
    """仓位方向"""
    LONG = "long"   # 多头
    SHORT = "short" # 空头


class PositionStatus(Enum):
    """仓位状态"""
    TESTING = "testing"     # 试仓中
    OPEN = "open"           # 开仓
    CLOSING = "closing"     # 平仓中
    CLOSED = "closed"       # 已平仓


# ==================== 高级策略数据类 ====================

@dataclass
class ScaleInLevel:
    """分批加仓级别"""
    percentage: float               # 加仓比例(相对于目标仓位的%)
    trigger_price: float            # 触发价格
    executed: bool = False          # 是否已执行
    executed_size: float = 0.0      # 已执行数量
    order_id: Optional[str] = None  # 订单ID


@dataclass
class TakeProfitLevel:
    """分批止盈级别"""
    percentage: float               # 平仓比例(相对于当前仓位的%)
    target_price: float             # 目标价格
    executed: bool = False          # 是否已执行
    executed_size: float = 0.0      # 已执行数量
    order_id: Optional[str] = None  # 订单ID


# ==================== 数据类 ====================

@dataclass
class Position:
    """仓位"""
    position_id: str                        # 仓位ID
    symbol: str                             # 交易对
    side: PositionSide                      # 方向
    size: float                             # 数量
    entry_price: float                      # 入场均价
    current_price: float                    # 当前价格
    leverage: int = 1                       # 杠杆

    # 止损止盈
    stop_loss: Optional[float] = None       # 止损价
    take_profit: Optional[float] = None     # 止盈价
    trailing_stop: Optional[float] = None   # 移动止损（百分比）

    # 高级策略 - 试仓
    is_test_position: bool = False          # 是否试仓
    test_size: Optional[float] = None       # 试仓数量
    test_start_time: Optional[datetime] = None  # 试仓开始时间
    test_duration_minutes: int = 10         # 试仓持续时间(分钟)
    test_profit_threshold: float = 2.0      # 试仓盈利阈值(%)
    target_size: Optional[float] = None     # 目标完整仓位

    # 高级策略 - 分批加仓
    scale_in_levels: List[ScaleInLevel] = field(default_factory=list)

    # 高级策略 - 分批止盈
    take_profit_levels: List[TakeProfitLevel] = field(default_factory=list)

    # 高级策略 - 追踪止损
    trailing_stop_activated: bool = False   # 追踪止损是否已激活
    trailing_stop_distance: Optional[float] = None  # 追踪距离(%)
    trailing_stop_activation_price: Optional[float] = None  # 激活价格
    highest_price: Optional[float] = None   # 最高价(用于追踪止损)
    lowest_price: Optional[float] = None    # 最低价(用于空头追踪止损)

    # 盈亏
    unrealized_pnl: float = 0.0             # 未实现盈亏
    unrealized_pnl_percent: float = 0.0     # 未实现盈亏百分比
    realized_pnl: float = 0.0               # 已实现盈亏

    # 费用
    entry_fee: float = 0.0                  # 入场手续费
    funding_fee: float = 0.0                # 资金费用

    # 状态
    status: PositionStatus = PositionStatus.OPEN

    # 时间
    opened_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    closed_at: Optional[datetime] = None

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)
    order_ids: List[str] = field(default_factory=list)  # 关联订单ID

    def __post_init__(self):
        """后处理"""
        if isinstance(self.side, str):
            self.side = PositionSide(self.side)
        if isinstance(self.status, str):
            self.status = PositionStatus(self.status)

    @property
    def is_long(self) -> bool:
        """是否多头"""
        return self.side == PositionSide.LONG

    @property
    def is_short(self) -> bool:
        """是否空头"""
        return self.side == PositionSide.SHORT

    @property
    def is_open(self) -> bool:
        """是否开仓"""
        return self.status == PositionStatus.OPEN

    @property
    def position_value(self) -> float:
        """仓位价值"""
        return self.size * self.current_price

    @property
    def margin_used(self) -> float:
        """使用保证金"""
        return self.position_value / self.leverage

    @property
    def liquidation_price(self) -> Optional[float]:
        """
        清算价格（简化计算）

        多头清算价: entry_price * (1 - 1/leverage)
        空头清算价: entry_price * (1 + 1/leverage)
        """
        if self.leverage <= 1:
            return None

        if self.is_long:
            return self.entry_price * (1 - 0.9 / self.leverage)
        else:
            return self.entry_price * (1 + 0.9 / self.leverage)

    @property
    def risk_reward_ratio(self) -> Optional[float]:
        """盈亏比"""
        if not self.stop_loss or not self.take_profit:
            return None

        risk = abs(self.entry_price - self.stop_loss)
        reward = abs(self.take_profit - self.entry_price)

        return reward / risk if risk > 0 else None

    def update_pnl(self, current_price: float) -> None:
        """
        更新盈亏

        Args:
            current_price: 当前价格
        """
        self.current_price = current_price

        # 计算未实现盈亏
        if self.is_long:
            pnl = (current_price - self.entry_price) * self.size
            pnl_percent = ((current_price / self.entry_price) - 1) * self.leverage * 100
        else:
            pnl = (self.entry_price - current_price) * self.size
            pnl_percent = ((self.entry_price / current_price) - 1) * self.leverage * 100

        self.unrealized_pnl = pnl
        self.unrealized_pnl_percent = pnl_percent
        self.updated_at = datetime.utcnow()

    def should_stop_loss(self) -> bool:
        """是否应该止损"""
        if not self.stop_loss:
            return False

        if self.is_long:
            return self.current_price <= self.stop_loss
        else:
            return self.current_price >= self.stop_loss

    def should_take_profit(self) -> bool:
        """是否应该止盈"""
        if not self.take_profit:
            return False

        if self.is_long:
            return self.current_price >= self.take_profit
        else:
            return self.current_price <= self.take_profit

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'position_id': self.position_id,
            'symbol': self.symbol,
            'side': self.side.value,
            'size': self.size,
            'entry_price': self.entry_price,
            'current_price': self.current_price,
            'leverage': self.leverage,
            'stop_loss': self.stop_loss,
            'take_profit': self.take_profit,
            'trailing_stop': self.trailing_stop,
            'unrealized_pnl': self.unrealized_pnl,
            'unrealized_pnl_percent': self.unrealized_pnl_percent,
            'realized_pnl': self.realized_pnl,
            'entry_fee': self.entry_fee,
            'funding_fee': self.funding_fee,
            'status': self.status.value,
            'position_value': self.position_value,
            'margin_used': self.margin_used,
            'liquidation_price': self.liquidation_price,
            'risk_reward_ratio': self.risk_reward_ratio,
            'opened_at': self.opened_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'closed_at': self.closed_at.isoformat() if self.closed_at else None,
            'metadata': self.metadata,
            'order_ids': self.order_ids
        }


@dataclass
class PositionResult:
    """仓位操作结果"""
    success: bool                           # 是否成功
    position: Optional[Position] = None     # 仓位对象
    message: str = ""                       # 消息
    order_id: Optional[str] = None          # 关联订单ID


# ==================== 仓位管理器 ====================

class PositionManager:
    """
    仓位管理器
    负责开平仓、加减仓、止损止盈自动执行和仓位追踪
    """

    def __init__(
        self,
        exchange_client: Any,
        order_manager: Any,
        risk_manager: Any,
        config: Dict[str, Any]
    ):
        """
        初始化仓位管理器

        Args:
            exchange_client: 交易所客户端
            order_manager: 订单管理器
            risk_manager: 风险管理器
            config: 配置字典
        """
        self.exchange = exchange_client
        self.order_manager = order_manager
        self.risk_manager = risk_manager
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 仓位簿
        self.positions: Dict[str, Position] = {}        # position_id -> Position
        self.symbol_positions: Dict[str, str] = {}      # symbol -> position_id

        # 配置参数
        self.enable_auto_sl_tp = config.get('enable_auto_sl_tp', True)  # 自动止损止盈
        self.check_interval = config.get('position_check_interval', 5.0)  # 检查间隔（秒）
        self.enable_trailing_stop = config.get('enable_trailing_stop', True)  # 移动止损

        # 监控线程
        self._monitor_thread = None
        self._monitor_running = False
        self._lock = threading.Lock()

        # 仓位ID计数器
        self._position_counter = 0

        self.logger.info("仓位管理器初始化完成")

    def start_monitoring(self) -> None:
        """启动仓位监控"""
        if self._monitor_running:
            self.logger.warning("仓位监控已在运行")
            return

        self._monitor_running = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )
        self._monitor_thread.start()
        self.logger.info("仓位监控已启动")

    def stop_monitoring(self) -> None:
        """停止仓位监控"""
        if not self._monitor_running:
            return

        self._monitor_running = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=10)
        self.logger.info("仓位监控已停止")

    def open_position(self, signal: Dict[str, Any]) -> PositionResult:
        """
        开仓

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
                    'trailing_stop': float (optional)
                }

        Returns:
            PositionResult: 开仓结果
        """
        try:
            symbol = signal['symbol']

            # 1. 检查是否已有仓位
            if symbol in self.symbol_positions:
                position_id = self.symbol_positions[symbol]
                existing_position = self.positions.get(position_id)
                if existing_position and existing_position.is_open:
                    return PositionResult(
                        success=False,
                        message=f"{symbol} 已有开仓，请先平仓或使用加仓功能"
                    )

            # 2. 获取市场数据
            market_data = self._get_market_data(symbol)
            if not market_data:
                return PositionResult(
                    success=False,
                    message=f"无法获取 {symbol} 市场数据"
                )

            # 3. 下单开仓
            self.logger.info(f"开仓 {symbol}: {signal['action']} 数量={signal['position_size']}")

            order_result = self.order_manager.place_order(signal, market_data)

            if not order_result.success:
                return PositionResult(
                    success=False,
                    message=f"开仓下单失败: {order_result.message}"
                )

            # 4. 监控订单成交
            order_id = order_result.order.order_id
            is_filled, monitor_msg = self.order_manager.monitor_order(order_id, timeout=60)

            if not is_filled:
                return PositionResult(
                    success=False,
                    message=f"开仓订单未成交: {monitor_msg}",
                    order_id=order_id
                )

            # 5. 创建仓位对象
            order = self.order_manager.get_order(order_id)
            position = self._create_position_from_order(order, signal)

            # 6. 保存仓位
            with self._lock:
                self.positions[position.position_id] = position
                self.symbol_positions[symbol] = position.position_id

            self.logger.info(
                f"开仓成功 - "
                f"ID={position.position_id}, "
                f"{position.symbol} {position.side.value.upper()} "
                f"数量={position.size}, "
                f"入场价={position.entry_price}, "
                f"杠杆={position.leverage}x"
            )

            return PositionResult(
                success=True,
                position=position,
                message="开仓成功",
                order_id=order_id
            )

        except Exception as e:
            self.logger.error(f"开仓失败: {e}", exc_info=True)
            return PositionResult(
                success=False,
                message=f"开仓异常: {str(e)}"
            )

    def close_position(
        self,
        symbol: str,
        reason: str = "手动平仓"
    ) -> PositionResult:
        """
        平仓

        Args:
            symbol: 交易对
            reason: 平仓原因

        Returns:
            PositionResult: 平仓结果
        """
        try:
            # 1. 获取仓位
            position = self.get_position(symbol)
            if not position:
                return PositionResult(
                    success=False,
                    message=f"{symbol} 没有开仓"
                )

            if not position.is_open:
                return PositionResult(
                    success=False,
                    message=f"{symbol} 仓位已关闭"
                )

            self.logger.info(f"平仓 {symbol}: 原因={reason}")

            # 2. 更新仓位状态
            position.status = PositionStatus.CLOSING
            position.updated_at = datetime.utcnow()

            # 3. 获取市场数据
            market_data = self._get_market_data(symbol)
            if not market_data:
                return PositionResult(
                    success=False,
                    position=position,
                    message=f"无法获取 {symbol} 市场数据"
                )

            # 4. 构造平仓信号（反向操作）
            close_signal = {
                'action': 'SELL' if position.is_long else 'BUY',
                'symbol': symbol,
                'entry_price': market_data['last_price'],
                'position_size': position.size,
                'leverage': position.leverage,
                'reduce_only': True  # 标记为只减仓
            }

            # 5. 下单平仓
            order_result = self.order_manager.place_order(close_signal, market_data)

            if not order_result.success:
                position.status = PositionStatus.OPEN  # 恢复状态
                return PositionResult(
                    success=False,
                    position=position,
                    message=f"平仓下单失败: {order_result.message}"
                )

            # 6. 监控订单成交
            order_id = order_result.order.order_id
            is_filled, monitor_msg = self.order_manager.monitor_order(order_id, timeout=60)

            if not is_filled:
                return PositionResult(
                    success=False,
                    position=position,
                    message=f"平仓订单未成交: {monitor_msg}",
                    order_id=order_id
                )

            # 7. 更新仓位为已关闭
            order = self.order_manager.get_order(order_id)
            position.status = PositionStatus.CLOSED
            position.closed_at = datetime.utcnow()
            position.realized_pnl = position.unrealized_pnl - position.entry_fee - order.fee
            position.metadata['close_reason'] = reason
            position.metadata['close_price'] = order.average_price
            position.metadata['close_order_id'] = order_id

            # 8. 从活跃仓位中移除
            with self._lock:
                self.symbol_positions.pop(symbol, None)

            # 9. 更新风险管理器盈亏
            self.risk_manager.update_daily_pnl(
                realized_pnl=position.realized_pnl,
                is_win=(position.realized_pnl > 0)
            )

            self.logger.info(
                f"平仓成功 - "
                f"{symbol} 盈亏=${position.realized_pnl:.2f} "
                f"({position.unrealized_pnl_percent:+.2f}%), "
                f"原因={reason}"
            )

            return PositionResult(
                success=True,
                position=position,
                message=f"平仓成功: {reason}",
                order_id=order_id
            )

        except Exception as e:
            self.logger.error(f"平仓失败: {e}", exc_info=True)
            return PositionResult(
                success=False,
                message=f"平仓异常: {str(e)}"
            )

    def add_to_position(
        self,
        symbol: str,
        size: float,
        price: Optional[float] = None
    ) -> PositionResult:
        """
        加仓

        Args:
            symbol: 交易对
            size: 加仓数量
            price: 价格（None使用市价）

        Returns:
            PositionResult: 加仓结果
        """
        try:
            # 1. 获取现有仓位
            position = self.get_position(symbol)
            if not position or not position.is_open:
                return PositionResult(
                    success=False,
                    message=f"{symbol} 没有开仓"
                )

            self.logger.info(f"加仓 {symbol}: 数量={size}")

            # 2. 获取市场数据
            market_data = self._get_market_data(symbol)

            # 3. 构造加仓信号（同向操作）
            add_signal = {
                'action': 'BUY' if position.is_long else 'SELL',
                'symbol': symbol,
                'entry_price': price or market_data['last_price'],
                'position_size': size,
                'leverage': position.leverage
            }

            # 4. 下单加仓
            order_result = self.order_manager.place_order(
                add_signal,
                market_data,
                custom_price=price
            )

            if not order_result.success:
                return PositionResult(
                    success=False,
                    position=position,
                    message=f"加仓下单失败: {order_result.message}"
                )

            # 5. 监控订单成交
            order_id = order_result.order.order_id
            is_filled, _ = self.order_manager.monitor_order(order_id, timeout=60)

            if not is_filled:
                return PositionResult(
                    success=False,
                    position=position,
                    message="加仓订单未成交",
                    order_id=order_id
                )

            # 6. 更新仓位（重新计算均价）
            order = self.order_manager.get_order(order_id)
            old_value = position.size * position.entry_price
            new_value = size * order.average_price
            total_size = position.size + size

            position.entry_price = (old_value + new_value) / total_size
            position.size = total_size
            position.entry_fee += order.fee
            position.order_ids.append(order_id)
            position.updated_at = datetime.utcnow()

            self.logger.info(
                f"加仓成功 - "
                f"{symbol} 新仓位={total_size}, "
                f"新均价={position.entry_price}"
            )

            return PositionResult(
                success=True,
                position=position,
                message="加仓成功",
                order_id=order_id
            )

        except Exception as e:
            self.logger.error(f"加仓失败: {e}", exc_info=True)
            return PositionResult(
                success=False,
                message=f"加仓异常: {str(e)}"
            )

    def reduce_position(
        self,
        symbol: str,
        size: float,
        price: Optional[float] = None
    ) -> PositionResult:
        """
        减仓

        Args:
            symbol: 交易对
            size: 减仓数量
            price: 价格（None使用市价）

        Returns:
            PositionResult: 减仓结果
        """
        try:
            # 1. 获取现有仓位
            position = self.get_position(symbol)
            if not position or not position.is_open:
                return PositionResult(
                    success=False,
                    message=f"{symbol} 没有开仓"
                )

            # 2. 检查减仓数量
            if size >= position.size:
                # 如果减仓数量>=仓位，直接平仓
                return self.close_position(symbol, reason="减仓（全部）")

            self.logger.info(f"减仓 {symbol}: 数量={size}")

            # 3. 获取市场数据
            market_data = self._get_market_data(symbol)

            # 4. 构造减仓信号（反向操作，标记reduce_only）
            reduce_signal = {
                'action': 'SELL' if position.is_long else 'BUY',
                'symbol': symbol,
                'entry_price': price or market_data['last_price'],
                'position_size': size,
                'leverage': position.leverage,
                'reduce_only': True
            }

            # 5. 下单减仓
            order_result = self.order_manager.place_order(
                reduce_signal,
                market_data,
                custom_price=price
            )

            if not order_result.success:
                return PositionResult(
                    success=False,
                    position=position,
                    message=f"减仓下单失败: {order_result.message}"
                )

            # 6. 监控订单成交
            order_id = order_result.order.order_id
            is_filled, _ = self.order_manager.monitor_order(order_id, timeout=60)

            if not is_filled:
                return PositionResult(
                    success=False,
                    position=position,
                    message="减仓订单未成交",
                    order_id=order_id
                )

            # 7. 更新仓位
            order = self.order_manager.get_order(order_id)
            position.size -= size

            # 计算已实现盈亏
            if position.is_long:
                partial_pnl = (order.average_price - position.entry_price) * size
            else:
                partial_pnl = (position.entry_price - order.average_price) * size

            position.realized_pnl += partial_pnl - order.fee
            position.order_ids.append(order_id)
            position.updated_at = datetime.utcnow()

            self.logger.info(
                f"减仓成功 - "
                f"{symbol} 剩余仓位={position.size}, "
                f"本次盈亏=${partial_pnl:.2f}"
            )

            # 8. 更新风险管理器盈亏
            self.risk_manager.update_daily_pnl(
                realized_pnl=partial_pnl,
                is_win=(partial_pnl > 0)
            )

            return PositionResult(
                success=True,
                position=position,
                message="减仓成功",
                order_id=order_id
            )

        except Exception as e:
            self.logger.error(f"减仓失败: {e}", exc_info=True)
            return PositionResult(
                success=False,
                message=f"减仓异常: {str(e)}"
            )

    def check_stop_loss(
        self,
        positions: Optional[List[Position]] = None,
        current_prices: Optional[Dict[str, float]] = None
    ) -> List[PositionResult]:
        """
        检查止损

        Args:
            positions: 仓位列表（None检查全部）
            current_prices: 当前价格字典 {symbol: price}

        Returns:
            List[PositionResult]: 触发止损的平仓结果列表
        """
        results = []

        # 获取要检查的仓位
        positions = positions or self.get_open_positions()

        for position in positions:
            try:
                # 获取当前价格
                if current_prices and position.symbol in current_prices:
                    current_price = current_prices[position.symbol]
                else:
                    market_data = self._get_market_data(position.symbol)
                    current_price = market_data['last_price']

                # 更新盈亏
                position.update_pnl(current_price)

                # 检查是否触发止损
                if position.should_stop_loss():
                    self.logger.warning(
                        f"触发止损 - {position.symbol} "
                        f"当前价=${current_price}, "
                        f"止损价=${position.stop_loss}, "
                        f"亏损={position.unrealized_pnl_percent:.2f}%"
                    )

                    # 执行平仓
                    result = self.close_position(position.symbol, reason="触发止损")
                    results.append(result)

            except Exception as e:
                self.logger.error(f"检查止损失败 {position.symbol}: {e}")

        return results

    def check_take_profit(
        self,
        positions: Optional[List[Position]] = None,
        current_prices: Optional[Dict[str, float]] = None
    ) -> List[PositionResult]:
        """
        检查止盈

        Args:
            positions: 仓位列表（None检查全部）
            current_prices: 当前价格字典 {symbol: price}

        Returns:
            List[PositionResult]: 触发止盈的平仓结果列表
        """
        results = []

        # 获取要检查的仓位
        positions = positions or self.get_open_positions()

        for position in positions:
            try:
                # 获取当前价格
                if current_prices and position.symbol in current_prices:
                    current_price = current_prices[position.symbol]
                else:
                    market_data = self._get_market_data(position.symbol)
                    current_price = market_data['last_price']

                # 更新盈亏
                position.update_pnl(current_price)

                # 检查是否触发止盈
                if position.should_take_profit():
                    self.logger.info(
                        f"触发止盈 - {position.symbol} "
                        f"当前价=${current_price}, "
                        f"止盈价=${position.take_profit}, "
                        f"盈利={position.unrealized_pnl_percent:.2f}%"
                    )

                    # 执行平仓
                    result = self.close_position(position.symbol, reason="触发止盈")
                    results.append(result)

            except Exception as e:
                self.logger.error(f"检查止盈失败 {position.symbol}: {e}")

        return results

    # ==================== 高级策略方法 ====================

    def open_test_position(
        self,
        signal: Dict[str, Any],
        test_percentage: float = 3.0,
        test_duration_minutes: int = 10,
        profit_threshold: float = 2.0
    ) -> PositionResult:
        """
        开启试仓策略

        Args:
            signal: 交易信号
            test_percentage: 试仓资金比例(%)
            test_duration_minutes: 试仓观察时间(分钟)
            profit_threshold: 盈利阈值(%),超过则继续加仓

        Returns:
            PositionResult: 试仓结果
        """
        try:
            symbol = signal['symbol']

            self.logger.info(
                f"开启试仓 - {symbol}, "
                f"资金比例={test_percentage}%, "
                f"观察时长={test_duration_minutes}分钟, "
                f"阈值={profit_threshold}%"
            )

            # 1. 计算试仓大小
            account_state = self.exchange.get_account_state()
            balance = account_state.equity
            entry_price = signal['entry_price']

            test_value = balance * (test_percentage / 100.0)
            test_size = test_value / entry_price

            # 2. 创建试仓信号
            test_signal = signal.copy()
            test_signal['position_size'] = test_size
            test_signal['_is_test_position'] = True
            test_signal['_test_percentage'] = test_percentage
            test_signal['_test_duration_minutes'] = test_duration_minutes
            test_signal['_profit_threshold'] = profit_threshold

            # 3. 开仓
            result = self.open_position(test_signal)

            if result.success and result.position:
                # 标记为试仓
                position = result.position
                position.is_test_position = True
                position.status = PositionStatus.TESTING
                position.test_size = test_size
                position.test_start_time = datetime.utcnow()
                position.test_duration_minutes = test_duration_minutes
                position.test_profit_threshold = profit_threshold
                position.target_size = signal.get('position_size', test_size)

                self.logger.info(
                    f"试仓开启成功 - {symbol}, "
                    f"试仓={test_size:.4f}, "
                    f"目标={position.target_size:.4f}"
                )

            return result

        except Exception as e:
            self.logger.error(f"开启试仓失败: {e}", exc_info=True)
            return PositionResult(
                success=False,
                message=f"开启试仓异常: {str(e)}"
            )

    def setup_scale_in_levels(
        self,
        symbol: str,
        base_price: float,
        levels: List[Tuple[float, float]]
    ) -> bool:
        """
        设置分批加仓级别

        Args:
            symbol: 交易对
            base_price: 基准价格
            levels: 加仓级别列表 [(加仓比例%, 回撤%)]
                例如: [(30, 2), (30, 4), (20, 6), (20, 8)]
                表示: 回撤2%加仓30%, 回撤4%加仓30%...

        Returns:
            是否设置成功
        """
        try:
            position = self.get_position(symbol)
            if not position:
                self.logger.error(f"{symbol} 没有持仓,无法设置加仓")
                return False

            position.scale_in_levels = []

            for percentage, pullback in levels:
                # 计算触发价格
                if position.is_long:
                    trigger_price = base_price * (1 - pullback / 100.0)
                else:
                    trigger_price = base_price * (1 + pullback / 100.0)

                level = ScaleInLevel(
                    percentage=percentage,
                    trigger_price=trigger_price
                )
                position.scale_in_levels.append(level)

            self.logger.info(
                f"分批加仓已设置 - {symbol}, "
                f"{len(levels)}个级别, "
                f"基准价=${base_price:.2f}"
            )

            return True

        except Exception as e:
            self.logger.error(f"设置分批加仓失败: {e}", exc_info=True)
            return False

    def setup_take_profit_levels(
        self,
        symbol: str,
        levels: List[Tuple[float, float]]
    ) -> bool:
        """
        设置分批止盈级别

        Args:
            symbol: 交易对
            levels: 止盈级别列表 [(平仓比例%, 涨幅%)]
                例如: [(25, 5), (30, 10), (25, 15), (20, 20)]
                表示: 涨5%平25%, 涨10%平30%...

        Returns:
            是否设置成功
        """
        try:
            position = self.get_position(symbol)
            if not position:
                self.logger.error(f"{symbol} 没有持仓,无法设置止盈")
                return False

            position.take_profit_levels = []
            entry_price = position.entry_price

            for percentage, gain in levels:
                # 计算目标价格
                if position.is_long:
                    target_price = entry_price * (1 + gain / 100.0)
                else:
                    target_price = entry_price * (1 - gain / 100.0)

                level = TakeProfitLevel(
                    percentage=percentage,
                    target_price=target_price
                )
                position.take_profit_levels.append(level)

            self.logger.info(
                f"分批止盈已设置 - {symbol}, "
                f"{len(levels)}个级别, "
                f"入场价=${entry_price:.2f}"
            )

            return True

        except Exception as e:
            self.logger.error(f"设置分批止盈失败: {e}", exc_info=True)
            return False

    def setup_trailing_stop(
        self,
        symbol: str,
        trailing_distance: float = 3.0,
        activation_gain: float = 5.0
    ) -> bool:
        """
        设置追踪止损

        Args:
            symbol: 交易对
            trailing_distance: 追踪距离(%)
            activation_gain: 激活盈利阈值(%)

        Returns:
            是否设置成功
        """
        try:
            position = self.get_position(symbol)
            if not position:
                self.logger.error(f"{symbol} 没有持仓,无法设置追踪止损")
                return False

            entry_price = position.entry_price

            # 计算激活价格
            if position.is_long:
                activation_price = entry_price * (1 + activation_gain / 100.0)
            else:
                activation_price = entry_price * (1 - activation_gain / 100.0)

            position.trailing_stop_distance = trailing_distance
            position.trailing_stop_activation_price = activation_price
            position.highest_price = position.current_price
            position.lowest_price = position.current_price

            self.logger.info(
                f"追踪止损已设置 - {symbol}, "
                f"距离={trailing_distance}%, "
                f"激活价=${activation_price:.2f}"
            )

            return True

        except Exception as e:
            self.logger.error(f"设置追踪止损失败: {e}", exc_info=True)
            return False

    def _evaluate_test_position(self, position: Position) -> Optional[str]:
        """
        评估试仓结果

        Args:
            position: 试仓仓位

        Returns:
            决策: "continue"(继续加仓) / "close"(平仓退出) / None(继续观察)
        """
        if not position.is_test_position or not position.test_start_time:
            return None

        elapsed = (datetime.utcnow() - position.test_start_time).total_seconds() / 60.0
        pnl_percent = position.unrealized_pnl_percent

        # 盈利达到阈值,立即继续
        if pnl_percent >= position.test_profit_threshold:
            self.logger.info(
                f"✅ 试仓成功 - {position.symbol}, "
                f"盈利={pnl_percent:.2f}%, "
                f"阈值={position.test_profit_threshold}%"
            )
            return "continue"

        # 时间到,检查最终结果
        if elapsed >= position.test_duration_minutes:
            if pnl_percent > 0:
                self.logger.info(
                    f"✅ 试仓通过 - {position.symbol}, "
                    f"盈利={pnl_percent:.2f}%"
                )
                return "continue"
            else:
                self.logger.warning(
                    f"❌ 试仓失败 - {position.symbol}, "
                    f"亏损={pnl_percent:.2f}%"
                )
                return "close"

        return None

    def _check_scale_in_triggers(self, position: Position, current_price: float) -> None:
        """检查分批加仓触发"""
        if not position.scale_in_levels:
            return

        for level in position.scale_in_levels:
            if level.executed:
                continue

            # 检查是否达到触发价格
            should_trigger = False
            if position.is_long:
                should_trigger = current_price <= level.trigger_price
            else:
                should_trigger = current_price >= level.trigger_price

            if should_trigger:
                try:
                    # 计算加仓数量
                    target_size = position.target_size or position.size
                    add_size = target_size * (level.percentage / 100.0)

                    self.logger.info(
                        f"🔺 触发加仓 - {position.symbol}, "
                        f"比例={level.percentage}%, "
                        f"触发价=${level.trigger_price:.2f}, "
                        f"当前价=${current_price:.2f}"
                    )

                    # 执行加仓
                    result = self.add_to_position(position.symbol, add_size)

                    if result.success:
                        level.executed = True
                        level.executed_size = add_size
                        level.order_id = result.order_id

                        self.logger.info(
                            f"✅ 加仓成功 - {position.symbol}, "
                            f"数量={add_size:.4f}"
                        )

                except Exception as e:
                    self.logger.error(f"执行加仓失败 {position.symbol}: {e}")

    def _check_take_profit_level_triggers(self, position: Position, current_price: float) -> None:
        """检查分批止盈触发"""
        if not position.take_profit_levels:
            return

        for level in position.take_profit_levels:
            if level.executed:
                continue

            # 检查是否达到目标价格
            should_trigger = False
            if position.is_long:
                should_trigger = current_price >= level.target_price
            else:
                should_trigger = current_price <= level.target_price

            if should_trigger:
                try:
                    # 计算平仓数量
                    close_size = position.size * (level.percentage / 100.0)

                    self.logger.info(
                        f"💰 触发止盈 - {position.symbol}, "
                        f"比例={level.percentage}%, "
                        f"目标价=${level.target_price:.2f}, "
                        f"当前价=${current_price:.2f}"
                    )

                    # 执行部分平仓
                    result = self.reduce_position(position.symbol, close_size)

                    if result.success:
                        level.executed = True
                        level.executed_size = close_size
                        level.order_id = result.order_id

                        self.logger.info(
                            f"✅ 止盈成功 - {position.symbol}, "
                            f"平仓={close_size:.4f}"
                        )

                except Exception as e:
                    self.logger.error(f"执行止盈失败 {position.symbol}: {e}")

    def _check_trailing_stop_trigger(self, position: Position, current_price: float) -> None:
        """检查追踪止损触发"""
        if not position.trailing_stop_distance or not position.trailing_stop_activation_price:
            return

        # 更新最高/最低价
        if position.is_long:
            if position.highest_price is None or current_price > position.highest_price:
                position.highest_price = current_price

            # 检查是否激活
            if current_price >= position.trailing_stop_activation_price:
                if not position.trailing_stop_activated:
                    position.trailing_stop_activated = True
                    self.logger.info(
                        f"🎯 追踪止损已激活 - {position.symbol}, "
                        f"激活价=${position.trailing_stop_activation_price:.2f}"
                    )

                # 计算追踪止损价
                stop_price = position.highest_price * (1 - position.trailing_stop_distance / 100.0)

                # 检查是否触发
                if current_price <= stop_price:
                    self.logger.info(
                        f"🛑 追踪止损触发 - {position.symbol}, "
                        f"最高价=${position.highest_price:.2f}, "
                        f"当前价=${current_price:.2f}, "
                        f"止损价=${stop_price:.2f}"
                    )
                    self.close_position(position.symbol, reason="追踪止损触发")

        else:  # 空头
            if position.lowest_price is None or current_price < position.lowest_price:
                position.lowest_price = current_price

            # 检查是否激活
            if current_price <= position.trailing_stop_activation_price:
                if not position.trailing_stop_activated:
                    position.trailing_stop_activated = True
                    self.logger.info(
                        f"🎯 追踪止损已激活 - {position.symbol}, "
                        f"激活价=${position.trailing_stop_activation_price:.2f}"
                    )

                # 计算追踪止损价
                stop_price = position.lowest_price * (1 + position.trailing_stop_distance / 100.0)

                # 检查是否触发
                if current_price >= stop_price:
                    self.logger.info(
                        f"🛑 追踪止损触发 - {position.symbol}, "
                        f"最低价=${position.lowest_price:.2f}, "
                        f"当前价=${current_price:.2f}, "
                        f"止损价=${stop_price:.2f}"
                    )
                    self.close_position(position.symbol, reason="追踪止损触发")

    def sync_positions(self) -> Tuple[int, int]:
        """
        同步持仓状态（从交易所）

        Returns:
            (synced_count, error_count): 同步数量和错误数量
        """
        try:
            self.logger.info("开始同步持仓状态...")

            # 从交易所获取所有持仓
            exchange_positions = self.exchange.get_all_positions()

            synced = 0
            errors = 0

            with self._lock:
                # 同步每个仓位
                for ex_pos in exchange_positions:
                    try:
                        symbol = ex_pos.get('symbol')
                        size = ex_pos.get('size', 0)

                        # 如果交易所没有仓位，但本地有，则标记为已关闭
                        if size == 0 and symbol in self.symbol_positions:
                            position_id = self.symbol_positions[symbol]
                            position = self.positions.get(position_id)
                            if position and position.is_open:
                                position.status = PositionStatus.CLOSED
                                position.closed_at = datetime.utcnow()
                                self.symbol_positions.pop(symbol, None)
                                self.logger.info(f"同步: {symbol} 已平仓")

                        # 如果交易所有仓位，但本地没有，则创建
                        elif size > 0 and symbol not in self.symbol_positions:
                            position = self._create_position_from_exchange(ex_pos)
                            self.positions[position.position_id] = position
                            self.symbol_positions[symbol] = position.position_id
                            self.logger.info(f"同步: {symbol} 新仓位")

                        # 如果都有，则更新数据
                        elif size > 0 and symbol in self.symbol_positions:
                            position_id = self.symbol_positions[symbol]
                            position = self.positions.get(position_id)
                            if position:
                                self._update_position_from_exchange(position, ex_pos)

                        synced += 1

                    except Exception as e:
                        self.logger.error(f"同步单个仓位失败: {e}")
                        errors += 1

            self.logger.info(f"持仓同步完成: 同步={synced}, 错误={errors}")
            return synced, errors

        except Exception as e:
            self.logger.error(f"同步持仓失败: {e}", exc_info=True)
            return 0, 1

    def get_position(self, symbol: str) -> Optional[Position]:
        """获取仓位"""
        position_id = self.symbol_positions.get(symbol)
        if position_id:
            return self.positions.get(position_id)
        return None

    def get_open_positions(self) -> List[Position]:
        """获取所有开仓"""
        return [
            position for position in self.positions.values()
            if position.is_open
        ]

    def get_position_by_id(self, position_id: str) -> Optional[Position]:
        """根据ID获取仓位"""
        return self.positions.get(position_id)

    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息

        Returns:
            统计字典
        """
        all_positions = list(self.positions.values())
        open_positions = self.get_open_positions()
        closed_positions = [p for p in all_positions if p.status == PositionStatus.CLOSED]

        if not all_positions:
            return {
                'total_positions': 0,
                'open_positions': 0,
                'closed_positions': 0,
                'total_realized_pnl': 0.0,
                'total_unrealized_pnl': 0.0,
                'win_count': 0,
                'loss_count': 0,
                'win_rate': 0.0
            }

        # 计算统计
        total_realized_pnl = sum(p.realized_pnl for p in closed_positions)
        total_unrealized_pnl = sum(p.unrealized_pnl for p in open_positions)
        win_count = len([p for p in closed_positions if p.realized_pnl > 0])
        loss_count = len([p for p in closed_positions if p.realized_pnl <= 0])

        return {
            'total_positions': len(all_positions),
            'open_positions': len(open_positions),
            'closed_positions': len(closed_positions),
            'total_realized_pnl': total_realized_pnl,
            'total_unrealized_pnl': total_unrealized_pnl,
            'total_pnl': total_realized_pnl + total_unrealized_pnl,
            'win_count': win_count,
            'loss_count': loss_count,
            'win_rate': (win_count / len(closed_positions) * 100) if closed_positions else 0.0,
            'average_win': sum(p.realized_pnl for p in closed_positions if p.realized_pnl > 0) / win_count if win_count else 0,
            'average_loss': sum(p.realized_pnl for p in closed_positions if p.realized_pnl <= 0) / loss_count if loss_count else 0
        }

    # ==================== 私有方法 ====================

    def _generate_position_id(self) -> str:
        """生成仓位ID"""
        with self._lock:
            self._position_counter += 1
            timestamp = int(time.time() * 1000)
            return f"POS_{timestamp}_{self._position_counter}"

    def _get_market_data(self, symbol: str) -> Dict[str, Any]:
        """获取市场数据"""
        try:
            ticker = self.exchange.get_ticker(symbol)
            return {
                'symbol': symbol,
                'last_price': ticker.get('last', 0),
                'bid': ticker.get('bid', 0),
                'ask': ticker.get('ask', 0),
                'volume_24h': ticker.get('volume_24h', 0)
            }
        except Exception as e:
            self.logger.error(f"获取市场数据失败 {symbol}: {e}")
            return {}

    def _create_position_from_order(
        self,
        order: Any,
        signal: Dict[str, Any]
    ) -> Position:
        """根据订单创建仓位"""
        position_id = self._generate_position_id()

        return Position(
            position_id=position_id,
            symbol=order.symbol,
            side=PositionSide.LONG if order.side.value == 'buy' else PositionSide.SHORT,
            size=order.filled_size,
            entry_price=order.average_price,
            current_price=order.average_price,
            leverage=order.leverage,
            stop_loss=signal.get('stop_loss'),
            take_profit=signal.get('take_profit'),
            trailing_stop=signal.get('trailing_stop'),
            entry_fee=order.fee,
            order_ids=[order.order_id],
            metadata={
                'signal': signal,
                'entry_order_id': order.order_id
            }
        )

    def _create_position_from_exchange(self, ex_pos: Dict[str, Any]) -> Position:
        """根据交易所数据创建仓位"""
        position_id = self._generate_position_id()

        return Position(
            position_id=position_id,
            symbol=ex_pos['symbol'],
            side=PositionSide.LONG if ex_pos['side'] == 'long' else PositionSide.SHORT,
            size=ex_pos['size'],
            entry_price=ex_pos['entry_price'],
            current_price=ex_pos['current_price'],
            leverage=ex_pos.get('leverage', 1),
            unrealized_pnl=ex_pos.get('unrealized_pnl', 0),
            metadata={'synced_from_exchange': True}
        )

    def _update_position_from_exchange(
        self,
        position: Position,
        ex_pos: Dict[str, Any]
    ) -> None:
        """根据交易所数据更新仓位"""
        position.size = ex_pos['size']
        position.current_price = ex_pos['current_price']
        position.unrealized_pnl = ex_pos.get('unrealized_pnl', 0)
        position.funding_fee = ex_pos.get('funding_fee', 0)
        position.updated_at = datetime.utcnow()

    def _monitor_loop(self) -> None:
        """监控循环（后台线程）"""
        self.logger.info("仓位监控循环启动")

        while self._monitor_running:
            try:
                # 检查是否启用自动止损止盈
                if not self.enable_auto_sl_tp:
                    time.sleep(self.check_interval)
                    continue

                # 获取开仓列表(包括试仓)
                all_positions = [p for p in self.positions.values() if p.is_open or p.status == PositionStatus.TESTING]

                if not all_positions:
                    time.sleep(self.check_interval)
                    continue

                # 遍历每个仓位进行检查
                for position in all_positions:
                    try:
                        # 获取当前价格
                        market_data = self._get_market_data(position.symbol)
                        current_price = market_data.get('last_price', 0)

                        if current_price == 0:
                            continue

                        # 更新盈亏
                        position.update_pnl(current_price)

                        # 1. 试仓评估
                        if position.status == PositionStatus.TESTING:
                            decision = self._evaluate_test_position(position)
                            if decision == "continue":
                                # 试仓成功,转为正常仓位
                                position.status = PositionStatus.OPEN
                                position.is_test_position = False
                                self.logger.info(f"试仓转为正式仓位 - {position.symbol}")
                            elif decision == "close":
                                # 试仓失败,平仓
                                self.close_position(position.symbol, reason="试仓失败")
                                continue

                        # 2. 分批加仓检查
                        if position.scale_in_levels:
                            self._check_scale_in_triggers(position, current_price)

                        # 3. 分批止盈检查
                        if position.take_profit_levels:
                            self._check_take_profit_level_triggers(position, current_price)

                        # 4. 追踪止损检查
                        if position.trailing_stop_distance:
                            self._check_trailing_stop_trigger(position, current_price)

                    except Exception as e:
                        self.logger.error(f"检查仓位 {position.symbol} 失败: {e}")

                # 5. 检查传统止损
                open_positions = self.get_open_positions()
                sl_results = self.check_stop_loss(open_positions)
                if sl_results:
                    self.logger.info(f"自动止损: {len(sl_results)} 个仓位")

                # 6. 检查传统止盈
                tp_results = self.check_take_profit(open_positions)
                if tp_results:
                    self.logger.info(f"自动止盈: {len(tp_results)} 个仓位")

                # 等待下次检查
                time.sleep(self.check_interval)

            except Exception as e:
                self.logger.error(f"监控循环异常: {e}", exc_info=True)
                time.sleep(self.check_interval)

        self.logger.info("仓位监控循环结束")
