"""
Hyperliquid 交易接口测试脚本
测试所有核心功能
"""

import os
import sys
import logging
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.exchange import HyperliquidClient, SafetyChecker
from dotenv import load_dotenv


def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def test_account_state(client: HyperliquidClient):
    """测试账户状态获取"""
    print("\n" + "=" * 50)
    print("测试 1: 获取账户状态")
    print("=" * 50)

    try:
        account = client.get_account_state()
        print(f"✅ 账户权益: ${account.equity:.2f}")
        print(f"✅ 已用保证金: ${account.margin_used:.2f}")
        print(f"✅ 可用余额: ${account.available_balance:.2f}")
        print(f"✅ 未实现盈亏: ${account.unrealized_pnl:.2f}")
        print(f"✅ 持仓数量: {len(account.positions)}")

        if account.positions:
            print("\n持仓详情:")
            for pos in account.positions:
                print(f"  - {pos.symbol}: {pos.size} @ ${pos.entry_price}")
                print(f"    盈亏: ${pos.unrealized_pnl:.2f}, 杠杆: {pos.leverage}x")

        return True

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def test_market_price(client: HyperliquidClient):
    """测试市场价格获取"""
    print("\n" + "=" * 50)
    print("测试 2: 获取市场价格")
    print("=" * 50)

    symbols = ["BTC", "ETH", "SOL"]

    for symbol in symbols:
        try:
            price = client.get_market_price(symbol)
            print(f"✅ {symbol}: ${price:.2f}")
        except Exception as e:
            print(f"❌ {symbol} 失败: {e}")
            return False

    return True


def test_market_data(client: HyperliquidClient):
    """测试完整市场数据获取"""
    print("\n" + "=" * 50)
    print("测试 3: 获取市场数据")
    print("=" * 50)

    try:
        data = client.get_market_data(
            symbol="BTC",
            interval="1h",
            lookback=10
        )

        print(f"✅ 当前价格: ${data['price']:.2f}")
        print(f"✅ 24h成交量: ${data['volume_24h']:.2f}")
        print(f"✅ K线数量: {len(data.get('klines', []))}")

        orderbook = data.get('orderbook', {})
        if orderbook:
            print(f"✅ 订单簿深度: {len(orderbook.get('levels', []))} 档")

        return True

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def test_positions(client: HyperliquidClient):
    """测试持仓查询"""
    print("\n" + "=" * 50)
    print("测试 4: 查询持仓")
    print("=" * 50)

    try:
        positions = client.get_positions()
        print(f"✅ 持仓数量: {len(positions)}")

        for pos in positions:
            print(f"\n{pos.symbol}:")
            print(f"  持仓: {pos.size}")
            print(f"  入场价: ${pos.entry_price}")
            print(f"  当前盈亏: ${pos.unrealized_pnl:.2f}")
            print(f"  杠杆: {pos.leverage}x")
            if pos.liquidation_price:
                print(f"  强平价: ${pos.liquidation_price:.2f}")

        return True

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def test_open_orders(client: HyperliquidClient):
    """测试挂单查询"""
    print("\n" + "=" * 50)
    print("测试 5: 查询挂单")
    print("=" * 50)

    try:
        orders = client.get_open_orders()
        print(f"✅ 挂单数量: {len(orders)}")

        for order in orders:
            print(f"\n订单ID: {order.get('oid')}")
            print(f"  交易对: {order.get('coin')}")
            print(f"  方向: {'买入' if order.get('side') == 'B' else '卖出'}")
            print(f"  价格: ${order.get('limitPx')}")
            print(f"  数量: {order.get('sz')}")

        return True

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def test_safety_checker():
    """测试安全检查器"""
    print("\n" + "=" * 50)
    print("测试 6: 安全检查器")
    print("=" * 50)

    from core.exchange import AccountState, Position

    # 创建模拟账户状态
    account = AccountState(
        equity=10000.0,
        margin_used=2000.0,
        available_balance=8000.0,
        unrealized_pnl=0.0,
        positions=[]
    )

    checker = SafetyChecker(
        max_position_size=1000.0,
        max_leverage=20,
        min_order_size=0.001,
        max_order_value=100000.0
    )

    # 测试用例
    test_cases = [
        ("正常订单", "BTC", 0.01, 50000.0, 10, True),
        ("数量太小", "BTC", 0.0001, 50000.0, 10, False),
        ("杠杆太高", "BTC", 0.01, 50000.0, 50, False),
        ("订单价值太大", "BTC", 100.0, 50000.0, 1, False),
        ("余额不足", "BTC", 1.0, 50000.0, 5, False),
    ]

    passed = 0
    for name, symbol, size, price, leverage, should_pass in test_cases:
        is_safe, error = checker.check_order(account, symbol, size, price, leverage)

        if is_safe == should_pass:
            print(f"✅ {name}: {'通过' if is_safe else '阻止'}")
            if error:
                print(f"   原因: {error}")
            passed += 1
        else:
            print(f"❌ {name}: 预期{'通过' if should_pass else '阻止'}，实际{'通过' if is_safe else '阻止'}")

    print(f"\n通过率: {passed}/{len(test_cases)}")
    return passed == len(test_cases)


def main():
    """主测试函数"""
    print("\n" + "=" * 50)
    print("Hyperliquid 交易接口测试")
    print("=" * 50)

    # 设置日志
    setup_logging()

    # 加载环境变量
    load_dotenv()

    # 检查私钥
    private_key = os.getenv('HYPERLIQUID_PRIVATE_KEY')
    if not private_key:
        print("\n❌ 错误: 未找到 HYPERLIQUID_PRIVATE_KEY 环境变量")
        print("请在 .env 文件中设置您的私钥")
        return

    # 初始化客户端
    print("\n初始化客户端...")
    config = {
        'private_key': private_key,
        'testnet': True,  # 使用测试网
        'timeout': 30,
        'max_retries': 3
    }

    try:
        client = HyperliquidClient(config)
        print(f"✅ 客户端初始化成功")
        print(f"   地址: {client.address}")
        print(f"   网络: {'测试网' if client.testnet else '主网'}")

    except Exception as e:
        print(f"❌ 客户端初始化失败: {e}")
        return

    # 运行测试
    results = {
        "账户状态": test_account_state(client),
        "市场价格": test_market_price(client),
        "市场数据": test_market_data(client),
        "持仓查询": test_positions(client),
        "挂单查询": test_open_orders(client),
        "安全检查": test_safety_checker(),
    }

    # 输出测试结果
    print("\n" + "=" * 50)
    print("测试结果汇总")
    print("=" * 50)

    passed = sum(results.values())
    total = len(results)

    for test_name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{test_name}: {status}")

    print(f"\n总通过率: {passed}/{total} ({passed/total*100:.1f}%)")

    if passed == total:
        print("\n🎉 所有测试通过！")
    else:
        print(f"\n⚠️  有 {total - passed} 个测试失败")


if __name__ == "__main__":
    main()
