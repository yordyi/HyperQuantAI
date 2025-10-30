"""
数据模块测试脚本
测试数据采集、技术指标和数据存储
"""

import sys
import logging
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import time

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from data.collector import DataCollector, OHLCV, Ticker, resample_ohlcv
from data.indicators import (
    calculate_rsi, calculate_macd, calculate_bollinger_bands,
    calculate_moving_averages, calculate_volume_indicators,
    calculate_atr, calculate_all_indicators
)
from data.storage import DataStorage


# ==================== Mock类（用于测试） ====================

class MockExchangeClient:
    """模拟交易所客户端"""

    def get_ticker(self, symbol):
        """模拟获取行情"""
        return {
            'last': 50000,
            'bid': 49990,
            'ask': 50010,
            'high_24h': 51000,
            'low_24h': 49000,
            'volume_24h': 1000,
            'quote_volume_24h': 50000000,
            'change_24h': 0.02
        }

    def get_orderbook(self, symbol, depth):
        """模拟获取订单簿"""
        return {
            'bids': [[49990, 1.0], [49980, 2.0], [49970, 1.5]],
            'asks': [[50010, 1.0], [50020, 2.0], [50030, 1.5]]
        }

    def get_klines(self, symbol, interval, limit, start_time=None, end_time=None):
        """模拟获取K线"""
        klines = []
        base_time = int(time.time() * 1000) - limit * 3600000  # 假设1小时

        for i in range(limit):
            timestamp = base_time + i * 3600000
            open_price = 50000 + np.random.randn() * 100
            close_price = open_price + np.random.randn() * 100
            high_price = max(open_price, close_price) + abs(np.random.randn() * 50)
            low_price = min(open_price, close_price) - abs(np.random.randn() * 50)
            volume = 100 + abs(np.random.randn() * 50)

            klines.append([
                timestamp,
                open_price,
                high_price,
                low_price,
                close_price,
                volume,
                volume * close_price,  # quote_volume
                np.random.randint(50, 200)  # trades
            ])

        return klines


# ==================== 测试函数 ====================

def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def test_data_collector_initialization():
    """测试 1: 数据采集器初始化"""
    print("\n" + "=" * 50)
    print("测试 1: 数据采集器初始化")
    print("=" * 50)

    try:
        exchange = MockExchangeClient()
        config = {
            'cache_size': 1000,
            'rate_limit': 0.1,
            'retry_times': 3
        }

        collector = DataCollector(exchange, config)

        print(f"✅ 数据采集器初始化成功")
        print(f"   缓存大小: {collector.cache_size}")
        print(f"   速率限制: {collector.rate_limit}秒")
        return True, collector
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        return False, None


def test_collect_realtime_data(collector):
    """测试 2: 采集实时数据"""
    print("\n" + "=" * 50)
    print("测试 2: 采集实时数据")
    print("=" * 50)

    try:
        data = collector.collect_realtime_data(
            symbol='BTC',
            include_ticker=True,
            include_orderbook=True,
            orderbook_depth=5
        )

        if data and 'ticker' in data:
            ticker = data['ticker']
            print(f"✅ 采集成功")
            print(f"   最新价: ${ticker['last']}")
            print(f"   买一价: ${ticker['bid']}")
            print(f"   卖一价: ${ticker['ask']}")
            print(f"   24h涨跌: {ticker['change_24h']:.2%}")

            if 'orderbook' in data:
                orderbook = data['orderbook']
                print(f"   订单簿深度: {len(orderbook['bids'])} / {len(orderbook['asks'])}")
                print(f"   买卖价差: ${orderbook['spread']:.2f}")

            return True
        else:
            print(f"❌ 采集失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_collect_historical_data(collector):
    """测试 3: 采集历史数据"""
    print("\n" + "=" * 50)
    print("测试 3: 采集历史数据")
    print("=" * 50)

    try:
        df = collector.collect_historical_data(
            symbol='BTC',
            timeframe='1h',
            limit=100
        )

        if not df.empty:
            print(f"✅ 采集成功: {len(df)} 条数据")
            print(f"   时间范围: {df.index[0]} 到 {df.index[-1]}")
            print(f"   列: {list(df.columns)}")
            print(f"\n   最近5条数据:")
            print(df.tail())
            return True, df
        else:
            print(f"❌ 采集失败")
            return False, None

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False, None


def test_websocket_subscribe(collector):
    """测试 4: WebSocket订阅"""
    print("\n" + "=" * 50)
    print("测试 4: WebSocket订阅")
    print("=" * 50)

    try:
        # 定义回调函数
        def on_data(data):
            print(f"   📡 收到数据: {data.get('type')} @ {data.get('timestamp')}")

        # 订阅
        success = collector.subscribe_websocket(
            symbol='BTC',
            channels=['ticker', 'trades'],
            callback=on_data
        )

        if success:
            print(f"✅ 订阅成功")
            print(f"   等待数据...")
            time.sleep(3)  # 等待数据

            # 取消订阅
            collector.unsubscribe_websocket('BTC', ['ticker', 'trades'])
            print(f"✅ 取消订阅成功")
            return True
        else:
            print(f"❌ 订阅失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_calculate_rsi():
    """测试 5: 计算RSI"""
    print("\n" + "=" * 50)
    print("测试 5: 计算RSI指标")
    print("=" * 50)

    try:
        # 生成测试数据
        prices = pd.Series(np.random.randn(100).cumsum() + 50000)

        # 计算RSI
        rsi = calculate_rsi(prices, period=14)

        if not rsi.empty:
            print(f"✅ RSI计算成功")
            print(f"   最新RSI: {rsi.iloc[-1]:.2f}")
            print(f"   最近5个值:")
            print(rsi.tail())

            # 验证范围
            if rsi.min() >= 0 and rsi.max() <= 100:
                print(f"   ✅ RSI范围正确 (0-100)")
                return True
            else:
                print(f"   ❌ RSI范围异常")
                return False
        else:
            print(f"❌ RSI计算失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_calculate_macd():
    """测试 6: 计算MACD"""
    print("\n" + "=" * 50)
    print("测试 6: 计算MACD指标")
    print("=" * 50)

    try:
        # 生成测试数据
        prices = pd.Series(np.random.randn(100).cumsum() + 50000)

        # 计算MACD
        macd_result = calculate_macd(prices, fast_period=12, slow_period=26, signal_period=9)

        if not macd_result.macd.empty:
            print(f"✅ MACD计算成功")
            print(f"   MACD线: {macd_result.macd.iloc[-1]:.2f}")
            print(f"   信号线: {macd_result.signal.iloc[-1]:.2f}")
            print(f"   柱状图: {macd_result.histogram.iloc[-1]:.2f}")
            return True
        else:
            print(f"❌ MACD计算失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_calculate_bollinger_bands():
    """测试 7: 计算布林带"""
    print("\n" + "=" * 50)
    print("测试 7: 计算布林带")
    print("=" * 50)

    try:
        # 生成测试数据
        prices = pd.Series(np.random.randn(100).cumsum() + 50000)

        # 计算布林带
        bb_result = calculate_bollinger_bands(prices, period=20, std_dev=2.0)

        if not bb_result.middle.empty:
            print(f"✅ 布林带计算成功")
            print(f"   上轨: ${bb_result.upper.iloc[-1]:.2f}")
            print(f"   中轨: ${bb_result.middle.iloc[-1]:.2f}")
            print(f"   下轨: ${bb_result.lower.iloc[-1]:.2f}")

            # 验证上轨>中轨>下轨
            if bb_result.upper.iloc[-1] > bb_result.middle.iloc[-1] > bb_result.lower.iloc[-1]:
                print(f"   ✅ 布林带顺序正确")
                return True
            else:
                print(f"   ❌ 布林带顺序异常")
                return False
        else:
            print(f"❌ 布林带计算失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_calculate_moving_averages():
    """测试 8: 计算移动平均线"""
    print("\n" + "=" * 50)
    print("测试 8: 计算移动平均线")
    print("=" * 50)

    try:
        # 生成测试数据
        prices = pd.Series(np.random.randn(200).cumsum() + 50000)

        # 计算移动平均线
        ma_result = calculate_moving_averages(prices, periods=[20, 50, 200], ma_type='both')

        if ma_result.sma:
            print(f"✅ 移动平均线计算成功")
            for period in [20, 50, 200]:
                sma_val = ma_result.sma[period].iloc[-1]
                ema_val = ma_result.ema[period].iloc[-1]
                print(f"   MA{period}: SMA=${sma_val:.2f}, EMA=${ema_val:.2f}")
            return True
        else:
            print(f"❌ 移动平均线计算失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_calculate_volume_indicators():
    """测试 9: 计算成交量指标"""
    print("\n" + "=" * 50)
    print("测试 9: 计算成交量指标")
    print("=" * 50)

    try:
        # 生成测试数据
        n = 100
        data = pd.DataFrame({
            'open': np.random.randn(n).cumsum() + 50000,
            'high': np.random.randn(n).cumsum() + 50100,
            'low': np.random.randn(n).cumsum() + 49900,
            'close': np.random.randn(n).cumsum() + 50000,
            'volume': abs(np.random.randn(n) * 100)
        })

        # 确保high最高, low最低
        data['high'] = data[['open', 'close', 'high']].max(axis=1)
        data['low'] = data[['open', 'close', 'low']].min(axis=1)

        # 计算成交量指标
        vol_result = calculate_volume_indicators(data)

        if not vol_result.obv.empty:
            print(f"✅ 成交量指标计算成功")
            print(f"   OBV: {vol_result.obv.iloc[-1]:.2f}")
            print(f"   VWAP: ${vol_result.vwap.iloc[-1]:.2f}")
            print(f"   成交量SMA: {vol_result.volume_sma.iloc[-1]:.2f}")
            return True
        else:
            print(f"❌ 成交量指标计算失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_calculate_all_indicators():
    """测试 10: 计算所有指标"""
    print("\n" + "=" * 50)
    print("测试 10: 计算所有指标")
    print("=" * 50)

    try:
        # 生成测试数据
        n = 200
        data = pd.DataFrame({
            'open': np.random.randn(n).cumsum() + 50000,
            'high': np.random.randn(n).cumsum() + 50100,
            'low': np.random.randn(n).cumsum() + 49900,
            'close': np.random.randn(n).cumsum() + 50000,
            'volume': abs(np.random.randn(n) * 100),
            'timestamp': [int(time.time() * 1000) + i * 3600000 for i in range(n)]
        })

        # 确保high最高, low最低
        data['high'] = data[['open', 'close', 'high']].max(axis=1)
        data['low'] = data[['open', 'close', 'low']].min(axis=1)

        # 计算所有指标
        result = calculate_all_indicators(data)

        # 检查新增的列
        new_columns = set(result.columns) - set(data.columns)

        print(f"✅ 所有指标计算成功")
        print(f"   原始列: {len(data.columns)}")
        print(f"   新增指标: {len(new_columns)}")
        print(f"   指标列表: {sorted(new_columns)}")

        return True, result

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False, None


def test_data_storage_initialization():
    """测试 11: 数据存储初始化"""
    print("\n" + "=" * 50)
    print("测试 11: 数据存储初始化")
    print("=" * 50)

    try:
        storage = DataStorage(db_path='data/test_trading.db')

        print(f"✅ 数据存储初始化成功")
        print(f"   数据库路径: {storage.db_path}")
        return True, storage

    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        return False, None


def test_save_market_data(storage, data):
    """测试 12: 保存市场数据"""
    print("\n" + "=" * 50)
    print("测试 12: 保存市场数据")
    print("=" * 50)

    try:
        if data is None:
            # 生成测试数据
            n = 100
            data = pd.DataFrame({
                'timestamp': [int(time.time() * 1000) + i * 3600000 for i in range(n)],
                'open': np.random.randn(n).cumsum() + 50000,
                'high': np.random.randn(n).cumsum() + 50100,
                'low': np.random.randn(n).cumsum() + 49900,
                'close': np.random.randn(n).cumsum() + 50000,
                'volume': abs(np.random.randn(n) * 100)
            })

        saved = storage.save_market_data('BTC', data, timeframe='1h')

        if saved > 0:
            print(f"✅ 保存成功: {saved} 条数据")
            return True
        else:
            print(f"❌ 保存失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_get_historical_data(storage):
    """测试 13: 获取历史数据"""
    print("\n" + "=" * 50)
    print("测试 13: 获取历史数据")
    print("=" * 50)

    try:
        df = storage.get_historical_data(
            symbol='BTC',
            timeframe='1h',
            limit=50
        )

        if not df.empty:
            print(f"✅ 获取成功: {len(df)} 条数据")
            print(f"   时间范围: {df.index[0]} 到 {df.index[-1]}")
            print(f"\n   最近5条:")
            print(df.tail())
            return True
        else:
            print(f"❌ 获取失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_save_trade_record(storage):
    """测试 14: 保存交易记录"""
    print("\n" + "=" * 50)
    print("测试 14: 保存交易记录")
    print("=" * 50)

    try:
        trade = {
            'trade_id': 'TEST_TRADE_001',
            'symbol': 'BTC',
            'side': 'long',
            'order_type': 'MARKET',
            'size': 0.1,
            'entry_price': 50000,
            'exit_price': 52000,
            'leverage': 5,
            'stop_loss': 48000,
            'take_profit': 55000,
            'realized_pnl': 200,
            'fee': 10,
            'status': 'closed',
            'opened_at': datetime.utcnow(),
            'closed_at': datetime.utcnow() + timedelta(hours=2),
            'strategy': 'test_strategy',
            'metadata': {'signal_confidence': 0.85}
        }

        success = storage.save_trade_record(trade)

        if success:
            print(f"✅ 保存成功")
            print(f"   交易ID: {trade['trade_id']}")
            print(f"   盈亏: ${trade['realized_pnl']}")
            return True
        else:
            print(f"❌ 保存失败")
            return False

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_get_trade_records(storage):
    """测试 15: 获取交易记录"""
    print("\n" + "=" * 50)
    print("测试 15: 获取交易记录")
    print("=" * 50)

    try:
        df = storage.get_trade_records(symbol='BTC', status='closed', limit=10)

        if not df.empty:
            print(f"✅ 获取成功: {len(df)} 条记录")
            print(f"\n   交易记录:")
            for _, trade in df.iterrows():
                print(f"   - {trade['trade_id']}: {trade['side']} "
                      f"${trade['entry_price']} -> ${trade['exit_price']} "
                      f"盈亏=${trade['realized_pnl']}")
            return True
        else:
            print(f"⚠️  暂无交易记录")
            return True

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def test_trading_statistics(storage):
    """测试 16: 交易统计"""
    print("\n" + "=" * 50)
    print("测试 16: 交易统计")
    print("=" * 50)

    try:
        stats = storage.get_trading_statistics()

        print(f"交易统计:")
        print(f"  总交易数: {stats.get('total_trades', 0)}")
        print(f"  盈利次数: {stats.get('winning_trades', 0)}")
        print(f"  亏损次数: {stats.get('losing_trades', 0)}")
        print(f"  胜率: {stats.get('win_rate', 0):.1f}%")
        print(f"  总盈亏: ${stats.get('total_pnl', 0):.2f}")
        print(f"  总手续费: ${stats.get('total_fees', 0):.2f}")
        print(f"  净盈亏: ${stats.get('net_pnl', 0):.2f}")
        print(f"  平均盈利: ${stats.get('avg_win', 0):.2f}")
        print(f"  平均亏损: ${stats.get('avg_loss', 0):.2f}")
        print(f"  盈亏比: {stats.get('profit_factor', 0):.2f}")

        print(f"\n✅ 统计获取成功")
        return True

    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 50)
    print("数据模块测试")
    print("=" * 50)

    # 设置日志
    setup_logging()

    # 运行测试
    results = {}

    # 数据采集器测试
    init_ok, collector = test_data_collector_initialization()
    results["数据采集器初始化"] = init_ok

    if collector:
        results["采集实时数据"] = test_collect_realtime_data(collector)
        hist_ok, hist_data = test_collect_historical_data(collector)
        results["采集历史数据"] = hist_ok
        results["WebSocket订阅"] = test_websocket_subscribe(collector)

    # 技术指标测试
    results["RSI指标"] = test_calculate_rsi()
    results["MACD指标"] = test_calculate_macd()
    results["布林带"] = test_calculate_bollinger_bands()
    results["移动平均线"] = test_calculate_moving_averages()
    results["成交量指标"] = test_calculate_volume_indicators()
    all_ind_ok, all_ind_data = test_calculate_all_indicators()
    results["所有指标"] = all_ind_ok

    # 数据存储测试
    storage_ok, storage = test_data_storage_initialization()
    results["数据存储初始化"] = storage_ok

    if storage:
        results["保存市场数据"] = test_save_market_data(storage, all_ind_data)
        results["获取历史数据"] = test_get_historical_data(storage)
        results["保存交易记录"] = test_save_trade_record(storage)
        results["获取交易记录"] = test_get_trade_records(storage)
        results["交易统计"] = test_trading_statistics(storage)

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
