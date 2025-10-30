"""
HyperQuant AI - AI驱动的量化交易系统
主程序入口
"""

import argparse
import logging
import sys
from pathlib import Path

import yaml

from core.exchange import ExchangeConnector
from core.ai_engine import AIEngine
from core.order_manager import OrderManager
from core.position_manager import PositionManager
from core.risk_manager import RiskManager
from strategies.ai_strategy import AIStrategy
from monitor.logger import setup_logger
from monitor.dashboard import Dashboard


def load_config(config_path: str = "config/config.yaml") -> dict:
    """加载配置文件"""
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    return config


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="HyperQuant AI - AI量化交易系统")
    parser.add_argument(
        "--config",
        type=str,
        default="config/config.yaml",
        help="配置文件路径"
    )
    parser.add_argument(
        "--mode",
        type=str,
        choices=["backtest", "paper", "live"],
        default="paper",
        help="运行模式"
    )
    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="启动监控仪表板"
    )

    args = parser.parse_args()

    # 加载配置
    try:
        config = load_config(args.config)
    except Exception as e:
        print(f"❌ 配置文件加载失败: {e}")
        sys.exit(1)

    # 设置日志
    logger = setup_logger(config)
    logger.info(f"🚀 HyperQuant AI 启动 - 模式: {args.mode}")

    try:
        # 初始化核心组件
        logger.info("📦 初始化核心组件...")

        # 交易所连接器
        exchange = ExchangeConnector(config['exchange'])

        # AI引擎
        ai_engine = AIEngine(config['ai_engine'])

        # 订单管理器
        order_manager = OrderManager(exchange, config['trading'])

        # 仓位管理器
        position_manager = PositionManager(config['trading']['position'])

        # 风险管理器
        risk_manager = RiskManager(config['trading']['risk'])

        # 策略
        strategy = AIStrategy(
            config=config['strategy'],
            exchange=exchange,
            ai_engine=ai_engine,
            order_manager=order_manager,
            position_manager=position_manager,
            risk_manager=risk_manager
        )

        logger.info("✅ 组件初始化完成")

        # 启动仪表板
        if args.dashboard:
            dashboard = Dashboard(
                config['monitoring']['dashboard'],
                strategy=strategy
            )
            dashboard.start()

        # 运行策略
        if args.mode == "backtest":
            logger.info("📊 开始回测...")
            from backtest.engine import BacktestEngine
            engine = BacktestEngine(config['backtest'], strategy)
            results = engine.run()
            logger.info(f"回测完成: {results}")

        elif args.mode == "paper":
            logger.info("📝 开始模拟交易...")
            strategy.run(paper_trading=True)

        elif args.mode == "live":
            logger.info("💰 开始实盘交易...")
            response = input("⚠️  确认开始实盘交易? (yes/no): ")
            if response.lower() == "yes":
                strategy.run(paper_trading=False)
            else:
                logger.info("已取消实盘交易")

    except KeyboardInterrupt:
        logger.info("\n⏸️  接收到中断信号，正在停止...")

    except Exception as e:
        logger.error(f"❌ 运行错误: {e}", exc_info=True)
        sys.exit(1)

    finally:
        logger.info("👋 HyperQuant AI 已停止")


if __name__ == "__main__":
    main()
