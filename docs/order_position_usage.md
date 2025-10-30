# 订单和仓位管理系统使用指南

## 📋 目录

1. [系统概述](#系统概述)
2. [OrderManager 订单管理器](#ordermanager-订单管理器)
3. [PositionManager 仓位管理器](#positionmanager-仓位管理器)
4. [完整示例](#完整示例)
5. [高级功能](#高级功能)
6. [最佳实践](#最佳实践)
7. [常见问题](#常见问题)

---

## 系统概述

订单和仓位管理系统是HyperQuant AI交易执行层的核心，负责：

- **订单管理**: 下单、监控、修改、取消
- **仓位管理**: 开平仓、加减仓、止损止盈
- **风险控制**: 与风险管理器集成
- **状态追踪**: 实时订单和仓位状态更新

### 系统架构

```
风险管理器 (RiskManager)
        ↓
订单管理器 (OrderManager) ←→ 交易所客户端 (Exchange)
        ↓
仓位管理器 (PositionManager)
```

---

## OrderManager 订单管理器

### 1. 初始化

```python
from core.order_manager import OrderManager
from core.exchange import HyperliquidClient
from core.risk_manager import RiskManager

# 创建交易所客户端
exchange = HyperliquidClient(config)

# 创建风险管理器
risk_manager = RiskManager(risk_config)

# 创建订单管理器
order_config = {
    'monitor_interval': 1.0,      # 监控间隔（秒）
    'max_order_retry': 3,         # 最大重试次数
    'order_timeout': 300          # 订单超时（秒）
}

order_manager = OrderManager(
    exchange_client=exchange,
    risk_manager=risk_manager,
    config=order_config
)
```

### 2. 下单（place_order）

#### 2.1 基本用法

```python
# 构造交易信号
signal = {
    'action': 'BUY',              # 交易方向: BUY/SELL
    'symbol': 'BTC',              # 交易对
    'entry_price': 50000,         # 入场价格
    'stop_loss': 48000,           # 止损价
    'take_profit': 55000,         # 止盈价
    'position_size': 0.1,         # 仓位大小
    'leverage': 5,                # 杠杆倍数
    'confidence': 0.85            # 信号置信度（可选）
}

# 获取市场数据
market_data = {
    'symbol': 'BTC',
    'last_price': 50000,
    'bid': 49990,
    'ask': 50010,
    'volume_24h': 1000000
}

# 下单（自动判断市价/限价）
result = order_manager.place_order(signal, market_data)

if result.success:
    print(f"✅ 下单成功: {result.order.order_id}")
    print(f"   类型: {result.order.order_type.value}")
    print(f"   价格: ${result.order.price}")
else:
    print(f"❌ 下单失败: {result.message}")
```

#### 2.2 指定订单类型

```python
from core.order_manager import OrderType

# 强制使用市价单
result = order_manager.place_order(
    signal,
    market_data,
    order_type=OrderType.MARKET
)

# 强制使用限价单
result = order_manager.place_order(
    signal,
    market_data,
    order_type=OrderType.LIMIT
)

# 指定自定义价格
result = order_manager.place_order(
    signal,
    market_data,
    order_type=OrderType.LIMIT,
    custom_price=49500
)
```

### 3. 监控订单（monitor_order）

```python
# 监控订单直到成交或超时
order_id = result.order.order_id
is_filled, message = order_manager.monitor_order(
    order_id=order_id,
    timeout=60  # 超时时间（秒）
)

if is_filled:
    order = order_manager.get_order(order_id)
    print(f"✅ 订单已成交")
    print(f"   成交均价: ${order.average_price}")
    print(f"   成交数量: {order.filled_size}")
    print(f"   手续费: ${order.fee:.2f}")
else:
    print(f"⚠️ 订单未成交: {message}")
```

### 4. 修改订单（modify_order）

```python
# 修改价格
result = order_manager.modify_order(
    order_id=order_id,
    new_price=49800
)

# 修改数量
result = order_manager.modify_order(
    order_id=order_id,
    new_size=0.15
)

# 同时修改价格和数量
result = order_manager.modify_order(
    order_id=order_id,
    new_price=49800,
    new_size=0.15
)
```

**注意**: Hyperliquid不支持直接修改订单，系统会自动先取消原订单再下新订单。

### 5. 取消订单（cancel_order）

```python
# 取消单个订单
result = order_manager.cancel_order(order_id)

if result.success:
    print(f"✅ 订单已取消")
else:
    print(f"❌ 取消失败: {result.message}")

# 取消指定交易对的所有订单
results = order_manager.cancel_all_orders(symbol='BTC')
print(f"取消结果: {sum(results.values())}/{len(results)} 成功")

# 取消所有订单
results = order_manager.cancel_all_orders()
```

### 6. 查询订单

```python
# 获取单个订单
order = order_manager.get_order(order_id)
if order:
    print(f"状态: {order.status.value}")
    print(f"成交比例: {order.fill_percent:.1f}%")

# 获取活跃订单
active_orders = order_manager.get_active_orders()
print(f"活跃订单数: {len(active_orders)}")

# 获取指定交易对的活跃订单
btc_orders = order_manager.get_active_orders(symbol='BTC')

# 获取订单历史
history = order_manager.get_order_history(limit=50)
```

### 7. 订单统计

```python
stats = order_manager.get_statistics()

print(f"总订单数: {stats['total_orders']}")
print(f"活跃订单: {stats['active_orders']}")
print(f"已成交: {stats['filled_orders']}")
print(f"已取消: {stats['canceled_orders']}")
print(f"成功率: {stats['success_rate']:.1f}%")
print(f"总手续费: ${stats['total_fees']:.2f}")
print(f"平均成交时间: {stats['average_fill_time']:.1f}秒")
```

---

## PositionManager 仓位管理器

### 1. 初始化

```python
from core.position_manager import PositionManager

# 创建仓位管理器
position_config = {
    'enable_auto_sl_tp': True,        # 启用自动止损止盈
    'position_check_interval': 5.0,   # 检查间隔（秒）
    'enable_trailing_stop': True      # 启用移动止损
}

position_manager = PositionManager(
    exchange_client=exchange,
    order_manager=order_manager,
    risk_manager=risk_manager,
    config=position_config
)

# 启动自动监控
position_manager.start_monitoring()
```

### 2. 开仓（open_position）

```python
# 构造开仓信号
signal = {
    'action': 'BUY',              # 多头: BUY, 空头: SELL
    'symbol': 'BTC',
    'entry_price': 50000,
    'stop_loss': 48000,
    'take_profit': 55000,
    'position_size': 0.1,
    'leverage': 5,
    'trailing_stop': 0.02         # 移动止损2%（可选）
}

# 开仓
result = position_manager.open_position(signal)

if result.success:
    position = result.position
    print(f"✅ 开仓成功")
    print(f"   仓位ID: {position.position_id}")
    print(f"   交易对: {position.symbol}")
    print(f"   方向: {position.side.value}")
    print(f"   数量: {position.size}")
    print(f"   入场价: ${position.entry_price}")
    print(f"   杠杆: {position.leverage}x")
    print(f"   止损: ${position.stop_loss}")
    print(f"   止盈: ${position.take_profit}")
    print(f"   盈亏比: {position.risk_reward_ratio:.2f}")
    print(f"   预计强平价: ${position.liquidation_price:.2f}")
else:
    print(f"❌ 开仓失败: {result.message}")
```

### 3. 平仓（close_position）

```python
# 平仓
result = position_manager.close_position(
    symbol='BTC',
    reason='手动平仓'
)

if result.success:
    position = result.position
    print(f"✅ 平仓成功")
    print(f"   平仓价: ${position.metadata['close_price']}")
    print(f"   已实现盈亏: ${position.realized_pnl:.2f}")
    print(f"   盈亏百分比: {position.unrealized_pnl_percent:+.2f}%")
    print(f"   原因: {position.metadata['close_reason']}")
else:
    print(f"❌ 平仓失败: {result.message}")
```

### 4. 加仓（add_to_position）

```python
# 加仓（市价）
result = position_manager.add_to_position(
    symbol='BTC',
    size=0.05
)

# 加仓（限价）
result = position_manager.add_to_position(
    symbol='BTC',
    size=0.05,
    price=51000
)

if result.success:
    position = result.position
    print(f"✅ 加仓成功")
    print(f"   新仓位: {position.size}")
    print(f"   新均价: ${position.entry_price:.2f}")
```

### 5. 减仓（reduce_position）

```python
# 减仓（市价）
result = position_manager.reduce_position(
    symbol='BTC',
    size=0.05
)

# 减仓（限价）
result = position_manager.reduce_position(
    symbol='BTC',
    size=0.05,
    price=52000
)

if result.success:
    position = result.position
    print(f"✅ 减仓成功")
    print(f"   剩余仓位: {position.size}")
    print(f"   本次盈亏: ${result.position.realized_pnl:.2f}")
```

### 6. 止损止盈检查

#### 6.1 手动检查

```python
# 检查止损
sl_results = position_manager.check_stop_loss()
for result in sl_results:
    if result.success:
        print(f"触发止损平仓: {result.position.symbol}")

# 检查止盈
tp_results = position_manager.check_take_profit()
for result in tp_results:
    if result.success:
        print(f"触发止盈平仓: {result.position.symbol}")

# 提供当前价格（提高效率）
current_prices = {
    'BTC': 47500,
    'ETH': 2800
}

sl_results = position_manager.check_stop_loss(
    current_prices=current_prices
)
```

#### 6.2 自动检查

```python
# 启用自动止损止盈
position_manager.start_monitoring()

# 系统将每隔一定时间自动检查所有开仓
# 如果触发止损或止盈，自动执行平仓

# 停止自动监控
position_manager.stop_monitoring()
```

### 7. 同步持仓（sync_positions）

```python
# 从交易所同步持仓状态
synced_count, error_count = position_manager.sync_positions()

print(f"同步完成: {synced_count} 个仓位")
if error_count > 0:
    print(f"⚠️ 错误数: {error_count}")
```

**使用场景**:
- 程序重启后恢复持仓
- 手动在交易所操作后同步
- 定期校验持仓一致性

### 8. 查询仓位

```python
# 获取单个仓位
position = position_manager.get_position('BTC')
if position:
    print(f"仓位: {position.symbol}")
    print(f"数量: {position.size}")
    print(f"未实现盈亏: ${position.unrealized_pnl:.2f}")
    print(f"盈亏百分比: {position.unrealized_pnl_percent:+.2f}%")

# 获取所有开仓
open_positions = position_manager.get_open_positions()
print(f"当前持仓数: {len(open_positions)}")

for pos in open_positions:
    print(f"  {pos.symbol}: {pos.side.value} {pos.size} @ ${pos.entry_price}")

# 根据ID获取仓位
position = position_manager.get_position_by_id(position_id)
```

### 9. 仓位统计

```python
stats = position_manager.get_statistics()

print(f"总仓位数: {stats['total_positions']}")
print(f"开仓数: {stats['open_positions']}")
print(f"已平仓: {stats['closed_positions']}")
print(f"已实现盈亏: ${stats['total_realized_pnl']:.2f}")
print(f"未实现盈亏: ${stats['total_unrealized_pnl']:.2f}")
print(f"总盈亏: ${stats['total_pnl']:.2f}")
print(f"盈利次数: {stats['win_count']}")
print(f"亏损次数: {stats['loss_count']}")
print(f"胜率: {stats['win_rate']:.1f}%")
print(f"平均盈利: ${stats['average_win']:.2f}")
print(f"平均亏损: ${stats['average_loss']:.2f}")
```

---

## 完整示例

### 示例 1: 完整交易流程

```python
import logging
from core.exchange import HyperliquidClient
from core.risk_manager import RiskManager
from core.order_manager import OrderManager
from core.position_manager import PositionManager

# 配置日志
logging.basicConfig(level=logging.INFO)

# 1. 初始化所有管理器
exchange = HyperliquidClient({
    'private_key': 'your_private_key',
    'testnet': True
})

risk_manager = RiskManager({
    'max_position_size': 0.3,
    'max_leverage': 20,
    'max_daily_loss': 0.05,
    'min_free_margin': 0.2
})
risk_manager.set_starting_balance(10000)

order_manager = OrderManager(
    exchange, risk_manager,
    {'monitor_interval': 1.0, 'order_timeout': 300}
)

position_manager = PositionManager(
    exchange, order_manager, risk_manager,
    {'enable_auto_sl_tp': True, 'position_check_interval': 5.0}
)

# 启动自动监控
position_manager.start_monitoring()

# 2. 构造交易信号
signal = {
    'action': 'BUY',
    'symbol': 'BTC',
    'entry_price': 50000,
    'stop_loss': 48000,
    'take_profit': 55000,
    'position_size': 0.1,
    'leverage': 5
}

# 3. 开仓
result = position_manager.open_position(signal)

if result.success:
    print(f"✅ 开仓成功: {result.position.position_id}")

    # 4. 监控仓位（自动进行）
    # 系统会自动检查止损止盈

    # 5. 手动平仓（如果需要）
    # close_result = position_manager.close_position('BTC', '手动平仓')

else:
    print(f"❌ 开仓失败: {result.message}")

# 6. 停止监控（程序结束时）
position_manager.stop_monitoring()
```

### 示例 2: 分批建仓

```python
def scale_in_position(position_manager, symbol, total_size, num_entries):
    """
    分批建仓

    Args:
        position_manager: 仓位管理器
        symbol: 交易对
        total_size: 总仓位
        num_entries: 分批次数
    """
    entry_size = total_size / num_entries
    base_price = 50000

    # 第一次开仓
    signal = {
        'action': 'BUY',
        'symbol': symbol,
        'entry_price': base_price,
        'stop_loss': base_price * 0.96,
        'take_profit': base_price * 1.10,
        'position_size': entry_size,
        'leverage': 5
    }

    result = position_manager.open_position(signal)
    if not result.success:
        print(f"初始开仓失败: {result.message}")
        return

    print(f"初始开仓成功: {entry_size}")

    # 后续加仓
    for i in range(1, num_entries):
        # 每次加仓降低入场价2%
        add_price = base_price * (1 - 0.02 * i)

        result = position_manager.add_to_position(
            symbol=symbol,
            size=entry_size,
            price=add_price
        )

        if result.success:
            print(f"第{i+1}次加仓成功: 价格=${add_price}, 新均价=${result.position.entry_price:.2f}")
        else:
            print(f"加仓失败: {result.message}")
            break

# 使用
scale_in_position(position_manager, 'BTC', 0.3, 3)
```

### 示例 3: 移动止损

```python
def update_trailing_stop(position_manager, symbol, trailing_percent=0.02):
    """
    更新移动止损

    Args:
        position_manager: 仓位管理器
        symbol: 交易对
        trailing_percent: 移动止损百分比（如0.02=2%）
    """
    position = position_manager.get_position(symbol)
    if not position or not position.is_open:
        print(f"{symbol} 没有开仓")
        return

    current_price = position.current_price

    # 计算新止损价
    if position.is_long:
        new_stop = current_price * (1 - trailing_percent)
        # 只向上移动止损
        if position.stop_loss is None or new_stop > position.stop_loss:
            position.stop_loss = new_stop
            print(f"移动止损更新: ${new_stop:.2f}")
    else:
        new_stop = current_price * (1 + trailing_percent)
        # 只向下移动止损
        if position.stop_loss is None or new_stop < position.stop_loss:
            position.stop_loss = new_stop
            print(f"移动止损更新: ${new_stop:.2f}")

# 定期调用
import time
while True:
    update_trailing_stop(position_manager, 'BTC', 0.02)
    time.sleep(60)  # 每分钟更新一次
```

---

## 高级功能

### 1. 订单生命周期管理

OrderManager自动管理订单的完整生命周期：

```
PENDING → SUBMITTED → OPEN → PARTIAL_FILLED → FILLED
                              ↓
                         CANCELING → CANCELED
                              ↓
                          REJECTED / FAILED
```

订单状态检查：

```python
order = order_manager.get_order(order_id)

if order.is_active:
    print("订单活跃")
elif order.is_finished:
    print("订单已完成")

print(f"成交进度: {order.fill_percent:.1f}%")
```

### 2. 仓位风险指标

Position对象提供多个风险指标：

```python
position = position_manager.get_position('BTC')

# 基础信息
print(f"仓位价值: ${position.position_value:.2f}")
print(f"使用保证金: ${position.margin_used:.2f}")

# 盈亏指标
print(f"未实现盈亏: ${position.unrealized_pnl:.2f}")
print(f"盈亏百分比: {position.unrealized_pnl_percent:+.2f}%")

# 风险指标
print(f"预计强平价: ${position.liquidation_price:.2f}")
print(f"盈亏比: {position.risk_reward_ratio:.2f}")

# 止损止盈检查
if position.should_stop_loss():
    print("⚠️ 已触发止损条件")
if position.should_take_profit():
    print("✅ 已触发止盈条件")
```

### 3. 批量操作

```python
# 批量取消订单
symbols = ['BTC', 'ETH', 'SOL']
for symbol in symbols:
    order_manager.cancel_all_orders(symbol)

# 批量平仓
for position in position_manager.get_open_positions():
    position_manager.close_position(position.symbol, '批量平仓')

# 批量检查止损
all_positions = position_manager.get_open_positions()
sl_results = position_manager.check_stop_loss(all_positions)
print(f"触发止损: {len(sl_results)} 个仓位")
```

### 4. 错误处理和重试

系统内置完整的错误处理：

```python
# OrderManager会自动重试失败的订单
# 最多重试 max_order_retry 次

result = order_manager.place_order(signal, market_data)

if not result.success:
    print(f"错误码: {result.error_code}")
    print(f"错误信息: {result.message}")

    # 根据错误类型处理
    if result.error_code == 'RISK_REJECTED':
        print("风控拒绝，调整参数后重试")
    elif result.error_code == 'EXCEPTION':
        print("系统异常，稍后重试")
```

---

## 最佳实践

### 1. 初始化顺序

始终按照以下顺序初始化：

```python
1. HyperliquidClient (交易所)
2. RiskManager (风险管理)
3. OrderManager (订单管理)
4. PositionManager (仓位管理)
```

### 2. 风控集成

所有下单操作都会自动经过风控检查：

```python
# OrderManager.place_order() 会自动调用:
risk_check = risk_manager.check_signal(signal, account_state)
if not risk_check.is_safe:
    return OrderResult(success=False, message="风控拒绝")
```

### 3. 止损止盈设置

建议：
- **止损**: 入场价的4-5%
- **止盈**: 入场价的10-12%
- **盈亏比**: 最少2:1

```python
entry = 50000
signal = {
    'entry_price': entry,
    'stop_loss': entry * 0.96,      # 4%止损
    'take_profit': entry * 1.10,    # 10%止盈
    # 盈亏比 = 10% / 4% = 2.5
}
```

### 4. 杠杆使用

根据策略类型选择杠杆：

```python
# 保守策略
signal['leverage'] = 3

# 稳健策略
signal['leverage'] = 5

# 激进策略
signal['leverage'] = 10

# ⚠️ 不建议超过20倍杠杆
```

### 5. 监控和日志

启用详细日志以便问题排查：

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('trading.log'),
        logging.StreamHandler()
    ]
)
```

### 6. 异常处理

始终使用try-except保护关键操作：

```python
try:
    result = position_manager.open_position(signal)
    if not result.success:
        logger.error(f"开仓失败: {result.message}")
except Exception as e:
    logger.critical(f"开仓异常: {e}", exc_info=True)
    # 发送告警通知
```

### 7. 持仓数量控制

```python
# 检查持仓数量
open_positions = position_manager.get_open_positions()
if len(open_positions) >= 3:
    print("持仓已满，暂停开仓")
    return

# 检查同一交易对
if position_manager.get_position(symbol):
    print(f"{symbol} 已有持仓")
    return
```

---

## 常见问题

### Q1: 订单一直不成交怎么办？

**A**: 检查几个方面：

```python
# 1. 检查订单状态
order = order_manager.get_order(order_id)
print(f"状态: {order.status.value}")
print(f"成交比例: {order.fill_percent:.1f}%")

# 2. 检查价格偏离
market_data = exchange.get_ticker(symbol)
price_diff = abs(order.price - market_data['last']) / market_data['last']
if price_diff > 0.01:  # 偏离超过1%
    print("价格偏离过大，考虑修改或取消")

# 3. 取消后重新下单
order_manager.cancel_order(order_id)
result = order_manager.place_order(signal, market_data, OrderType.MARKET)
```

### Q2: 如何处理部分成交？

**A**: OrderManager自动追踪部分成交：

```python
order = order_manager.get_order(order_id)
if order.status == OrderStatus.PARTIAL_FILLED:
    print(f"已成交: {order.filled_size}/{order.size}")
    print(f"进度: {order.fill_percent:.1f}%")

    # 可以选择：
    # 1. 继续等待
    # 2. 取消未成交部分
    # 3. 修改价格加快成交
```

### Q3: 如何防止重复开仓？

**A**: 开仓前检查：

```python
# 检查是否已有仓位
if position_manager.get_position(symbol):
    print(f"{symbol} 已有持仓，使用加仓功能")
    result = position_manager.add_to_position(symbol, size)
else:
    result = position_manager.open_position(signal)
```

### Q4: 止损止盈不生效？

**A**: 检查监控是否启动：

```python
# 1. 确认启动监控
position_manager.start_monitoring()

# 2. 检查配置
if not position_manager.enable_auto_sl_tp:
    print("自动止损止盈未启用")

# 3. 手动检查
sl_results = position_manager.check_stop_loss()
tp_results = position_manager.check_take_profit()
```

### Q5: 如何处理网络异常？

**A**: 系统内置重试机制，同时建议：

```python
# 1. 设置合理的超时
order_config = {
    'order_timeout': 300,      # 5分钟超时
    'max_order_retry': 3       # 最多重试3次
}

# 2. 异常后重新同步
try:
    result = position_manager.open_position(signal)
except Exception as e:
    logger.error(f"操作失败: {e}")
    # 同步持仓状态
    position_manager.sync_positions()
```

### Q6: 如何优化手续费？

**A**: 几个策略：

```python
# 1. 使用限价单替代市价单
result = order_manager.place_order(
    signal, market_data,
    order_type=OrderType.LIMIT
)

# 2. 减少交易频率
# 3. 使用更大的止盈止损范围
# 4. 查看手续费统计
stats = order_manager.get_statistics()
print(f"总手续费: ${stats['total_fees']:.2f}")
```

### Q7: 程序重启后如何恢复？

**A**: 使用同步功能：

```python
# 程序启动时
position_manager.sync_positions()

# 同步会：
# 1. 从交易所获取最新持仓
# 2. 更新本地仓位状态
# 3. 创建缺失的仓位记录
# 4. 标记已平仓的仓位
```

---

## 技术支持

- 📧 Email: support@hyperquant.ai
- 📖 文档: https://docs.hyperquant.ai
- 🐛 Issues: https://github.com/hyperquant/hyperquant-ai/issues

---

**更新日期**: 2025-01-31
**版本**: 1.0.0
