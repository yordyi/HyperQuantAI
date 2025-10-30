# Hyperliquid 交易接口使用指南

## 概述

本文档介绍如何使用 HyperQuant AI 中的 Hyperliquid 交易接口。该接口基于官方 Python SDK 封装，提供了安全、易用的交易功能。

## 快速开始

### 1. 安装依赖

```bash
pip install eth-account eth-utils msgpack requests
```

### 2. 配置环境变量

在 `.env` 文件中添加您的私钥：

```bash
# Hyperliquid 配置
HYPERLIQUID_PRIVATE_KEY=0x你的私钥
HYPERLIQUID_TESTNET=true  # 使用测试网
```

### 3. 基础使用

```python
from core.exchange import HyperliquidClient, SafetyChecker

# 初始化客户端
config = {
    'private_key': '0x你的私钥',
    'testnet': True,
    'timeout': 30,
    'max_retries': 3
}

client = HyperliquidClient(config)

# 获取账户状态
account_state = client.get_account_state()
print(f"账户权益: ${account_state.equity:.2f}")
print(f"可用余额: ${account_state.available_balance:.2f}")
print(f"持仓数量: {len(account_state.positions)}")
```

## 核心功能

### 账户管理

#### 获取账户状态

```python
account_state = client.get_account_state()

print(f"权益: ${account_state.equity}")
print(f"已用保证金: ${account_state.margin_used}")
print(f"可用余额: ${account_state.available_balance}")
print(f"未实现盈亏: ${account_state.unrealized_pnl}")

# 查看持仓
for position in account_state.positions:
    print(f"{position.symbol}: {position.size} @ ${position.entry_price}")
    print(f"  未实现盈亏: ${position.unrealized_pnl}")
    print(f"  杠杆: {position.leverage}x")
```

### 市场数据

#### 获取市场价格

```python
# 获取单个交易对价格
btc_price = client.get_market_price("BTC")
print(f"BTC 价格: ${btc_price}")

eth_price = client.get_market_price("ETH")
print(f"ETH 价格: ${eth_price}")
```

#### 获取完整市场数据

```python
# 获取 K 线、订单簿等完整数据
market_data = client.get_market_data(
    symbol="BTC",
    interval="1h",   # 1分钟、5分钟、15分钟、1小时、4小时、1天
    lookback=100     # 回溯100根K线
)

print(f"当前价格: ${market_data['price']}")
print(f"24h成交量: ${market_data['volume_24h']}")
print(f"K线数量: {len(market_data['klines'])}")

# 订单簿
orderbook = market_data['orderbook']
print("买盘前5档:")
for level in orderbook['levels'][:5]:
    print(f"  {level['price']} x {level['size']}")
```

### 订单交易

#### 下限价单

```python
from core.exchange import TimeInForce

# 买入限价单
response = client.place_limit_order(
    symbol="BTC",
    is_buy=True,
    size=0.01,           # 0.01 BTC
    price=50000.0,       # 限价 $50,000
    reduce_only=False,   # 不限制只减仓
    time_in_force=TimeInForce.GTC,  # Good Till Cancel
    client_order_id="my_order_001"  # 可选的客户端订单ID
)

print(f"订单已提交: {response}")
```

#### 下市价单

```python
# 买入市价单
response = client.place_market_order(
    symbol="ETH",
    is_buy=True,
    size=0.1,          # 0.1 ETH
    slippage=0.05      # 允许5%滑点
)

print(f"市价单已执行: {response}")
```

#### 撤销订单

```python
# 撤销单个订单
response = client.cancel_order(
    order_id=12345,
    symbol="BTC"
)

# 撤销所有订单（特定交易对）
response = client.cancel_all_orders(symbol="BTC")

# 撤销所有订单（全部交易对）
response = client.cancel_all_orders()
```

#### 查询挂单

```python
# 获取所有挂单
all_orders = client.get_open_orders()

for order in all_orders:
    print(f"订单ID: {order['oid']}")
    print(f"交易对: {order['coin']}")
    print(f"方向: {'买入' if order['side'] == 'B' else '卖出'}")
    print(f"价格: ${order['limitPx']}")
    print(f"数量: {order['sz']}")
    print("---")

# 获取特定交易对的挂单
btc_orders = client.get_open_orders(symbol="BTC")
```

### 持仓管理

#### 查看持仓

```python
positions = client.get_positions()

for position in positions:
    print(f"交易对: {position.symbol}")
    print(f"持仓: {position.size}")
    print(f"入场价: ${position.entry_price}")
    print(f"当前盈亏: ${position.unrealized_pnl}")
    print(f"杠杆: {position.leverage}x")
    if position.liquidation_price:
        print(f"强平价: ${position.liquidation_price}")
    print("---")
```

#### 平仓

```python
# 平掉部分仓位
response = client.close_position(
    symbol="BTC",
    size=0.005,      # 平掉 0.005 BTC
    slippage=0.05
)

# 平掉全部仓位
response = client.close_position(
    symbol="BTC",
    size=None,       # None 表示全部平仓
    slippage=0.05
)

print(f"平仓已执行: {response}")
```

#### 调整杠杆

```python
# 设置 BTC 为 10 倍全仓杠杆
response = client.update_leverage(
    symbol="BTC",
    leverage=10,
    is_cross=True    # True=全仓, False=逐仓
)

# 设置 ETH 为 5 倍逐仓杠杆
response = client.update_leverage(
    symbol="ETH",
    leverage=5,
    is_cross=False
)
```

## 安全检查

使用 `SafetyChecker` 在下单前进行风险检查：

```python
from core.exchange import SafetyChecker

# 初始化安全检查器
safety_checker = SafetyChecker(
    max_position_size=1000.0,   # 最大持仓规模
    max_leverage=20,            # 最大杠杆倍数
    min_order_size=0.001,       # 最小下单数量
    max_order_value=100000.0    # 最大订单价值
)

# 获取账户状态
account_state = client.get_account_state()

# 检查订单
is_safe, error_msg = safety_checker.check_order(
    account_state=account_state,
    symbol="BTC",
    size=0.1,
    price=50000.0,
    leverage=10
)

if is_safe:
    # 安全，可以下单
    client.place_limit_order(...)
else:
    # 不安全，显示错误
    print(f"订单不安全: {error_msg}")
```

## 完整交易示例

### 示例1：简单做多策略

```python
import time
from core.exchange import HyperliquidClient, SafetyChecker, TimeInForce

# 初始化
client = HyperliquidClient(config)
safety_checker = SafetyChecker()

symbol = "BTC"
target_price = 48000.0
target_size = 0.01

# 获取账户状态
account = client.get_account_state()

# 安全检查
is_safe, error = safety_checker.check_order(
    account_state=account,
    symbol=symbol,
    size=target_size,
    price=target_price,
    leverage=5
)

if not is_safe:
    print(f"❌ 订单不安全: {error}")
    exit(1)

# 先设置杠杆
client.update_leverage(symbol=symbol, leverage=5, is_cross=True)
time.sleep(1)

# 下限价买单
order = client.place_limit_order(
    symbol=symbol,
    is_buy=True,
    size=target_size,
    price=target_price,
    time_in_force=TimeInForce.GTC
)

print(f"✅ 订单已提交: {order}")

# 监控订单状态
time.sleep(5)
positions = client.get_positions()

for pos in positions:
    if pos.symbol == symbol:
        print(f"✅ 持仓已建立: {pos.size} @ ${pos.entry_price}")
```

### 示例2：带止损止盈的交易

```python
# 建立多头仓位
entry_price = 50000.0
stop_loss_price = 49000.0   # 止损 -2%
take_profit_price = 52000.0  # 止盈 +4%

# 1. 下入场单
client.place_limit_order(
    symbol="BTC",
    is_buy=True,
    size=0.01,
    price=entry_price
)

# 2. 等待成交
time.sleep(10)

# 3. 设置止损单（卖出）
client.place_limit_order(
    symbol="BTC",
    is_buy=False,
    size=0.01,
    price=stop_loss_price,
    reduce_only=True  # 只减仓，不开新仓
)

# 4. 设置止盈单（卖出）
client.place_limit_order(
    symbol="BTC",
    is_buy=False,
    size=0.01,
    price=take_profit_price,
    reduce_only=True
)

print("✅ 止损止盈已设置")
```

### 示例3：批量管理多个交易对

```python
symbols = ["BTC", "ETH", "SOL"]

for symbol in symbols:
    try:
        # 获取价格
        price = client.get_market_price(symbol)
        print(f"{symbol}: ${price}")

        # 获取持仓
        positions = client.get_positions()
        for pos in positions:
            if pos.symbol == symbol:
                print(f"  持仓: {pos.size}, 盈亏: ${pos.unrealized_pnl}")

        # 获取挂单
        orders = client.get_open_orders(symbol=symbol)
        print(f"  挂单数: {len(orders)}")

    except Exception as e:
        print(f"❌ {symbol} 错误: {e}")

    time.sleep(0.5)  # 避免速率限制
```

## 错误处理

```python
from core.exchange import (
    HyperliquidAPIError,
    InsufficientBalanceError,
    InvalidOrderError,
    RateLimitError
)

try:
    response = client.place_limit_order(...)

except InsufficientBalanceError:
    print("余额不足")

except InvalidOrderError as e:
    print(f"无效订单: {e}")

except RateLimitError:
    print("超过速率限制，请等待后重试")
    time.sleep(60)

except HyperliquidAPIError as e:
    print(f"API 错误: {e}")

except Exception as e:
    print(f"未知错误: {e}")
```

## 最佳实践

### 1. 使用安全检查

始终在下单前使用 `SafetyChecker` 进行风险检查。

### 2. 处理速率限制

添加适当的延迟避免触发速率限制：

```python
import time

for symbol in symbols:
    client.place_order(...)
    time.sleep(0.5)  # 每个请求间隔0.5秒
```

### 3. 日志记录

配置日志以便调试：

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

### 4. 使用测试网

在实盘前务必在测试网充分测试：

```python
config = {
    'private_key': '0x...',
    'testnet': True  # 使用测试网
}
```

### 5. 错误重试

对于网络错误，实现指数退避重试：

```python
max_retries = 3
for i in range(max_retries):
    try:
        response = client.place_order(...)
        break
    except Exception as e:
        if i == max_retries - 1:
            raise
        time.sleep(2 ** i)  # 1s, 2s, 4s
```

## 注意事项

1. **私钥安全**：永远不要将私钥硬编码在代码中，使用环境变量
2. **测试先行**：先在测试网充分测试，再切换到主网
3. **风险控制**：设置合理的止损和仓位限制
4. **监控系统**：实时监控账户状态和持仓情况
5. **网络问题**：处理好网络超时和重试逻辑

## 常见问题

### Q: 如何获取测试网资金？

A: 访问 Hyperliquid 测试网水龙头获取测试币。

### Q: 订单为什么没有成交？

A: 检查：
- 价格是否合理（偏离市价太远不会成交）
- 账户余额是否充足
- 订单类型是否正确

### Q: 如何计算所需保证金？

A: 保证金 = 订单价值 / 杠杆倍数

```python
order_value = size * price
required_margin = order_value / leverage
```

### Q: 支持哪些交易对？

A: 通过 `_get_meta()` 方法获取所有支持的交易对：

```python
meta = client._get_meta()
symbols = [asset['name'] for asset in meta['universe']]
print(f"支持 {len(symbols)} 个交易对")
```

## 相关资源

- [Hyperliquid 官方文档](https://hyperliquid.gitbook.io/hyperliquid-docs/)
- [Hyperliquid Python SDK](https://github.com/hyperliquid-dex/hyperliquid-python-sdk)
- [HyperQuant AI 文档](../README.md)

## 技术支持

如有问题，请：
1. 查看日志文件 `logs/trading.log`
2. 参考官方文档
3. 提交 Issue 到项目仓库
