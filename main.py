"""
HyperQuant AI - AI驱动的量化交易系统
主程序入口
"""

import argparse
import logging
import sys
import signal
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
import yaml

# 核心模块
from core.exchange import HyperliquidClient
from core.ai_engine import DeepSeekEngine
from core.risk_manager import RiskManager
from core.order_manager import OrderManager
from core.position_manager import PositionManager
from data.collector import DataCollector
from data.indicators import calculate_all_indicators
from data.storage import DataStorage


# ==================== 日志设置 ====================

def setup_logging(log_level: str = 'INFO', log_file: Optional[str] = None) -> logging.Logger:
    """
    设置日志系统

    Args:
        log_level: 日志级别
        log_file: 日志文件路径（可选）

    Returns:
        Logger对象
    """
    # 创建logger
    logger = logging.getLogger('HyperQuantAI')
    logger.setLevel(getattr(logging, log_level.upper()))

    # 清除现有的处理器
    logger.handlers.clear()

    # 格式化
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件处理器（如果指定）
    if log_file:
        # 确保日志目录存在
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


# ==================== 交易系统 ====================

class TradingSystem:
    """
    HyperQuant AI交易系统
    整合所有核心模块，实现完整的交易流程
    """

    def __init__(self, config: Dict[str, Any], mode: str = 'paper'):
        """
        初始化交易系统

        Args:
            config: 配置字典
            mode: 运行模式 ('paper' 或 'live')
        """
        self.config = config
        self.mode = mode
        self.logger = logging.getLogger('HyperQuantAI.TradingSystem')
        self.running = False

        # 统计
        self.total_signals = 0
        self.executed_trades = 0
        self.rejected_signals = 0

        self.logger.info("=" * 60)
        self.logger.info("🚀 初始化 HyperQuant AI 交易系统")
        self.logger.info("=" * 60)

        try:
            # 1. 初始化交易所客户端
            self.logger.info("📡 初始化交易所客户端...")
            self.exchange = self._init_exchange()

            # 2. 初始化AI引擎
            self.logger.info("🤖 初始化DeepSeek AI引擎...")
            self.ai_engine = self._init_ai_engine()

            # 3. 初始化风险管理器
            self.logger.info("🛡️  初始化风险管理器...")
            self.risk_manager = self._init_risk_manager()

            # 4. 初始化订单管理器
            self.logger.info("📋 初始化订单管理器...")
            self.order_manager = self._init_order_manager()

            # 5. 初始化仓位管理器
            self.logger.info("📊 初始化仓位管理器...")
            self.position_manager = self._init_position_manager()

            # 6. 初始化数据采集器
            self.logger.info("📡 初始化数据采集器...")
            self.data_collector = self._init_data_collector()

            # 7. 初始化数据存储
            self.logger.info("💾 初始化数据存储...")
            self.storage = self._init_storage()

            self.logger.info("=" * 60)
            self.logger.info("✅ 所有模块初始化完成")
            self.logger.info("=" * 60)

        except Exception as e:
            self.logger.error(f"❌ 初始化失败: {e}", exc_info=True)
            raise

    def _init_exchange(self) -> HyperliquidClient:
        """初始化交易所客户端"""
        exchange_config = self.config.get('exchange', {})

        # 模拟交易模式使用测试网
        if self.mode == 'paper':
            exchange_config['testnet'] = True

        exchange = HyperliquidClient(exchange_config)
        self.logger.info(f"   交易所: Hyperliquid ({'测试网' if exchange_config.get('testnet') else '主网'})")

        return exchange

    def _init_ai_engine(self) -> DeepSeekEngine:
        """初始化AI引擎"""
        ai_config = self.config.get('ai_engine', {})

        ai_engine = DeepSeekEngine(ai_config)
        self.logger.info(f"   模型: DeepSeek-v3")
        self.logger.info(f"   缓存: {'启用' if ai_config.get('enable_cache') else '禁用'}")

        return ai_engine

    def _init_risk_manager(self) -> RiskManager:
        """初始化风险管理器"""
        risk_config = self.config.get('risk', {})

        risk_manager = RiskManager(risk_config)

        # 设置起始余额
        account_state = self.exchange.get_account_state()
        starting_balance = account_state.get('equity', 10000)
        risk_manager.set_starting_balance(starting_balance)

        self.logger.info(f"   起始余额: ${starting_balance:.2f}")
        self.logger.info(f"   最大仓位: {risk_config.get('max_position_size', 0.3):.1%}")
        self.logger.info(f"   最大杠杆: {risk_config.get('max_leverage', 20)}x")

        return risk_manager

    def _init_order_manager(self) -> OrderManager:
        """初始化订单管理器"""
        order_config = self.config.get('order', {})

        order_manager = OrderManager(
            self.exchange,
            self.risk_manager,
            order_config
        )

        self.logger.info(f"   监控间隔: {order_config.get('monitor_interval', 1.0)}秒")

        return order_manager

    def _init_position_manager(self) -> PositionManager:
        """初始化仓位管理器"""
        position_config = self.config.get('position', {})

        position_manager = PositionManager(
            self.exchange,
            self.order_manager,
            self.risk_manager,
            position_config
        )

        # 启动自动监控
        if position_config.get('enable_auto_sl_tp', True):
            position_manager.start_monitoring()
            self.logger.info(f"   自动止损止盈: 已启动")

        return position_manager

    def _init_data_collector(self) -> DataCollector:
        """初始化数据采集器"""
        data_config = self.config.get('data', {})

        data_collector = DataCollector(self.exchange, data_config)

        self.logger.info(f"   缓存大小: {data_config.get('cache_size', 1000)}")

        return data_collector

    def _init_storage(self) -> DataStorage:
        """初始化数据存储"""
        storage_config = self.config.get('storage', {})

        db_path = storage_config.get('db_path', 'data/trading.db')
        storage = DataStorage(db_path)

        self.logger.info(f"   数据库: {db_path}")

        return storage

    def check_account(self) -> Dict[str, Any]:
        """
        检查并显示账户状态

        Returns:
            账户状态字典
        """
        try:
            self.logger.info("\n📊 账户状态检查")
            self.logger.info("=" * 60)

            # 获取账户状态
            account_state = self.exchange.get_account_state()

            # 显示账户信息
            self.logger.info(f"账户净值: ${account_state.get('equity', 0):.2f}")
            self.logger.info(f"可用余额: ${account_state.get('available_balance', 0):.2f}")
            self.logger.info(f"已用保证金: ${account_state.get('margin_used', 0):.2f}")

            # 显示持仓
            positions = account_state.get('positions', [])
            if positions:
                self.logger.info(f"\n当前持仓 ({len(positions)}):")
                for pos in positions:
                    self.logger.info(
                        f"  {pos.get('symbol')}: "
                        f"{pos.get('side')} {pos.get('size')} @ ${pos.get('entry_price')} "
                        f"盈亏=${pos.get('unrealized_pnl', 0):.2f}"
                    )
            else:
                self.logger.info("\n当前持仓: 无")

            # 显示风险管理器统计
            daily_summary = self.risk_manager.get_daily_summary()
            self.logger.info(f"\n今日统计:")
            self.logger.info(f"  交易次数: {daily_summary.get('trade_count', 0)}")
            self.logger.info(f"  已实现盈亏: ${daily_summary.get('realized_pnl', 0):.2f}")
            self.logger.info(f"  胜率: {daily_summary.get('win_rate', 0):.1f}%")

            self.logger.info("=" * 60)

            return account_state

        except Exception as e:
            self.logger.error(f"❌ 账户检查失败: {e}", exc_info=True)
            return {}

    def analyze_and_trade(self, symbol: str) -> bool:
        """
        完整的交易流程：数据采集 → AI分析 → 风控 → 执行

        Args:
            symbol: 交易对

        Returns:
            是否执行了交易
        """
        try:
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"🔍 分析交易对: {symbol}")
            self.logger.info(f"{'='*60}")

            # 1. 采集市场数据
            self.logger.info("📡 第1步: 采集市场数据...")
            market_data = self._collect_market_data(symbol)
            if market_data is None:
                self.logger.warning("数据采集失败，跳过本次分析")
                return False

            # 2. 计算技术指标
            self.logger.info("📊 第2步: 计算技术指标...")
            indicators_df = self._calculate_indicators(market_data)
            if indicators_df.empty:
                self.logger.warning("指标计算失败，跳过本次分析")
                return False

            # 3. AI分析生成信号
            self.logger.info("🤖 第3步: AI分析生成信号...")
            signal = self._generate_trading_signal(symbol, indicators_df)
            if signal is None:
                self.logger.info("未生成交易信号")
                return False

            self.total_signals += 1

            # 4. 风控检查
            self.logger.info("🛡️  第4步: 风控检查信号...")
            if not self._check_signal_with_risk(signal):
                self.logger.warning("❌ 信号被风控拒绝")
                self.rejected_signals += 1
                return False

            # 5. 执行交易
            self.logger.info("💰 第5步: 执行交易...")
            if self._execute_trade(signal):
                self.logger.info("✅ 交易执行成功")
                self.executed_trades += 1
                return True
            else:
                self.logger.warning("❌ 交易执行失败")
                return False

        except Exception as e:
            self.logger.error(f"❌ 分析交易流程异常: {e}", exc_info=True)
            return False

    def _collect_market_data(self, symbol: str) -> Optional[Any]:
        """采集市场数据"""
        try:
            # 采集历史K线数据
            timeframe = self.config.get('trading', {}).get('timeframe', '1h')
            limit = self.config.get('trading', {}).get('data_limit', 100)

            df = self.data_collector.collect_historical_data(
                symbol=symbol,
                timeframe=timeframe,
                limit=limit
            )

            if df.empty:
                self.logger.warning(f"未获取到{symbol}的数据")
                return None

            self.logger.info(f"   ✓ 获取{len(df)}条K线数据")

            # 采集实时数据
            realtime = self.data_collector.collect_realtime_data(
                symbol=symbol,
                include_ticker=True
            )

            if realtime and 'ticker' in realtime:
                ticker = realtime['ticker']
                self.logger.info(f"   ✓ 当前价格: ${ticker['last']}")

            # 保存到数据库
            self.storage.save_market_data(symbol, df, timeframe)

            return df

        except Exception as e:
            self.logger.error(f"采集市场数据失败: {e}")
            return None

    def _calculate_indicators(self, df: Any) -> Any:
        """计算技术指标"""
        try:
            # 计算所有指标
            indicators_df = calculate_all_indicators(df)

            # 显示最新指标值
            latest = indicators_df.iloc[-1]
            self.logger.info(f"   ✓ RSI: {latest.get('rsi', 0):.2f}")
            self.logger.info(f"   ✓ MACD: {latest.get('macd', 0):.2f}")
            self.logger.info(f"   ✓ 布林带: ${latest.get('bb_upper', 0):.2f} / ${latest.get('bb_lower', 0):.2f}")

            return indicators_df

        except Exception as e:
            self.logger.error(f"计算技术指标失败: {e}")
            return None

    def _generate_trading_signal(self, symbol: str, indicators_df: Any) -> Optional[Dict]:
        """生成交易信号"""
        try:
            # 获取账户状态
            account_state = self.exchange.get_account_state()

            # 准备市场数据（最近的数据）
            recent_data = indicators_df.tail(50).to_dict('records')

            # AI分析
            signal = self.ai_engine.analyze_market(recent_data, account_state)

            if signal:
                self.logger.info(f"   ✓ 生成信号: {signal.action}")
                self.logger.info(f"   ✓ 置信度: {signal.confidence:.2%}")
                self.logger.info(f"   ✓ 入场价: ${signal.entry_price}")
                self.logger.info(f"   ✓ 止损: ${signal.stop_loss}")
                self.logger.info(f"   ✓ 止盈: ${signal.take_profit}")

                # 转换为字典
                return {
                    'symbol': symbol,
                    'action': signal.action,
                    'entry_price': signal.entry_price,
                    'stop_loss': signal.stop_loss,
                    'take_profit': signal.take_profit,
                    'position_size': signal.position_size,
                    'leverage': signal.leverage,
                    'confidence': signal.confidence,
                    'reasoning': signal.reasoning
                }

            return None

        except Exception as e:
            self.logger.error(f"生成交易信号失败: {e}")
            return None

    def _check_signal_with_risk(self, signal: Dict) -> bool:
        """风控检查信号"""
        try:
            # 获取账户状态
            account_state = self.exchange.get_account_state()

            # 风控检查
            risk_result = self.risk_manager.check_signal(signal, account_state)

            if risk_result.is_safe:
                self.logger.info(f"   ✓ 风控通过 (风险等级: {risk_result.risk_level.value})")
                return True
            else:
                self.logger.warning(f"   ✗ 风控拒绝: {risk_result.reason}")
                return False

        except Exception as e:
            self.logger.error(f"风控检查失败: {e}")
            return False

    def _execute_trade(self, signal: Dict) -> bool:
        """执行交易"""
        try:
            # 开仓
            result = self.position_manager.open_position(signal)

            if result.success:
                position = result.position

                self.logger.info(f"   ✓ 仓位ID: {position.position_id}")
                self.logger.info(f"   ✓ 方向: {position.side.value}")
                self.logger.info(f"   ✓ 数量: {position.size}")
                self.logger.info(f"   ✓ 入场价: ${position.entry_price}")

                # 保存交易记录
                trade_record = {
                    'trade_id': position.position_id,
                    'symbol': position.symbol,
                    'side': position.side.value,
                    'order_type': 'MARKET',
                    'size': position.size,
                    'entry_price': position.entry_price,
                    'leverage': position.leverage,
                    'stop_loss': position.stop_loss,
                    'take_profit': position.take_profit,
                    'status': 'open',
                    'opened_at': position.opened_at,
                    'strategy': 'deepseek_ai',
                    'metadata': {
                        'confidence': signal.get('confidence'),
                        'reasoning': signal.get('reasoning')
                    }
                }
                self.storage.save_trade_record(trade_record)

                return True
            else:
                self.logger.error(f"   ✗ 开仓失败: {result.message}")
                return False

        except Exception as e:
            self.logger.error(f"执行交易失败: {e}", exc_info=True)
            return False

    def run(self, symbols: List[str], interval: int = 60):
        """
        运行交易系统主循环

        Args:
            symbols: 交易对列表
            interval: 检查间隔（秒）
        """
        self.running = True

        self.logger.info("\n" + "=" * 60)
        self.logger.info("🚀 交易系统启动")
        self.logger.info("=" * 60)
        self.logger.info(f"运行模式: {self.mode.upper()}")
        self.logger.info(f"交易对: {', '.join(symbols)}")
        self.logger.info(f"检查间隔: {interval}秒")
        self.logger.info("=" * 60)

        # 显示账户状态
        self.check_account()

        try:
            cycle = 0
            while self.running:
                cycle += 1
                self.logger.info(f"\n{'='*60}")
                self.logger.info(f"🔄 交易循环 #{cycle} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                self.logger.info(f"{'='*60}")

                # 遍历所有交易对
                for symbol in symbols:
                    if not self.running:
                        break

                    self.analyze_and_trade(symbol)

                    # 交易对之间短暂延迟
                    time.sleep(2)

                # 显示统计
                self.logger.info(f"\n📈 本次统计:")
                self.logger.info(f"   信号生成: {self.total_signals}")
                self.logger.info(f"   交易执行: {self.executed_trades}")
                self.logger.info(f"   信号拒绝: {self.rejected_signals}")

                # 等待下一次循环
                if self.running:
                    self.logger.info(f"\n⏰ 等待{interval}秒后进行下一次检查...")
                    time.sleep(interval)

        except KeyboardInterrupt:
            self.logger.info("\n⏸️  接收到中断信号...")
        except Exception as e:
            self.logger.error(f"\n❌ 运行时错误: {e}", exc_info=True)
        finally:
            self.stop()

    def stop(self):
        """停止交易系统"""
        self.logger.info("\n" + "=" * 60)
        self.logger.info("⏹️  停止交易系统...")
        self.logger.info("=" * 60)

        self.running = False

        try:
            # 停止仓位监控
            if hasattr(self, 'position_manager'):
                self.position_manager.stop_monitoring()
                self.logger.info("✓ 仓位监控已停止")

            # 显示最终统计
            self.logger.info("\n📊 最终统计:")
            self.logger.info(f"   总信号: {self.total_signals}")
            self.logger.info(f"   已执行: {self.executed_trades}")
            self.logger.info(f"   已拒绝: {self.rejected_signals}")

            if hasattr(self, 'ai_engine'):
                cost_stats = self.ai_engine.get_cost_statistics()
                self.logger.info(f"\n💰 AI成本统计:")
                self.logger.info(f"   总调用: {cost_stats.get('total_calls', 0)}")
                self.logger.info(f"   总成本: ${cost_stats.get('total_cost', 0):.4f}")

            # 显示最终账户状态
            self.check_account()

        except Exception as e:
            self.logger.error(f"停止过程异常: {e}")

        self.logger.info("\n👋 系统已停止")
        self.logger.info("=" * 60)


# ==================== 配置加载 ====================

def load_config(config_path: str) -> Dict[str, Any]:
    """
    加载配置文件

    Args:
        config_path: 配置文件路径

    Returns:
        配置字典
    """
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except FileNotFoundError:
        print(f"❌ 配置文件不存在: {config_path}")
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"❌ 配置文件格式错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 加载配置失败: {e}")
        sys.exit(1)


# ==================== 主函数 ====================

def main():
    """主函数"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description="HyperQuant AI - AI驱动的量化交易系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 模拟交易BTC
  python main.py --mode paper --symbols BTC

  # 实盘交易多个币种
  python main.py --mode live --symbols BTC,ETH,SOL --interval 300

  # 指定配置文件
  python main.py --config config/my_config.yaml
        """
    )

    parser.add_argument(
        '--config',
        type=str,
        default='config/config.yaml',
        help='配置文件路径 (默认: config/config.yaml)'
    )

    parser.add_argument(
        '--mode',
        type=str,
        choices=['paper', 'live'],
        default='paper',
        help='运行模式: paper=模拟交易, live=实盘交易 (默认: paper)'
    )

    parser.add_argument(
        '--symbols',
        type=str,
        default='BTC',
        help='交易对，多个用逗号分隔 (默认: BTC)'
    )

    parser.add_argument(
        '--interval',
        type=int,
        default=60,
        help='检查间隔（秒） (默认: 60)'
    )

    parser.add_argument(
        '--log-level',
        type=str,
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO',
        help='日志级别 (默认: INFO)'
    )

    parser.add_argument(
        '--log-file',
        type=str,
        help='日志文件路径 (可选)'
    )

    args = parser.parse_args()

    # 设置日志
    logger = setup_logging(
        log_level=args.log_level,
        log_file=args.log_file
    )

    # 显示启动信息
    print("\n" + "=" * 60)
    print("  🚀 HyperQuant AI - AI驱动的量化交易系统")
    print("=" * 60)
    print(f"版本: 1.0.0")
    print(f"模式: {args.mode.upper()}")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60 + "\n")

    # 实盘交易确认
    if args.mode == 'live':
        print("⚠️  警告: 你即将启动实盘交易模式！")
        print("⚠️  这将使用真实资金进行交易，请确保你已经:")
        print("   1. 完成了充分的回测")
        print("   2. 在模拟环境中验证了策略")
        print("   3. 了解所有风险")
        print("   4. 设置了合理的风控参数\n")

        response = input("确认启动实盘交易? (输入 'YES' 确认): ")
        if response != 'YES':
            print("已取消启动")
            sys.exit(0)
        print()

    # 加载配置
    config = load_config(args.config)
    logger.info(f"✓ 配置已加载: {args.config}")

    # 解析交易对
    symbols = [s.strip().upper() for s in args.symbols.split(',')]
    logger.info(f"✓ 交易对: {symbols}")

    # 创建交易系统
    try:
        system = TradingSystem(config, mode=args.mode)

        # 注册信号处理（优雅退出）
        def signal_handler(signum, frame):
            logger.info("\n收到退出信号...")
            system.stop()
            sys.exit(0)

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        # 运行系统
        system.run(symbols=symbols, interval=args.interval)

    except Exception as e:
        logger.error(f"❌ 系统错误: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
