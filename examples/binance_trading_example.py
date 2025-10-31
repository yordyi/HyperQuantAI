#!/usr/bin/env python3
"""
Binance 交易示例
演示如何使用 HyperQuant AI 在 Binance 上进行交易
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.binance_exchange import BinanceExchange, OrderRequest


def example_spot_trading():
    """
    示例：Binance 现货交易
    """
    print("=" * 80)
    print("📊 Binance 现货交易示例")
    print("=" * 80)
    print()

    # 初始化现货交易所
    exchange = BinanceExchange(
        api_key=os.getenv('BINANCE_API_KEY'),
        api_secret=os.getenv('BINANCE_API_SECRET'),
        testnet=True,
        is_futures=False  # 现货
    )

    # 1. 获取账户余额
    print("1️⃣  获取 USDT 余额")
    balance = exchange.get_balance("USDT")
    print(f"   余额: {balance:.2f} USDT\n")

    # 2. 获取 BTC 当前价格
    print("2️⃣  获取 BTC 当前价格")
    btc_price = exchange.get_ticker_price("BTCUSDT")
    print(f"   BTC 价格: ${btc_price:.2f}\n")

    # 3. 下限价买单（示例，不会真正执行）
    print("3️⃣  下限价买单（示例）")
    print("   注意：实际交易需要取消注释以下代码")
    print()
    print("   order = exchange.place_order(OrderRequest(")
    print("       symbol='BTCUSDT',")
    print("       side='BUY',")
    print("       order_type='LIMIT',")
    print("       quantity=0.001,  # 买入 0.001 BTC")
    print(f"       price={btc_price * 0.99:.2f},  # 低于当前价 1%")
    print("       time_in_force='GTC'")
    print("   ))")
    print()

    # 4. 获取 K 线数据
    print("4️⃣  获取最近 5 根 15 分钟 K 线")
    klines = exchange.get_klines("BTCUSDT", "15m", limit=5)
    for i, kline in enumerate(klines[-3:], 1):
        print(f"   K线 {i}: 开盘=${float(kline[1]):.2f}, 收盘=${float(kline[4]):.2f}")
    print()

    print("✅ 现货交易示例完成")
    print()


def example_futures_trading():
    """
    示例：Binance 合约交易
    """
    print("=" * 80)
    print("📈 Binance 合约交易示例")
    print("=" * 80)
    print()

    # 初始化合约交易所
    exchange = BinanceExchange(
        api_key=os.getenv('BINANCE_API_KEY'),
        api_secret=os.getenv('BINANCE_API_SECRET'),
        testnet=True,
        is_futures=True  # 合约
    )

    # 1. 获取账户状态
    print("1️⃣  获取账户状态")
    account = exchange.get_account_state()
    print(f"   总权益: ${account.equity:.2f}")
    print(f"   可用余额: ${account.available_balance:.2f}")
    print(f"   未实现盈亏: ${account.unrealized_pnl:.2f}\n")

    # 2. 设置杠杆
    print("2️⃣  设置 BTC 杠杆为 10x")
    try:
        exchange.set_leverage("BTCUSDT", 10)
        print("   ✅ 杠杆设置成功\n")
    except Exception as e:
        print(f"   ℹ️  {e}\n")

    # 3. 设置全仓模式
    print("3️⃣  设置全仓保证金模式")
    try:
        exchange.set_margin_type("BTCUSDT", "CROSSED")
        print("   ✅ 保证金模式设置成功\n")
    except Exception as e:
        print(f"   ℹ️  {e}\n")

    # 4. 获取当前价格
    print("4️⃣  获取 BTC 当前价格")
    btc_price = exchange.get_ticker_price("BTCUSDT")
    print(f"   BTC 价格: ${btc_price:.2f}\n")

    # 5. 下市价做多单（示例，不会真正执行）
    print("5️⃣  下市价做多单（示例）")
    print("   注意：实际交易需要取消注释以下代码")
    print()
    print("   # 计算仓位大小")
    print(f"   position_value = {account.available_balance:.2f} * 0.3  # 使用 30% 资金")
    print(f"   quantity = position_value / {btc_price:.2f}")
    print()
    print("   order = exchange.place_order(OrderRequest(")
    print("       symbol='BTCUSDT',")
    print("       side='BUY',")
    print("       order_type='MARKET',")
    print("       quantity=quantity,")
    print("       position_side='LONG'  # 做多")
    print("   ))")
    print()

    # 6. 查看当前持仓
    print("6️⃣  查看当前持仓")
    if account.positions:
        for pos in account.positions:
            side = "多头" if pos.size > 0 else "空头"
            print(f"   {pos.symbol}: {side} | 数量: {abs(pos.size):.4f} | 盈亏: ${pos.unrealized_pnl:.2f}")
    else:
        print("   当前无持仓")
    print()

    # 7. 平仓示例
    print("7️⃣  平仓（示例）")
    print("   注意：实际交易需要取消注释以下代码")
    print()
    print("   # 平掉所有多头仓位")
    print("   exchange.close_position('BTCUSDT', 'LONG')")
    print()

    print("✅ 合约交易示例完成")
    print()


def example_risk_management():
    """
    示例：风险管理
    """
    print("=" * 80)
    print("🛡️  风险管理示例")
    print("=" * 80)
    print()

    exchange = BinanceExchange(
        api_key=os.getenv('BINANCE_API_KEY'),
        api_secret=os.getenv('BINANCE_API_SECRET'),
        testnet=True,
        is_futures=True
    )

    # 获取账户状态
    account = exchange.get_account_state()
    btc_price = exchange.get_ticker_price("BTCUSDT")

    print("1️⃣  计算仓位大小（基于风险）")
    print()
    risk_per_trade = 0.02  # 单笔风险 2%
    account_balance = account.available_balance
    risk_amount = account_balance * risk_per_trade

    print(f"   账户余额: ${account_balance:.2f}")
    print(f"   风险比例: {risk_per_trade * 100}%")
    print(f"   风险金额: ${risk_amount:.2f}")
    print()

    print("2️⃣  设置止损止盈")
    print()
    entry_price = btc_price
    stop_loss_pct = 0.03  # 止损 3%
    take_profit_pct = 0.06  # 止盈 6%

    stop_loss = entry_price * (1 - stop_loss_pct)
    take_profit = entry_price * (1 + take_profit_pct)

    print(f"   入场价: ${entry_price:.2f}")
    print(f"   止损价: ${stop_loss:.2f} (-{stop_loss_pct * 100}%)")
    print(f"   止盈价: ${take_profit:.2f} (+{take_profit_pct * 100}%)")
    print()

    print("3️⃣  计算仓位大小")
    print()
    # 基于止损距离计算仓位
    stop_loss_distance = entry_price - stop_loss
    position_size = risk_amount / stop_loss_distance

    print(f"   止损距离: ${stop_loss_distance:.2f}")
    print(f"   仓位大小: {position_size:.6f} BTC")
    print(f"   仓位价值: ${position_size * entry_price:.2f}")
    print()

    print("4️⃣  风险/收益比")
    print()
    risk = stop_loss_distance
    reward = take_profit - entry_price
    rr_ratio = reward / risk

    print(f"   风险: ${risk:.2f}")
    print(f"   收益: ${reward:.2f}")
    print(f"   风险/收益比: 1:{rr_ratio:.2f}")
    print()

    if rr_ratio >= 2:
        print("   ✅ 风险/收益比合理（>= 1:2）")
    else:
        print("   ⚠️  风险/收益比不足（< 1:2）")
    print()

    print("✅ 风险管理示例完成")
    print()


def main():
    """主函数"""
    print()
    print("╔════════════════════════════════════════════════════════════════════╗")
    print("║                                                                    ║")
    print("║            📚 Binance 交易示例教程                                 ║")
    print("║                                                                    ║")
    print("╚════════════════════════════════════════════════════════════════════╝")
    print()

    # 检查环境变量
    if not os.getenv('BINANCE_API_KEY') or not os.getenv('BINANCE_API_SECRET'):
        print("❌ 错误: 请设置环境变量 BINANCE_API_KEY 和 BINANCE_API_SECRET")
        print()
        print("示例:")
        print("export BINANCE_API_KEY='your_key'")
        print("export BINANCE_API_SECRET='your_secret'")
        return

    print("请选择示例:")
    print("1. 现货交易示例")
    print("2. 合约交易示例")
    print("3. 风险管理示例")
    print("4. 运行所有示例")
    print()

    choice = input("请输入选择 (1/2/3/4, 默认 4): ").strip() or "4"

    print()

    if choice == "1":
        example_spot_trading()
    elif choice == "2":
        example_futures_trading()
    elif choice == "3":
        example_risk_management()
    elif choice == "4":
        example_spot_trading()
        print("\n" * 2)
        example_futures_trading()
        print("\n" * 2)
        example_risk_management()
    else:
        print("❌ 无效选择")


if __name__ == "__main__":
    main()
