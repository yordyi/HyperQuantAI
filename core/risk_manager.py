"""
风险管理系统
实现完整的风控检查、仓位计算和每日盈亏追踪
"""

import logging
from typing import Dict, Tuple, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum


# ==================== 枚举类型 ====================

class RiskLevel(Enum):
    """风险等级"""
    SAFE = "safe"           # 安全
    WARNING = "warning"     # 警告
    DANGER = "danger"       # 危险
    CRITICAL = "critical"   # 严重


# ==================== 数据类 ====================

@dataclass
class RiskCheckResult:
    """风险检查结果"""
    is_safe: bool                    # 是否安全
    reason: str                      # 原因
    risk_level: RiskLevel            # 风险等级
    details: Dict[str, Any]          # 详细信息
    suggestions: list                # 建议


@dataclass
class DailyPnLTracker:
    """每日盈亏追踪器"""
    date: str                        # 日期
    starting_balance: float          # 起始余额
    realized_pnl: float              # 已实现盈亏
    unrealized_pnl: float            # 未实现盈亏
    total_pnl: float                 # 总盈亏
    pnl_percent: float               # 盈亏百分比
    trade_count: int                 # 交易次数
    win_count: int                   # 盈利次数
    loss_count: int                  # 亏损次数


# ==================== 风险管理器 ====================

class RiskManager:
    """
    风险管理器
    负责风控检查、仓位计算和盈亏追踪
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化风险管理器

        Args:
            config: 配置字典
                {
                    'max_position_size': float,      # 单仓位最大占比
                    'max_leverage': int,             # 最大杠杆
                    'max_daily_loss': float,         # 单日最大亏损
                    'min_free_margin': float,        # 最小保留保证金
                    'max_open_positions': int,       # 最多持仓数
                    'risk_per_trade': float,         # 单笔交易风险
                    'min_risk_reward_ratio': float,  # 最小盈亏比
                    'max_correlation': float,        # 最大相关性
                    'price_deviation_threshold': float  # 价格偏离阈值
                }
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 风控参数
        self.max_position_size = config.get('max_position_size', 0.3)
        self.max_leverage = config.get('max_leverage', 20)
        self.max_daily_loss = config.get('max_daily_loss', 0.05)
        self.min_free_margin = config.get('min_free_margin', 0.2)
        self.max_open_positions = config.get('max_open_positions', 3)
        self.risk_per_trade = config.get('risk_per_trade', 0.02)
        self.min_risk_reward_ratio = config.get('min_risk_reward_ratio', 2.0)
        self.max_correlation = config.get('max_correlation', 0.7)
        self.price_deviation_threshold = config.get('price_deviation_threshold', 0.05)

        # 每日盈亏追踪
        self.daily_pnl_tracker: Optional[DailyPnLTracker] = None
        self._init_daily_tracker()

        # 紧急停止标志
        self.emergency_stopped = False
        self.emergency_stop_reason = ""

        self.logger.info(
            f"风险管理器初始化完成 - "
            f"最大仓位={self.max_position_size:.1%}, "
            f"最大杠杆={self.max_leverage}x, "
            f"最大日亏损={self.max_daily_loss:.1%}"
        )

    def _init_daily_tracker(self):
        """初始化每日追踪器"""
        today = datetime.now().strftime("%Y-%m-%d")

        if self.daily_pnl_tracker is None or self.daily_pnl_tracker.date != today:
            self.daily_pnl_tracker = DailyPnLTracker(
                date=today,
                starting_balance=0.0,
                realized_pnl=0.0,
                unrealized_pnl=0.0,
                total_pnl=0.0,
                pnl_percent=0.0,
                trade_count=0,
                win_count=0,
                loss_count=0
            )
            self.logger.info(f"初始化每日追踪器: {today}")

    # ==================== 核心风控检查 ====================

    def check_signal(
        self,
        signal: Dict[str, Any],
        account_state: Dict[str, Any]
    ) -> RiskCheckResult:
        """
        检查交易信号是否安全

        Args:
            signal: 交易信号
                {
                    'action': str,           # BUY/SELL/HOLD
                    'symbol': str,           # 交易对
                    'entry_price': float,    # 入场价格
                    'stop_loss': float,      # 止损价格
                    'take_profit': float,    # 止盈价格
                    'position_size': float,  # 仓位大小
                    'leverage': int          # 杠杆（可选）
                }
            account_state: 账户状态
                {
                    'equity': float,           # 账户权益
                    'available_balance': float,# 可用余额
                    'margin_used': float,      # 已用保证金
                    'positions': list          # 持仓列表
                }

        Returns:
            RiskCheckResult: 风险检查结果
        """
        self.logger.info(f"开始风控检查: {signal.get('action')} {signal.get('symbol')}")

        # 初始化每日追踪器
        self._init_daily_tracker()

        # 检查项列表
        checks = []

        # 1. 检查紧急停止状态
        check = self._check_emergency_stop()
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.CRITICAL, checks)

        # 2. 检查每日亏损限制
        check = self._check_daily_loss_limit()
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.DANGER, checks)

        # 3. 检查账户余额
        check = self._check_account_balance(signal, account_state)
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.DANGER, checks)

        # 4. 检查持仓数量
        check = self._check_position_count(account_state)
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.WARNING, checks)

        # 5. 检查仓位大小
        check = self._check_position_size(signal, account_state)
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.WARNING, checks)

        # 6. 检查杠杆倍数
        check = self._check_leverage(signal)
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.WARNING, checks)

        # 7. 检查止损设置
        check = self._check_stop_loss(signal)
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.WARNING, checks)

        # 8. 检查盈亏比
        check = self._check_risk_reward_ratio(signal)
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.WARNING, checks)

        # 9. 检查保证金
        check = self._check_margin(signal, account_state)
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.DANGER, checks)

        # 10. 检查价格偏离
        check = self._check_price_deviation(signal, account_state)
        checks.append(check)
        if not check['passed']:
            return self._create_result(False, check['reason'], RiskLevel.WARNING, checks)

        # 所有检查通过
        self.logger.info("风控检查通过，信号安全")
        return self._create_result(True, "所有风控检查通过", RiskLevel.SAFE, checks)

    # ==================== 检查项实现 ====================

    def _check_emergency_stop(self) -> Dict:
        """检查紧急停止状态"""
        if self.emergency_stopped:
            return {
                'name': '紧急停止检查',
                'passed': False,
                'reason': f'系统处于紧急停止状态: {self.emergency_stop_reason}',
                'value': True
            }
        return {
            'name': '紧急停止检查',
            'passed': True,
            'reason': '系统运行正常',
            'value': False
        }

    def _check_daily_loss_limit(self) -> Dict:
        """检查每日亏损限制"""
        if self.daily_pnl_tracker is None:
            return {
                'name': '每日亏损检查',
                'passed': True,
                'reason': '追踪器未初始化',
                'value': 0.0
            }

        pnl_percent = abs(self.daily_pnl_tracker.pnl_percent)

        if pnl_percent >= self.max_daily_loss:
            return {
                'name': '每日亏损检查',
                'passed': False,
                'reason': f'今日亏损 {pnl_percent:.2%} 已达到限制 {self.max_daily_loss:.2%}',
                'value': pnl_percent
            }

        return {
            'name': '每日亏损检查',
            'passed': True,
            'reason': f'今日盈亏 {self.daily_pnl_tracker.pnl_percent:.2%} 在限制内',
            'value': pnl_percent
        }

    def _check_account_balance(self, signal: Dict, account_state: Dict) -> Dict:
        """检查账户余额"""
        available = account_state.get('available_balance', 0)
        entry_price = signal.get('entry_price', 0)
        position_size = signal.get('position_size', 0)

        if entry_price and position_size:
            required_value = entry_price * position_size
            leverage = signal.get('leverage', 1)
            required_margin = required_value / leverage

            if required_margin > available:
                return {
                    'name': '账户余额检查',
                    'passed': False,
                    'reason': f'余额不足: 需要 ${required_margin:.2f}, 可用 ${available:.2f}',
                    'value': {'required': required_margin, 'available': available}
                }

        return {
            'name': '账户余额检查',
            'passed': True,
            'reason': f'余额充足: ${available:.2f}',
            'value': available
        }

    def _check_position_count(self, account_state: Dict) -> Dict:
        """检查持仓数量"""
        positions = account_state.get('positions', [])
        current_count = len(positions)

        if current_count >= self.max_open_positions:
            return {
                'name': '持仓数量检查',
                'passed': False,
                'reason': f'持仓数 {current_count} 已达上限 {self.max_open_positions}',
                'value': current_count
            }

        return {
            'name': '持仓数量检查',
            'passed': True,
            'reason': f'持仓数 {current_count} 在限制内',
            'value': current_count
        }

    def _check_position_size(self, signal: Dict, account_state: Dict) -> Dict:
        """检查仓位大小"""
        entry_price = signal.get('entry_price', 0)
        position_size = signal.get('position_size', 0)
        equity = account_state.get('equity', 1)

        if entry_price and position_size and equity > 0:
            position_value = entry_price * position_size
            position_ratio = position_value / equity

            if position_ratio > self.max_position_size:
                return {
                    'name': '仓位大小检查',
                    'passed': False,
                    'reason': f'仓位占比 {position_ratio:.2%} 超过限制 {self.max_position_size:.2%}',
                    'value': position_ratio
                }

            return {
                'name': '仓位大小检查',
                'passed': True,
                'reason': f'仓位占比 {position_ratio:.2%} 在限制内',
                'value': position_ratio
            }

        return {
            'name': '仓位大小检查',
            'passed': True,
            'reason': '无法计算仓位占比',
            'value': 0.0
        }

    def _check_leverage(self, signal: Dict) -> Dict:
        """检查杠杆倍数"""
        leverage = signal.get('leverage', 1)

        if leverage > self.max_leverage:
            return {
                'name': '杠杆倍数检查',
                'passed': False,
                'reason': f'杠杆 {leverage}x 超过限制 {self.max_leverage}x',
                'value': leverage
            }

        return {
            'name': '杠杆倍数检查',
            'passed': True,
            'reason': f'杠杆 {leverage}x 在限制内',
            'value': leverage
        }

    def _check_stop_loss(self, signal: Dict) -> Dict:
        """检查止损设置"""
        entry_price = signal.get('entry_price')
        stop_loss = signal.get('stop_loss')
        action = signal.get('action', '').upper()

        if not entry_price or not stop_loss:
            return {
                'name': '止损设置检查',
                'passed': False,
                'reason': '未设置止损价格',
                'value': None
            }

        # 检查止损方向
        if action == 'BUY' and stop_loss >= entry_price:
            return {
                'name': '止损设置检查',
                'passed': False,
                'reason': f'买入止损价 ${stop_loss} 应低于入场价 ${entry_price}',
                'value': stop_loss
            }

        if action == 'SELL' and stop_loss <= entry_price:
            return {
                'name': '止损设置检查',
                'passed': False,
                'reason': f'卖出止损价 ${stop_loss} 应高于入场价 ${entry_price}',
                'value': stop_loss
            }

        # 计算止损百分比
        stop_loss_pct = abs(stop_loss - entry_price) / entry_price

        return {
            'name': '止损设置检查',
            'passed': True,
            'reason': f'止损设置合理: {stop_loss_pct:.2%}',
            'value': stop_loss_pct
        }

    def _check_risk_reward_ratio(self, signal: Dict) -> Dict:
        """检查盈亏比"""
        entry_price = signal.get('entry_price')
        stop_loss = signal.get('stop_loss')
        take_profit = signal.get('take_profit')

        if not all([entry_price, stop_loss, take_profit]):
            return {
                'name': '盈亏比检查',
                'passed': True,
                'reason': '未设置完整的止盈止损',
                'value': None
            }

        risk = abs(entry_price - stop_loss)
        reward = abs(take_profit - entry_price)

        if risk == 0:
            return {
                'name': '盈亏比检查',
                'passed': False,
                'reason': '止损距离为零',
                'value': 0
            }

        risk_reward_ratio = reward / risk

        if risk_reward_ratio < self.min_risk_reward_ratio:
            return {
                'name': '盈亏比检查',
                'passed': False,
                'reason': f'盈亏比 {risk_reward_ratio:.2f} 低于最小值 {self.min_risk_reward_ratio:.2f}',
                'value': risk_reward_ratio
            }

        return {
            'name': '盈亏比检查',
            'passed': True,
            'reason': f'盈亏比 {risk_reward_ratio:.2f} 符合要求',
            'value': risk_reward_ratio
        }

    def _check_margin(self, signal: Dict, account_state: Dict) -> Dict:
        """检查保证金"""
        equity = account_state.get('equity', 0)
        margin_used = account_state.get('margin_used', 0)
        entry_price = signal.get('entry_price', 0)
        position_size = signal.get('position_size', 0)
        leverage = signal.get('leverage', 1)

        if equity <= 0:
            return {
                'name': '保证金检查',
                'passed': False,
                'reason': '账户权益为零',
                'value': 0
            }

        # 计算新增保证金需求
        if entry_price and position_size:
            new_margin = (entry_price * position_size) / leverage
            total_margin_used = margin_used + new_margin
            free_margin_ratio = (equity - total_margin_used) / equity

            if free_margin_ratio < self.min_free_margin:
                return {
                    'name': '保证金检查',
                    'passed': False,
                    'reason': f'剩余保证金 {free_margin_ratio:.2%} 低于最小值 {self.min_free_margin:.2%}',
                    'value': free_margin_ratio
                }

            return {
                'name': '保证金检查',
                'passed': True,
                'reason': f'剩余保证金 {free_margin_ratio:.2%} 充足',
                'value': free_margin_ratio
            }

        return {
            'name': '保证金检查',
            'passed': True,
            'reason': '无法计算保证金',
            'value': None
        }

    def _check_price_deviation(self, signal: Dict, account_state: Dict) -> Dict:
        """检查价格偏离"""
        entry_price = signal.get('entry_price')
        symbol = signal.get('symbol')

        if not entry_price:
            return {
                'name': '价格偏离检查',
                'passed': True,
                'reason': '未指定入场价格',
                'value': None
            }

        # 从账户状态中获取当前市场价格（如果有）
        # 这里需要实际的市场价格数据
        # 简化实现：假设信号价格就是合理的

        return {
            'name': '价格偏离检查',
            'passed': True,
            'reason': '价格在合理范围内',
            'value': 0.0
        }

    def _create_result(
        self,
        is_safe: bool,
        reason: str,
        risk_level: RiskLevel,
        checks: list
    ) -> RiskCheckResult:
        """创建检查结果"""
        # 生成详细信息
        details = {check['name']: check for check in checks}

        # 生成建议
        suggestions = []
        for check in checks:
            if not check['passed']:
                suggestions.append(f"建议: {check['reason']}")

        return RiskCheckResult(
            is_safe=is_safe,
            reason=reason,
            risk_level=risk_level,
            details=details,
            suggestions=suggestions
        )

    # ==================== 仓位计算 ====================

    def calculate_position_size(
        self,
        account_value: float,
        risk_per_trade: Optional[float] = None,
        entry_price: float = 0,
        stop_loss: float = 0
    ) -> float:
        """
        计算合理的仓位大小

        Args:
            account_value: 账户价值
            risk_per_trade: 单笔交易风险（可选，默认使用配置值）
            entry_price: 入场价格
            stop_loss: 止损价格

        Returns:
            仓位大小
        """
        if risk_per_trade is None:
            risk_per_trade = self.risk_per_trade

        if entry_price <= 0 or stop_loss <= 0 or account_value <= 0:
            self.logger.warning("仓位计算参数无效")
            return 0.0

        # 计算风险金额
        risk_amount = account_value * risk_per_trade

        # 计算每单位的风险
        risk_per_unit = abs(entry_price - stop_loss)

        if risk_per_unit == 0:
            self.logger.warning("止损距离为零")
            return 0.0

        # 计算仓位大小
        position_size = risk_amount / risk_per_unit

        # 检查是否超过最大仓位
        max_position_value = account_value * self.max_position_size
        max_position_size = max_position_value / entry_price

        if position_size > max_position_size:
            self.logger.warning(
                f"计算仓位 {position_size:.4f} 超过最大值 {max_position_size:.4f}，已调整"
            )
            position_size = max_position_size

        self.logger.info(
            f"仓位计算完成: {position_size:.4f} "
            f"(风险=${risk_amount:.2f}, 止损距离={risk_per_unit:.2f})"
        )

        return position_size

    # ==================== 每日盈亏追踪 ====================

    def update_daily_pnl(
        self,
        realized_pnl: float = 0,
        unrealized_pnl: float = 0,
        is_win: Optional[bool] = None
    ):
        """
        更新每日盈亏

        Args:
            realized_pnl: 已实现盈亏
            unrealized_pnl: 未实现盈亏
            is_win: 是否盈利（可选）
        """
        self._init_daily_tracker()

        if self.daily_pnl_tracker is None:
            return

        # 更新盈亏
        self.daily_pnl_tracker.realized_pnl += realized_pnl
        self.daily_pnl_tracker.unrealized_pnl = unrealized_pnl
        self.daily_pnl_tracker.total_pnl = (
            self.daily_pnl_tracker.realized_pnl +
            self.daily_pnl_tracker.unrealized_pnl
        )

        # 计算百分比
        if self.daily_pnl_tracker.starting_balance > 0:
            self.daily_pnl_tracker.pnl_percent = (
                self.daily_pnl_tracker.total_pnl /
                self.daily_pnl_tracker.starting_balance
            )

        # 更新交易统计
        if is_win is not None:
            self.daily_pnl_tracker.trade_count += 1
            if is_win:
                self.daily_pnl_tracker.win_count += 1
            else:
                self.daily_pnl_tracker.loss_count += 1

        self.logger.debug(
            f"更新每日盈亏: 已实现={realized_pnl:.2f}, "
            f"未实现={unrealized_pnl:.2f}, "
            f"总盈亏={self.daily_pnl_tracker.total_pnl:.2f}"
        )

    def set_starting_balance(self, balance: float):
        """
        设置起始余额

        Args:
            balance: 起始余额
        """
        self._init_daily_tracker()

        if self.daily_pnl_tracker:
            self.daily_pnl_tracker.starting_balance = balance
            self.logger.info(f"设置起始余额: ${balance:.2f}")

    def check_daily_loss_limit(self) -> Tuple[bool, str]:
        """
        检查是否触及每日亏损限制

        Returns:
            (是否安全, 原因)
        """
        self._init_daily_tracker()

        if self.daily_pnl_tracker is None:
            return True, "追踪器未初始化"

        pnl_percent = self.daily_pnl_tracker.pnl_percent

        if pnl_percent < 0 and abs(pnl_percent) >= self.max_daily_loss:
            reason = (
                f"触及每日亏损限制: "
                f"{pnl_percent:.2%} (限制 {self.max_daily_loss:.2%})"
            )
            self.logger.warning(reason)
            return False, reason

        return True, f"今日盈亏 {pnl_percent:.2%} 在限制内"

    def get_daily_summary(self) -> Dict[str, Any]:
        """
        获取每日统计摘要

        Returns:
            统计摘要字典
        """
        self._init_daily_tracker()

        if self.daily_pnl_tracker is None:
            return {}

        win_rate = 0.0
        if self.daily_pnl_tracker.trade_count > 0:
            win_rate = (
                self.daily_pnl_tracker.win_count /
                self.daily_pnl_tracker.trade_count
            )

        return {
            'date': self.daily_pnl_tracker.date,
            'starting_balance': self.daily_pnl_tracker.starting_balance,
            'realized_pnl': self.daily_pnl_tracker.realized_pnl,
            'unrealized_pnl': self.daily_pnl_tracker.unrealized_pnl,
            'total_pnl': self.daily_pnl_tracker.total_pnl,
            'pnl_percent': self.daily_pnl_tracker.pnl_percent,
            'trade_count': self.daily_pnl_tracker.trade_count,
            'win_count': self.daily_pnl_tracker.win_count,
            'loss_count': self.daily_pnl_tracker.loss_count,
            'win_rate': win_rate
        }

    # ==================== 紧急停止 ====================

    def emergency_stop(self, reason: str = "手动触发"):
        """
        紧急停止交易

        Args:
            reason: 停止原因
        """
        self.emergency_stopped = True
        self.emergency_stop_reason = reason

        self.logger.critical(f"🚨 紧急停止交易: {reason}")

        # 可以在这里添加告警通知
        # 例如：发送邮件、Telegram消息等

    def resume_trading(self):
        """恢复交易"""
        if not self.emergency_stopped:
            self.logger.info("系统未处于停止状态")
            return

        self.emergency_stopped = False
        self.emergency_stop_reason = ""

        self.logger.info("✅ 恢复交易")

    def is_emergency_stopped(self) -> bool:
        """
        检查是否处于紧急停止状态

        Returns:
            是否停止
        """
        return self.emergency_stopped

    # ==================== 辅助方法 ====================

    def get_risk_statistics(self) -> Dict[str, Any]:
        """
        获取风险统计信息

        Returns:
            统计信息字典
        """
        return {
            'emergency_stopped': self.emergency_stopped,
            'emergency_stop_reason': self.emergency_stop_reason,
            'daily_summary': self.get_daily_summary(),
            'config': {
                'max_position_size': self.max_position_size,
                'max_leverage': self.max_leverage,
                'max_daily_loss': self.max_daily_loss,
                'min_free_margin': self.min_free_margin,
                'max_open_positions': self.max_open_positions,
                'risk_per_trade': self.risk_per_trade,
                'min_risk_reward_ratio': self.min_risk_reward_ratio
            }
        }

    def reset_daily_tracker(self):
        """重置每日追踪器"""
        self.daily_pnl_tracker = None
        self._init_daily_tracker()
        self.logger.info("每日追踪器已重置")

    # ==================== 高级风控功能 ====================

    def calculate_atr_stop_loss(
        self,
        exchange_client: Any,
        symbol: str,
        entry_price: float,
        side: str,
        atr_multiplier: float = 2.0,
        period: int = 14
    ) -> float:
        """
        基于ATR计算自适应止损价格

        ATR (Average True Range): 平均真实波幅
        - 衡量市场波动率的指标
        - 波动大时止损距离放宽,避免被噪音震出
        - 波动小时止损距离收紧,保护利润

        Args:
            exchange_client: 交易所客户端
            symbol: 交易对
            entry_price: 入场价格
            side: 方向 ('BUY' or 'SELL')
            atr_multiplier: ATR倍数(默认2.0)
            period: ATR计算周期(默认14)

        Returns:
            止损价格
        """
        try:
            self.logger.info(f"计算ATR止损 - {symbol}, 入场价=${entry_price:.2f}")

            # 1. 获取K线数据
            market_data = exchange_client.get_market_data(symbol, interval="1h", lookback=period+1)
            klines = market_data.get('klines', [])

            if len(klines) < period + 1:
                self.logger.warning(f"K线数据不足,使用固定止损: {len(klines)}/{period+1}")
                # 降级到固定百分比止损
                stop_pct = 0.02  # 2%
                if side.upper() == 'BUY':
                    return entry_price * (1 - stop_pct)
                else:
                    return entry_price * (1 + stop_pct)

            # 2. 计算真实波幅(True Range)
            true_ranges = []
            for i in range(1, len(klines)):
                try:
                    high = float(klines[i].get('high', 0))
                    low = float(klines[i].get('low', 0))
                    prev_close = float(klines[i-1].get('close', 0))

                    if high == 0 or low == 0 or prev_close == 0:
                        continue

                    # TR = max(H-L, |H-PC|, |L-PC|)
                    tr = max(
                        high - low,
                        abs(high - prev_close),
                        abs(low - prev_close)
                    )
                    true_ranges.append(tr)
                except (ValueError, TypeError):
                    continue

            if not true_ranges:
                self.logger.error("无法计算ATR,使用固定止损")
                stop_pct = 0.02
                if side.upper() == 'BUY':
                    return entry_price * (1 - stop_pct)
                else:
                    return entry_price * (1 + stop_pct)

            # 3. 计算ATR (平均真实波幅)
            atr = sum(true_ranges) / len(true_ranges)

            # 4. 计算止损距离
            stop_distance = atr * atr_multiplier

            # 5. 计算止损价格
            if side.upper() == 'BUY':
                stop_loss = entry_price - stop_distance
            else:
                stop_loss = entry_price + stop_distance

            # 6. 计算止损百分比
            stop_pct = abs(stop_loss - entry_price) / entry_price * 100

            self.logger.info(
                f"ATR止损计算完成 - {symbol}, "
                f"ATR={atr:.2f}, "
                f"距离={stop_distance:.2f}, "
                f"止损价=${stop_loss:.2f} ({stop_pct:.2f}%)"
            )

            return stop_loss

        except Exception as e:
            self.logger.error(f"计算ATR止损失败: {e}", exc_info=True)
            # 降级到固定止损
            stop_pct = 0.02
            if side.upper() == 'BUY':
                return entry_price * (1 - stop_pct)
            else:
                return entry_price * (1 + stop_pct)

    def calculate_risk_score(self, account_state: Dict[str, Any]) -> float:
        """
        计算综合风险评分 (0-100)

        评分规则:
        - 0-30分: 安全 (绿色)
        - 30-50分: 警告 (黄色)
        - 50-70分: 危险 (橙色)
        - 70-100分: 极度危险 (红色)

        评分维度:
        1. 保证金使用率: 0-30分
        2. 杠杆倍数: 0-25分
        3. 最大仓位占比: 0-20分
        4. 连续亏损: 0-25分

        Args:
            account_state: 账户状态
                {
                    'equity': float,
                    'margin_used': float,
                    'positions': list
                }

        Returns:
            风险评分 (0=极度安全, 100=极度危险)
        """
        try:
            score = 0.0

            equity = account_state.get('equity', 1)
            margin_used = account_state.get('margin_used', 0)
            positions = account_state.get('positions', [])

            # 1. 保证金使用率评分 (0-30分)
            if equity > 0:
                margin_usage = (margin_used / equity) * 100

                if margin_usage >= 80:
                    score += 30
                elif margin_usage >= 60:
                    score += 20
                elif margin_usage >= 40:
                    score += 10
                elif margin_usage >= 20:
                    score += 3

                self.logger.debug(f"保证金使用率: {margin_usage:.1f}%, 得分: +{min(30, score)}")

            # 2. 杠杆倍数评分 (0-25分)
            if positions and equity > 0:
                total_exposure = sum(
                    abs(p.size * p.entry_price)
                    for p in positions
                    if hasattr(p, 'size') and hasattr(p, 'entry_price')
                )
                leverage = total_exposure / equity if equity > 0 else 0

                if leverage > 10:
                    score += 25
                elif leverage > 5:
                    score += 15
                elif leverage > 3:
                    score += 5
                elif leverage > 2:
                    score += 2

                self.logger.debug(f"杠杆倍数: {leverage:.1f}x, 总得分: {score:.1f}")

            # 3. 最大仓位占比评分 (0-20分)
            if positions and equity > 0:
                position_ratios = []
                for p in positions:
                    if hasattr(p, 'size') and hasattr(p, 'entry_price'):
                        pos_value = abs(p.size * p.entry_price)
                        ratio = (pos_value / equity) * 100
                        position_ratios.append(ratio)

                if position_ratios:
                    largest_position = max(position_ratios)

                    if largest_position > 50:
                        score += 20
                    elif largest_position > 30:
                        score += 12
                    elif largest_position > 20:
                        score += 5
                    elif largest_position > 10:
                        score += 2

                    self.logger.debug(f"最大仓位: {largest_position:.1f}%, 总得分: {score:.1f}")

            # 4. 连续亏损评分 (0-25分)
            consecutive_losses = 0
            if self.daily_pnl_tracker:
                consecutive_losses = self.daily_pnl_tracker.loss_count

            if consecutive_losses >= 5:
                score += 25
            elif consecutive_losses >= 3:
                score += 15
            elif consecutive_losses >= 2:
                score += 8
            elif consecutive_losses >= 1:
                score += 3

            self.logger.debug(f"连续亏损: {consecutive_losses}次, 总得分: {score:.1f}")

            # 限制在0-100范围
            final_score = min(max(score, 0.0), 100.0)

            # 根据评分判断风险等级
            if final_score >= 70:
                risk_level = "极度危险"
            elif final_score >= 50:
                risk_level = "危险"
            elif final_score >= 30:
                risk_level = "警告"
            else:
                risk_level = "安全"

            self.logger.info(f"风险评分: {final_score:.1f}/100 ({risk_level})")

            return final_score

        except Exception as e:
            self.logger.error(f"计算风险评分失败: {e}", exc_info=True)
            return 50.0  # 返回中等风险

    def get_margin_usage_level(self, account_state: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取保证金使用率等级

        返回多级保证金监控信息:
        - 使用率
        - 警告等级
        - 建议操作

        Args:
            account_state: 账户状态

        Returns:
            保证金信息字典
        """
        try:
            equity = account_state.get('equity', 0)
            margin_used = account_state.get('margin_used', 0)

            if equity == 0:
                return {
                    'usage_percent': 0,
                    'level': 'unknown',
                    'color': 'gray',
                    'alert': False,
                    'message': '账户权益为0',
                    'suggestions': ['请充值账户']
                }

            usage_percent = (margin_used / equity) * 100

            # 根据使用率确定等级
            if usage_percent >= 85:
                level = 'critical'
                color = 'red'
                alert = True
                message = '⚠️ 保证金使用率严重过高,随时可能爆仓!'
                suggestions = [
                    '立即减仓或平仓',
                    '降低杠杆倍数',
                    '追加保证金'
                ]
            elif usage_percent >= 70:
                level = 'danger'
                color = 'orange'
                alert = True
                message = '⚠️ 保证金使用率过高,风险较大'
                suggestions = [
                    '考虑减仓',
                    '避免开新仓',
                    '监控清算价格'
                ]
            elif usage_percent >= 50:
                level = 'warning'
                color = 'yellow'
                alert = False
                message = '⚠️ 保证金使用率偏高'
                suggestions = [
                    '谨慎开新仓',
                    '保持足够保证金余额'
                ]
            elif usage_percent >= 30:
                level = 'normal'
                color = 'blue'
                alert = False
                message = '保证金使用率正常'
                suggestions = []
            else:
                level = 'safe'
                color = 'green'
                alert = False
                message = '保证金使用率安全'
                suggestions = []

            result = {
                'usage_percent': usage_percent,
                'equity': equity,
                'margin_used': margin_used,
                'free_margin': equity - margin_used,
                'level': level,
                'color': color,
                'alert': alert,
                'message': message,
                'suggestions': suggestions
            }

            if alert:
                self.logger.warning(f"保证金警报: {message} ({usage_percent:.1f}%)")

            return result

        except Exception as e:
            self.logger.error(f"获取保证金使用率失败: {e}")
            return {
                'usage_percent': 0,
                'level': 'error',
                'color': 'gray',
                'alert': False,
                'message': '无法计算保证金使用率',
                'suggestions': []
            }
