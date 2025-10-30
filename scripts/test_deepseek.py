"""
DeepSeek AI 引擎测试脚本
测试市场分析、策略审查和交易复盘功能
"""

import os
import sys
import logging
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.ai_engine import (
    DeepSeekEngine,
    TradingSignal,
    safe_parse_json
)
from dotenv import load_dotenv


def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def test_safe_parse_json():
    """测试 JSON 解析"""
    print("\n" + "=" * 50)
    print("测试 1: JSON 解析")
    print("=" * 50)

    test_cases = [
        # 标准 JSON
        ('{"action": "BUY", "confidence": 0.8}', True),
        # JSON 代码块
        ('```json\n{"action": "SELL"}\n```', True),
        # 混合文本中的 JSON
        ('这是一些文本 {"action": "HOLD"} 更多文本', True),
        # 无效 JSON
        ('this is not json', False),
    ]

    passed = 0
    for text, should_succeed in test_cases:
        result = safe_parse_json(text)
        success = result is not None

        if success == should_succeed:
            print(f"✅ 测试通过: {text[:50]}...")
            passed += 1
        else:
            print(f"❌ 测试失败: {text[:50]}...")

    print(f"\n通过率: {passed}/{len(test_cases)}")
    return passed == len(test_cases)


def test_market_analysis(engine: DeepSeekEngine):
    """测试市场分析"""
    print("\n" + "=" * 50)
    print("测试 2: 市场分析")
    print("=" * 50)

    # 模拟市场数据
    market_data = {
        "symbol": "BTC",
        "price": 50000.0,
        "volume_24h": 1000000000.0,
        "change_24h": 2.5,
        "trend": "上涨",
        "support": 48000.0,
        "resistance": 52000.0,
        "rsi": 65.0,
        "macd": "多头",
        "orderbook_depth": {
            "bid_volume": 500000,
            "ask_volume": 450000
        }
    }

    account_state = {
        "equity": 10000.0,
        "available_balance": 8000.0,
        "positions": []
    }

    try:
        print("正在调用 DeepSeek API 分析市场...")
        signal = engine.analyze_market(market_data, account_state)

        if signal:
            print(f"✅ 市场分析成功")
            print(f"   操作: {signal.action}")
            print(f"   交易对: {signal.symbol}")
            print(f"   信心度: {signal.confidence:.2%}")
            print(f"   入场价: ${signal.entry_price}" if signal.entry_price else "   入场价: 未指定")
            print(f"   止损价: ${signal.stop_loss}" if signal.stop_loss else "   止损价: 未指定")
            print(f"   止盈价: ${signal.take_profit}" if signal.take_profit else "   止盈价: 未指定")
            print(f"\n   推理过程:")
            print(f"   {signal.reasoning[:200]}...")
            return True
        else:
            print("❌ 市场分析失败")
            return False

    except Exception as e:
        print(f"❌ 市场分析出错: {e}")
        return False


def test_signal_review(engine: DeepSeekEngine):
    """测试信号审查"""
    print("\n" + "=" * 50)
    print("测试 3: 信号审查")
    print("=" * 50)

    # 模拟交易信号
    signal = TradingSignal(
        action="BUY",
        symbol="BTC",
        confidence=0.75,
        entry_price=50000.0,
        stop_loss=48000.0,
        take_profit=55000.0,
        position_size=0.1,
        reasoning="技术指标显示多头趋势，RSI未超买，成交量支持上涨",
        timestamp="2025-01-31T10:00:00"
    )

    account_state = {
        "equity": 10000.0,
        "available_balance": 8000.0,
        "margin_used": 2000.0,
        "positions": []
    }

    try:
        print("正在调用 DeepSeek API 审查信号...")
        review = engine.review_signal(signal, account_state)

        if review:
            print(f"✅ 信号审查成功")
            print(f"   审查结果: {'批准' if review.approved else '拒绝'}")
            print(f"   风险评分: {review.risk_score:.2f}/1.0")
            print(f"   建议数量: {len(review.suggestions)}")

            if review.suggestions:
                print(f"\n   建议:")
                for i, suggestion in enumerate(review.suggestions[:3], 1):
                    print(f"   {i}. {suggestion}")

            if review.adjusted_signal:
                print(f"\n   调整后信号:")
                print(f"   - 操作: {review.adjusted_signal.action}")
                print(f"   - 信心度: {review.adjusted_signal.confidence:.2%}")

            return True
        else:
            print("❌ 信号审查失败")
            return False

    except Exception as e:
        print(f"❌ 信号审查出错: {e}")
        return False


def test_post_trade_review(engine: DeepSeekEngine):
    """测试交易复盘"""
    print("\n" + "=" * 50)
    print("测试 4: 交易复盘")
    print("=" * 50)

    # 模拟交易记录
    trade_record = {
        "symbol": "BTC",
        "action": "BUY",
        "entry_price": 50000.0,
        "exit_price": 52000.0,
        "position_size": 0.1,
        "entry_time": "2025-01-31T10:00:00",
        "exit_time": "2025-01-31T16:00:00",
        "pnl": 200.0,
        "pnl_percent": 4.0,
        "stop_loss": 48000.0,
        "take_profit": 55000.0,
        "actual_reason": "达到止盈目标"
    }

    market_context = {
        "trend": "上涨趋势",
        "volatility": "中等",
        "major_events": "无重大事件",
        "market_sentiment": "乐观"
    }

    try:
        print("正在调用 DeepSeek API 进行复盘...")
        analysis = engine.post_trade_review(trade_record, market_context)

        if analysis:
            print(f"✅ 交易复盘成功")
            print(f"   表现评级: {analysis.performance_rating}")
            print(f"   经验教训: {len(analysis.lessons_learned)} 条")
            print(f"   发现错误: {len(analysis.mistakes)} 条")
            print(f"   改进建议: {len(analysis.improvements)} 条")

            if analysis.lessons_learned:
                print(f"\n   经验教训:")
                for i, lesson in enumerate(analysis.lessons_learned[:3], 1):
                    print(f"   {i}. {lesson}")

            if analysis.improvements:
                print(f"\n   改进建议:")
                for i, improvement in enumerate(analysis.improvements[:3], 1):
                    print(f"   {i}. {improvement}")

            print(f"\n   详细分析:")
            print(f"   {analysis.detailed_analysis[:200]}...")

            return True
        else:
            print("❌ 交易复盘失败")
            return False

    except Exception as e:
        print(f"❌ 交易复盘出错: {e}")
        return False


def test_caching(engine: DeepSeekEngine):
    """测试缓存功能"""
    print("\n" + "=" * 50)
    print("测试 5: 缓存功能")
    print("=" * 50)

    market_data = {
        "symbol": "ETH",
        "price": 3000.0,
        "volume_24h": 500000000.0,
        "trend": "横盘"
    }

    account_state = {
        "equity": 10000.0,
        "available_balance": 8000.0
    }

    try:
        # 第一次调用（应该调用 API）
        print("第一次调用（无缓存）...")
        import time
        start_time = time.time()
        signal1 = engine.analyze_market(market_data, account_state)
        time1 = time.time() - start_time

        if not signal1:
            print("❌ 第一次调用失败")
            return False

        print(f"✅ 第一次调用成功（耗时: {time1:.2f}秒）")

        # 第二次调用（应该使用缓存）
        print("第二次调用（使用缓存）...")
        start_time = time.time()
        signal2 = engine.analyze_market(market_data, account_state)
        time2 = time.time() - start_time

        if not signal2:
            print("❌ 第二次调用失败")
            return False

        print(f"✅ 第二次调用成功（耗时: {time2:.2f}秒）")

        # 验证缓存效果
        if time2 < time1 * 0.1:  # 缓存应该快得多
            print(f"✅ 缓存生效：加速 {time1/time2:.1f}x")
            return True
        else:
            print(f"⚠️  缓存可能未生效")
            return False

    except Exception as e:
        print(f"❌ 缓存测试出错: {e}")
        return False


def test_cost_tracking(engine: DeepSeekEngine):
    """测试成本追踪"""
    print("\n" + "=" * 50)
    print("测试 6: 成本追踪")
    print("=" * 50)

    try:
        # 获取统计信息
        stats = engine.get_cost_statistics()

        print(f"✅ 成本统计:")
        print(f"   总调用次数: {stats['total_calls']}")
        print(f"   总输入tokens: {stats['total_input_tokens']:,}")
        print(f"   总输出tokens: {stats['total_output_tokens']:,}")
        print(f"   总成本: ${stats['total_cost']:.6f}")

        if stats['total_calls'] > 0:
            print(f"\n   平均每次调用:")
            print(f"   - 输入tokens: {stats['avg_input_tokens']:.0f}")
            print(f"   - 输出tokens: {stats['avg_output_tokens']:.0f}")
            print(f"   - 成本: ${stats['avg_cost_per_call']:.6f}")

        return True

    except Exception as e:
        print(f"❌ 成本追踪测试出错: {e}")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 50)
    print("DeepSeek AI 引擎测试")
    print("=" * 50)

    # 设置日志
    setup_logging()

    # 加载环境变量
    load_dotenv()

    # 检查 API 密钥
    api_key = os.getenv('DEEPSEEK_API_KEY')
    if not api_key:
        print("\n❌ 错误: 未找到 DEEPSEEK_API_KEY 环境变量")
        print("请在 .env 文件中设置您的 DeepSeek API 密钥")
        print("\n获取 API 密钥: https://platform.deepseek.com")
        return

    # 初始化引擎
    print("\n初始化 DeepSeek 引擎...")
    config = {
        'api_key': api_key,
        'model': 'deepseek-chat',
        'temperature': 0.7,
        'max_tokens': 2000,
        'enable_cache': True,
        'cache_ttl': 300
    }

    try:
        engine = DeepSeekEngine(config)
        print(f"✅ 引擎初始化成功")

    except Exception as e:
        print(f"❌ 引擎初始化失败: {e}")
        return

    # 运行测试
    results = {
        "JSON解析": test_safe_parse_json(),
        "市场分析": test_market_analysis(engine),
        "信号审查": test_signal_review(engine),
        "交易复盘": test_post_trade_review(engine),
        "缓存功能": test_caching(engine),
        "成本追踪": test_cost_tracking(engine),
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
