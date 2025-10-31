"""
风险管理器测试脚本
测试所有风控功能
"""

import sys
import logging
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.risk_manager import RiskManager, RiskLevel


def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def test_initialization():
    """测试初始化"""
    print("\n" + "=" * 50)
    print("测试 1: 初始化")
    print("=" * 50)

    config = {
        'max_position_size': 0.3,
        'max_leverage': 20,
        'max_daily_loss': 0.05,
        'min_free_margin': 0.2,
        'max_open_positions': 3,
        'risk_per_trade': 0.02,
        'min_risk_reward_ratio': 2.0
    }

    try:
        manager = RiskManager(config)
        print(f"✅ 风险管理器初始化成功")
        print(f"   最大仓位: {manager.max_position_size:.1%}")
        print(f"   最大杠杆: {manager.max_leverage}x")
        print(f"   最大日亏损: {manager.max_daily_loss:.1%}")
        return manager, True
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        return None, False


def test_position_size_calculation(manager: RiskManager):
    """测试仓位计算"""
    print("\n" + "=" * 50)
    print("测试 2: 仓位计算")
    print("=" * 50)

    # 测试用例
    test_cases = [
        {
            'name': '正常情况',
            'account_value': 10000,
            'risk_per_trade': 0.02,
            'entry_price': 50000,
            'stop_loss': 48000
        },
        {
            'name': '较小止损',
            'account_value': 10000,
            'risk_per_trade': 0.02,
            'entry_price': 50000,
            'stop_loss': 49500
        },
        {
            'name': '较大止损',
            'account_value': 10000,
            'risk_per_trade': 0.02,
            'entry_price': 50000,
            'stop_loss': 45000
        }
    ]

    passed = 0
    for case in test_cases:
        try:
            size = manager.calculate_position_size(
                case['account_value'],
                case['risk_per_trade'],
                case['entry_price'],
                case['stop_loss']
            )

            risk = abs(case['entry_price'] - case['stop_loss'])
            value = size * case['entry_price']
            ratio = value / case['account_value']

            print(f"\n{case['name']}:")
            print(f"  入场价: ${case['entry_price']}")
            print(f"  止损价: ${case['stop_loss']}")
            print(f"  止损距离: ${risk}")
            print(f"  计算仓位: {size:.6f}")
            print(f"  仓位价值: ${value:.2f}")
            print(f"  占比: {ratio:.2%}")

            if size > 0:
                print(f"  ✅ 计算成功")
                passed += 1
            else:
                print(f"  ❌ 仓位为零")

        except Exception as e:
            print(f"  ❌ 计算失败: {e}")

    return passed == len(test_cases)


def test_signal_check_pass(manager: RiskManager):
    """测试信号检查（应该通过）"""
    print("\n" + "=" * 50)
    print("测试 3: 信号检查 - 正常信号")
    print("=" * 50)

    # 设置起始余额
    manager.set_starting_balance(10000)

    signal = {
        'action': 'BUY',
        'symbol': 'BTC',
        'entry_price': 50000,
        'stop_loss': 48000,
        'take_profit': 55000,
        'position_size': 0.05,
        'leverage': 5
    }

    account_state = {
        'equity': 10000,
        'available_balance': 8000,
        'margin_used': 2000,
        'positions': []
    }

    try:
        result = manager.check_signal(signal, account_state)

        print(f"检查结果: {'✅ 通过' if result.is_safe else '❌ 拒绝'}")
        print(f"风险等级: {result.risk_level.value}")
        print(f"原因: {result.reason}")

        print(f"\n详细检查项:")
        for name, check in result.details.items():
            status = "✅" if check['passed'] else "❌"
            print(f"  {status} {name}: {check['reason']}")

        return result.is_safe

    except Exception as e:
        print(f"❌ 检查失败: {e}")
        return False


def test_signal_check_fail(manager: RiskManager):
    """测试信号检查（应该拒绝）"""
    print("\n" + "=" * 50)
    print("测试 4: 信号检查 - 异常信号")
    print("=" * 50)

    test_cases = [
        {
            'name': '仓位过大',
            'signal': {
                'action': 'BUY',
                'symbol': 'BTC',
                'entry_price': 50000,
                'stop_loss': 48000,
                'take_profit': 55000,
                'position_size': 0.5,  # 太大
                'leverage': 5
            },
            'account': {
                'equity': 10000,
                'available_balance': 8000,
                'margin_used': 2000,
                'positions': []
            }
        },
        {
            'name': '杠杆过高',
            'signal': {
                'action': 'BUY',
                'symbol': 'ETH',
                'entry_price': 3000,
                'stop_loss': 2900,
                'take_profit': 3200,
                'position_size': 0.1,
                'leverage': 50  # 太高
            },
            'account': {
                'equity': 10000,
                'available_balance': 8000,
                'margin_used': 2000,
                'positions': []
            }
        },
        {
            'name': '持仓数过多',
            'signal': {
                'action': 'BUY',
                'symbol': 'SOL',
                'entry_price': 100,
                'stop_loss': 95,
                'take_profit': 110,
                'position_size': 1,
                'leverage': 5
            },
            'account': {
                'equity': 10000,
                'available_balance': 2000,
                'margin_used': 8000,
                'positions': [
                    {'symbol': 'BTC'},
                    {'symbol': 'ETH'},
                    {'symbol': 'BNB'}
                ]
            }
        },
        {
            'name': '盈亏比太低',
            'signal': {
                'action': 'BUY',
                'symbol': 'AVAX',
                'entry_price': 50,
                'stop_loss': 48,
                'take_profit': 51,  # 盈亏比<2
                'position_size': 0.1,
                'leverage': 5
            },
            'account': {
                'equity': 10000,
                'available_balance': 8000,
                'margin_used': 2000,
                'positions': []
            }
        }
    ]

    passed = 0
    for case in test_cases:
        print(f"\n{case['name']}:")
        try:
            result = manager.check_signal(case['signal'], case['account'])

            if not result.is_safe:
                print(f"  ✅ 正确拒绝")
                print(f"  原因: {result.reason}")
                passed += 1
            else:
                print(f"  ❌ 错误通过（应该拒绝）")

        except Exception as e:
            print(f"  ❌ 检查出错: {e}")

    return passed == len(test_cases)


def test_daily_pnl_tracking(manager: RiskManager):
    """测试每日盈亏追踪"""
    print("\n" + "=" * 50)
    print("测试 5: 每日盈亏追踪")
    print("=" * 50)

    # 设置起始余额
    manager.set_starting_balance(10000)

    # 模拟交易
    trades = [
        {'realized_pnl': 200, 'is_win': True},
        {'realized_pnl': -100, 'is_win': False},
        {'realized_pnl': 150, 'is_win': True},
        {'realized_pnl': -50, 'is_win': False},
        {'realized_pnl': 300, 'is_win': True}
    ]

    print("模拟交易:")
    for i, trade in enumerate(trades, 1):
        manager.update_daily_pnl(
            realized_pnl=trade['realized_pnl'],
            is_win=trade['is_win']
        )
        print(f"  交易 {i}: {'✅ 盈利' if trade['is_win'] else '❌ 亏损'} ${trade['realized_pnl']}")

    # 获取摘要
    summary = manager.get_daily_summary()

    print(f"\n每日统计:")
    print(f"  起始余额: ${summary['starting_balance']:.2f}")
    print(f"  已实现盈亏: ${summary['realized_pnl']:.2f}")
    print(f"  盈亏百分比: {summary['pnl_percent']:.2%}")
    print(f"  交易次数: {summary['trade_count']}")
    print(f"  盈利次数: {summary['win_count']}")
    print(f"  亏损次数: {summary['loss_count']}")
    print(f"  胜率: {summary['win_rate']:.1%}")

    # 检查统计准确性
    total_pnl = sum(t['realized_pnl'] for t in trades)
    if abs(summary['realized_pnl'] - total_pnl) < 0.01:
        print(f"\n✅ 盈亏追踪准确")
        return True
    else:
        print(f"\n❌ 盈亏追踪不准确")
        return False


def test_daily_loss_limit(manager: RiskManager):
    """测试每日亏损限制"""
    print("\n" + "=" * 50)
    print("测试 6: 每日亏损限制")
    print("=" * 50)

    # 重置追踪器
    manager.reset_daily_tracker()
    manager.set_starting_balance(10000)

    # 模拟大额亏损
    print("模拟大额亏损 -$600...")
    manager.update_daily_pnl(realized_pnl=-600)

    # 检查限制
    is_safe, reason = manager.check_daily_loss_limit()

    print(f"检查结果: {'✅ 安全' if is_safe else '❌ 触及限制'}")
    print(f"原因: {reason}")

    summary = manager.get_daily_summary()
    print(f"当前盈亏: {summary['pnl_percent']:.2%}")
    print(f"限制阈值: {manager.max_daily_loss:.2%}")

    # 应该触及限制
    if not is_safe:
        print(f"\n✅ 正确检测到亏损限制")
        return True
    else:
        print(f"\n❌ 未能检测到亏损限制")
        return False


def test_emergency_stop(manager: RiskManager):
    """测试紧急停止"""
    print("\n" + "=" * 50)
    print("测试 7: 紧急停止机制")
    print("=" * 50)

    # 触发紧急停止
    print("触发紧急停止...")
    manager.emergency_stop("测试紧急停止")

    if manager.is_emergency_stopped():
        print(f"✅ 紧急停止已激活")
        print(f"   原因: {manager.emergency_stop_reason}")
    else:
        print(f"❌ 紧急停止未激活")
        return False

    # 尝试检查信号（应该被拒绝）
    signal = {
        'action': 'BUY',
        'symbol': 'BTC',
        'entry_price': 50000,
        'stop_loss': 48000,
        'take_profit': 55000,
        'position_size': 0.05,
        'leverage': 5
    }

    account_state = {
        'equity': 10000,
        'available_balance': 8000,
        'margin_used': 2000,
        'positions': []
    }

    print("\n尝试在紧急停止期间检查信号...")
    result = manager.check_signal(signal, account_state)

    if not result.is_safe and result.risk_level == RiskLevel.CRITICAL:
        print(f"✅ 正确拒绝信号")
        print(f"   原因: {result.reason}")
    else:
        print(f"❌ 未能拒绝信号")
        return False

    # 恢复交易
    print("\n恢复交易...")
    manager.resume_trading()

    if not manager.is_emergency_stopped():
        print(f"✅ 交易已恢复")
        return True
    else:
        print(f"❌ 交易未能恢复")
        return False


def test_risk_statistics(manager: RiskManager):
    """测试风险统计"""
    print("\n" + "=" * 50)
    print("测试 8: 风险统计")
    print("=" * 50)

    try:
        stats = manager.get_risk_statistics()

        print(f"风险统计:")
        print(f"  紧急停止: {stats['emergency_stopped']}")

        print(f"\n配置参数:")
        for key, value in stats['config'].items():
            if isinstance(value, float):
                if value < 1:
                    print(f"  {key}: {value:.1%}")
                else:
                    print(f"  {key}: {value:.2f}")
            else:
                print(f"  {key}: {value}")

        print(f"\n每日统计:")
        daily = stats['daily_summary']
        print(f"  日期: {daily.get('date', 'N/A')}")
        print(f"  交易次数: {daily.get('trade_count', 0)}")
        print(f"  胜率: {daily.get('win_rate', 0):.1%}")

        print(f"\n✅ 统计获取成功")
        return True

    except Exception as e:
        print(f"❌ 统计获取失败: {e}")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 50)
    print("风险管理器测试")
    print("=" * 50)

    # 设置日志
    setup_logging()

    # 初始化
    manager, init_ok = test_initialization()
    if not manager:
        return

    # 运行测试
    results = {
        "初始化": init_ok,
        "仓位计算": test_position_size_calculation(manager),
        "信号检查-通过": test_signal_check_pass(manager),
        "信号检查-拒绝": test_signal_check_fail(manager),
        "盈亏追踪": test_daily_pnl_tracking(manager),
        "亏损限制": test_daily_loss_limit(manager),
        "紧急停止": test_emergency_stop(manager),
        "风险统计": test_risk_statistics(manager),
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
