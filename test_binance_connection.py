#!/usr/bin/env python3
"""
Binance 连接测试脚本
测试 Binance 现货和合约功能
"""

import os
import sys
from decimal import Decimal

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(__file__))

from core.binance_exchange import BinanceExchange, OrderRequest


def test_futures():
    """测试 Binance 合约功能"""
    print("=" * 80)
    print("🧪 测试 Binance U 本位合约")
    print("=" * 80)
    print()

    # 从环境变量读取凭证
    api_key = os.getenv('BINANCE_API_KEY')
    api_secret = os.getenv('BINANCE_API_SECRET')

    if not api_key or not api_secret:
        print("❌ 错误: 请设置环境变量 BINANCE_API_KEY 和 BINANCE_API_SECRET")
        print()
        print("示例:")
        print("export BINANCE_API_KEY='your_key'")
        print("export BINANCE_API_SECRET='your_secret'")
        return

    try:
        # 1. 初始化合约交易所
        print("1️⃣  初始化 Binance 合约接口...")
        exchange = BinanceExchange(
            api_key=api_key,
            api_secret=api_secret,
            testnet=True,  # 使用测试网
            is_futures=True  # 合约交易
        )
        print("   ✅ 初始化成功\n")

        # 2. 获取账户余额
        print("2️⃣  获取账户余额...")
        balance = exchange.get_balance("USDT")
        print(f"   💰 USDT 余额: {balance:.2f}")
        print()

        # 3. 获取账户状态
        print("3️⃣  获取账户状态...")
        account = exchange.get_account_state()
        print(f"   📊 总权益: ${account.equity:.2f}")
        print(f"   💵 可用余额: ${account.available_balance:.2f}")
        print(f"   📈 未实现盈亏: ${account.unrealized_pnl:.2f}")
        print(f"   🔒 已用保证金: ${account.margin_used:.2f}")
        print()

        # 4. 获取当前价格
        print("4️⃣  获取 BTC 价格...")
        btc_price = exchange.get_ticker_price("BTCUSDT")
        print(f"   💲 BTC 价格: ${btc_price:.2f}")
        print()

        # 5. 获取持仓
        print("5️⃣  获取当前持仓...")
        if account.positions:
            print(f"   持仓数量: {len(account.positions)}")
            for pos in account.positions:
                side = "多头" if pos.size > 0 else "空头"
                print(f"   - {pos.symbol}: {side} | 数量: {abs(pos.size):.4f} | 入场价: ${pos.entry_price:.2f} | 盈亏: ${pos.unrealized_pnl:.2f}")
        else:
            print("   ℹ️  当前无持仓")
        print()

        # 6. 获取未成交订单
        print("6️⃣  获取未成交订单...")
        open_orders = exchange.get_open_orders()
        if open_orders:
            print(f"   未成交订单数量: {len(open_orders)}")
            for order in open_orders:
                print(f"   - {order['symbol']}: {order['side']} | 价格: {order['price']} | 数量: {order['origQty']}")
        else:
            print("   ℹ️  当前无未成交订单")
        print()

        # 7. 设置杠杆
        print("7️⃣  设置 BTC 杠杆为 10x...")
        try:
            result = exchange.set_leverage("BTCUSDT", 10)
            print(f"   ✅ 杠杆设置成功: {result}")
        except Exception as e:
            print(f"   ⚠️  杠杆设置: {e}")
        print()

        # 8. 设置保证金模式
        print("8️⃣  设置全仓模式...")
        try:
            result = exchange.set_margin_type("BTCUSDT", "CROSSED")
            print(f"   ✅ 保证金模式设置成功: {result}")
        except Exception as e:
            print(f"   ⚠️  保证金模式: {e}")
        print()

        # 9. 获取 K 线数据
        print("9️⃣  获取 BTC 15 分钟 K 线数据...")
        klines = exchange.get_klines("BTCUSDT", "15m", limit=5)
        if klines:
            print(f"   获取到 {len(klines)} 条 K 线数据")
            print("   最新 K 线:")
            latest = klines[-1]
            print(f"   - 开盘: ${float(latest[1]):.2f}")
            print(f"   - 最高: ${float(latest[2]):.2f}")
            print(f"   - 最低: ${float(latest[3]):.2f}")
            print(f"   - 收盘: ${float(latest[4]):.2f}")
            print(f"   - 成交量: {float(latest[5]):.2f}")
        print()

        # 10. 获取订单簿
        print("🔟 获取订单簿（深度 5）...")
        order_book = exchange.get_order_book("BTCUSDT", limit=5)
        if order_book:
            print("   买盘（Bids）:")
            for price, qty in order_book['bids'][:3]:
                print(f"   - ${float(price):.2f} | {float(qty):.4f} BTC")
            print("   卖盘（Asks）:")
            for price, qty in order_book['asks'][:3]:
                print(f"   - ${float(price):.2f} | {float(qty):.4f} BTC")
        print()

        print("=" * 80)
        print("✅ Binance 合约接口测试完成")
        print("=" * 80)
        print()
        print("💡 提示:")
        print("   - 测试网账户通常有虚拟资金")
        print("   - 可以尝试下单测试（会使用虚拟资金）")
        print("   - 主网需要真实 API Key 和资金")
        print()

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


def test_spot():
    """测试 Binance 现货功能"""
    print("=" * 80)
    print("🧪 测试 Binance 现货")
    print("=" * 80)
    print()

    # 从环境变量读取凭证
    api_key = os.getenv('BINANCE_API_KEY')
    api_secret = os.getenv('BINANCE_API_SECRET')

    if not api_key or not api_secret:
        print("❌ 错误: 请设置环境变量 BINANCE_API_KEY 和 BINANCE_API_SECRET")
        return

    try:
        # 1. 初始化现货交易所
        print("1️⃣  初始化 Binance 现货接口...")
        exchange = BinanceExchange(
            api_key=api_key,
            api_secret=api_secret,
            testnet=True,  # 使用测试网
            is_futures=False  # 现货交易
        )
        print("   ✅ 初始化成功\n")

        # 2. 获取账户余额
        print("2️⃣  获取账户余额...")
        balance = exchange.get_balance("USDT")
        print(f"   💰 USDT 余额: {balance:.2f}")
        print()

        # 3. 获取账户状态
        print("3️⃣  获取账户状态...")
        account = exchange.get_account_state()
        print(f"   📊 总权益: ${account.equity:.2f}")
        print(f"   💵 可用余额: ${account.available_balance:.2f}")
        print()

        # 4. 获取价格
        print("4️⃣  获取 BTC 价格...")
        btc_price = exchange.get_ticker_price("BTCUSDT")
        print(f"   💲 BTC 价格: ${btc_price:.2f}")
        print()

        print("=" * 80)
        print("✅ Binance 现货接口测试完成")
        print("=" * 80)
        print()

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


def main():
    """主函数"""
    print()
    print("╔════════════════════════════════════════════════════════════════════╗")
    print("║                                                                    ║")
    print("║            🧪 Binance 交易所连接测试                               ║")
    print("║                                                                    ║")
    print("╚════════════════════════════════════════════════════════════════════╝")
    print()

    # 提示用户选择
    print("请选择测试模式:")
    print("1. 测试合约交易（U 本位永续合约）")
    print("2. 测试现货交易")
    print("3. 两个都测试")
    print()

    choice = input("请输入选择 (1/2/3, 默认 1): ").strip() or "1"

    if choice == "1":
        test_futures()
    elif choice == "2":
        test_spot()
    elif choice == "3":
        test_futures()
        print("\n" * 2)
        test_spot()
    else:
        print("❌ 无效选择")


if __name__ == "__main__":
    main()
