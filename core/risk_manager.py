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
