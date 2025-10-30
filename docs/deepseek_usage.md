# DeepSeek AI 引擎使用指南

## 概述

DeepSeek AI 引擎是 HyperQuant AI 的智能决策核心，基于 DeepSeek Chat API 实现市场分析、策略审查和交易复盘功能。

## 核心特性

- 🧠 **智能市场分析** - 基于多维度数据生成交易信号
- 🛡️ **策略审查** - AI 辅助风险评估和信号优化
- 📊 **交易复盘** - 深度分析已完成交易，提炼经验教训
- 💾 **智能缓存** - 5分钟缓存机制，相似市场状态复用结果
- 💰 **成本追踪** - 实时追踪 API tokens 和成本
- 🎯 **高性价比** - DeepSeek 定价低至 $0.27/M tokens（输入）

## 快速开始

### 1. 获取 API 密钥

访问 [DeepSeek Platform](https://platform.deepseek.com) 注册并获取 API 密钥。

### 2. 配置环境变量

在 `.env` 文件中添加：

```bash
# DeepSeek AI
DEEPSEEK_API_KEY=your_api_key_here
```

### 3. 安装依赖

```bash
pip install openai  # DeepSeek 使用 OpenAI 兼容 API
```

### 4. 基础使用

```python
from core.ai_engine import DeepSeekEngine

# 初始化引擎
config = {
    'api_key': 'your_api_key',
    'model': 'deepseek-chat',
    'temperature': 0.7,
    'enable_cache': True
}

engine = DeepSeekEngine(config)

# 分析市场
market_data = {
    "symbol": "BTC",
    "price": 50000.0,
    "volume_24h": 1000000000.0,
    "trend": "上涨"
}

signal = engine.analyze_market(market_data)
print(f"交易信号: {signal.action} {signal.symbol}")
```

## 核心功能

### 1. 市场分析

#### 功能说明

基于市场数据和账户状态，生成智能交易信号。

#### 使用示例

```python
# 准备市场数据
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

# 账户状态
account_state = {
    "equity": 10000.0,
    "available_balance": 8000.0,
    "margin_used": 2000.0,
    "positions": []
}

# 调用分析
signal = engine.analyze_market(market_data, account_state)

if signal:
    print(f"操作: {signal.action}")           # BUY, SELL, HOLD
    print(f"信心度: {signal.confidence:.2%}") # 0-100%
    print(f"入场价: ${signal.entry_price}")
    print(f"止损价: ${signal.stop_loss}")
    print(f"止盈价: ${signal.take_profit}")
    print(f"推理: {signal.reasoning}")
```

#### 返回数据结构

```python
TradingSignal(
    action: str,              # "BUY", "SELL", "HOLD"
    symbol: str,              # 交易对
    confidence: float,        # 信心度 0-1
    entry_price: float,       # 入场价格
    stop_loss: float,         # 止损价格
    take_profit: float,       # 止盈价格
    position_size: float,     # 仓位大小
    reasoning: str,           # 详细推理
    timestamp: str            # 时间戳
)
```

### 2. 策略审查

#### 功能说明

审查交易信号，评估风险并提供优化建议。

#### 使用示例

```python
from core.ai_engine import TradingSignal

# 构建交易信号
signal = TradingSignal(
    action="BUY",
    symbol="BTC",
    confidence=0.75,
    entry_price=50000.0,
    stop_loss=48000.0,
    take_profit=55000.0,
    position_size=0.1,
    reasoning="技术指标显示多头趋势",
    timestamp="2025-01-31T10:00:00"
)

# 账户状态
account_state = {
    "equity": 10000.0,
    "available_balance": 8000.0,
    "margin_used": 2000.0
}

# 历史表现（可选）
performance_history = [
    {"signal": "BUY", "result": "profit", "pnl": 200},
    {"signal": "SELL", "result": "loss", "pnl": -100}
]

# 审查信号
review = engine.review_signal(
    signal,
    account_state,
    performance_history
)

if review:
    print(f"审查结果: {'批准' if review.approved else '拒绝'}")
    print(f"风险评分: {review.risk_score:.2f}/1.0")

    # 查看建议
    for suggestion in review.suggestions:
        print(f"建议: {suggestion}")

    # 调整后的信号
    if review.adjusted_signal:
        print(f"调整后操作: {review.adjusted_signal.action}")
        print(f"调整后仓位: {review.adjusted_signal.position_size}")
```

#### 返回数据结构

```python
ReviewResult(
    approved: bool,                        # 是否批准
    risk_score: float,                     # 风险评分 0-1
    suggestions: List[str],                # 建议列表
    adjusted_signal: TradingSignal,        # 调整后的信号
    reasoning: str                         # 审查推理
)
```

### 3. 交易复盘

#### 功能说明

对已完成的交易进行深度分析，总结经验教训。

#### 使用示例

```python
# 交易记录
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

# 市场背景（可选）
market_context = {
    "trend": "上涨趋势",
    "volatility": "中等",
    "major_events": "无重大事件",
    "market_sentiment": "乐观"
}

# 进行复盘
analysis = engine.post_trade_review(trade_record, market_context)

if analysis:
    print(f"表现评级: {analysis.performance_rating}")

    # 经验教训
    print("\n经验教训:")
    for lesson in analysis.lessons_learned:
        print(f"- {lesson}")

    # 发现的错误
    print("\n发现错误:")
    for mistake in analysis.mistakes:
        print(f"- {mistake}")

    # 改进建议
    print("\n改进建议:")
    for improvement in analysis.improvements:
        print(f"- {improvement}")

    # 详细分析
    print(f"\n详细分析:\n{analysis.detailed_analysis}")
```

#### 返回数据结构

```python
PostTradeAnalysis(
    performance_rating: str,         # "excellent", "good", "fair", "poor"
    lessons_learned: List[str],      # 经验教训
    mistakes: List[str],             # 发现的错误
    improvements: List[str],         # 改进建议
    detailed_analysis: str           # 详细分析文字
)
```

## 高级功能

### 缓存机制

DeepSeek 引擎内置智能缓存，自动缓存相似市场状态的分析结果。

#### 特性

- **自动缓存**: 5分钟内相同/相似请求复用结果
- **相似度匹配**: 市场数据相似度 >95% 时复用缓存
- **成本节省**: 避免重复 API 调用，降低成本
- **自动清理**: 过期缓存自动清除

#### 配置缓存

```python
config = {
    'api_key': 'your_api_key',
    'enable_cache': True,      # 启用缓存
    'cache_ttl': 300,          # 缓存有效期（秒）
}

engine = DeepSeekEngine(config)
```

#### 管理缓存

```python
# 清空缓存
engine.clear_cache()

# 缓存会在以下情况自动使用：
# 1. 完全相同的市场数据
# 2. 相似度 >95% 的市场数据
# 3. 缓存未过期（5分钟内）
```

### 成本追踪

实时追踪 API 调用的 tokens 和成本。

#### 查看统计

```python
# 获取成本统计
stats = engine.get_cost_statistics()

print(f"总调用次数: {stats['total_calls']}")
print(f"总输入tokens: {stats['total_input_tokens']:,}")
print(f"总输出tokens: {stats['total_output_tokens']:,}")
print(f"总成本: ${stats['total_cost']:.6f}")
print(f"平均每次成本: ${stats['avg_cost_per_call']:.6f}")
```

#### 重置统计

```python
# 重置成本追踪
engine.reset_cost_tracking()
```

## 完整交易流程示例

### 示例：完整的 AI 辅助交易

```python
from core.ai_engine import DeepSeekEngine
from core.exchange import HyperliquidClient

# 1. 初始化
deepseek = DeepSeekEngine(config)
exchange = HyperliquidClient(exchange_config)

# 2. 获取市场数据
market_data = exchange.get_market_data("BTC")
account_state = exchange.get_account_state()

# 3. AI 分析市场
signal = deepseek.analyze_market(market_data, account_state)

if not signal or signal.action == "HOLD":
    print("暂无交易机会")
    exit()

# 4. AI 审查信号
review = deepseek.review_signal(signal, account_state)

if not review.approved:
    print(f"信号被拒绝: {review.reasoning}")
    exit()

# 使用调整后的信号（如果有）
final_signal = review.adjusted_signal or signal

# 5. 执行交易
print(f"执行交易: {final_signal.action} {final_signal.symbol}")
order = exchange.place_limit_order(
    symbol=final_signal.symbol,
    is_buy=(final_signal.action == "BUY"),
    size=final_signal.position_size,
    price=final_signal.entry_price
)

# 6. 交易完成后复盘
trade_record = {
    "symbol": final_signal.symbol,
    "action": final_signal.action,
    "entry_price": final_signal.entry_price,
    # ... 其他交易数据
}

analysis = deepseek.post_trade_review(trade_record)
print(f"交易评级: {analysis.performance_rating}")

# 7. 查看成本
stats = deepseek.get_cost_statistics()
print(f"AI 分析成本: ${stats['total_cost']:.6f}")
```

## 配置参数

### DeepSeekEngine 配置

```python
config = {
    # 必需参数
    'api_key': str,              # DeepSeek API 密钥

    # 可选参数
    'base_url': str,             # API 基础 URL（默认: https://api.deepseek.com）
    'model': str,                # 模型名称（默认: deepseek-chat）
    'temperature': float,        # 温度参数 0-1（默认: 0.7）
    'max_tokens': int,           # 最大输出 tokens（默认: 2000）
    'enable_cache': bool,        # 是否启用缓存（默认: True）
    'cache_ttl': int,            # 缓存有效期秒数（默认: 300）
}
```

### 参数说明

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| api_key | str | 必需 | DeepSeek API 密钥 |
| base_url | str | https://api.deepseek.com | API 端点 |
| model | str | deepseek-chat | 使用的模型 |
| temperature | float | 0.7 | 创造性参数（0=保守，1=创造） |
| max_tokens | int | 2000 | 最大输出长度 |
| enable_cache | bool | True | 启用智能缓存 |
| cache_ttl | int | 300 | 缓存有效期（秒） |

## 成本优化

### DeepSeek 定价

- **输入**: $0.27 / 百万 tokens
- **输出**: $1.10 / 百万 tokens

### 优化策略

#### 1. 启用缓存

```python
config = {'enable_cache': True}  # 避免重复调用
```

**节省**: 相似请求可节省 100% API 成本

#### 2. 调整 max_tokens

```python
config = {'max_tokens': 1000}  # 减少输出长度
```

**节省**: 输出成本降低 50%

#### 3. 批量处理

```python
# 收集多个交易后一次性复盘
trade_records = [...]
for record in trade_records:
    analysis = engine.post_trade_review(record)
```

**节省**: 减少初始化开销

#### 4. 选择性使用

```python
# 只对关键决策使用 AI
if signal.confidence < 0.6:
    review = engine.review_signal(signal, account)  # 低信心度才审查
```

**节省**: 避免不必要的 API 调用

### 成本估算

典型使用场景的成本估算：

| 场景 | Tokens | 成本 |
|------|--------|------|
| 单次市场分析 | 1500 输入 + 500 输出 | $0.00096 |
| 单次信号审查 | 1000 输入 + 600 输出 | $0.00093 |
| 单次交易复盘 | 800 输入 + 800 输出 | $0.00110 |
| **日均100次分析** | - | **$0.10 - $0.30** |
| **月均3000次分析** | - | **$3 - $9** |

## 最佳实践

### 1. 错误处理

```python
try:
    signal = engine.analyze_market(market_data)
    if not signal:
        print("分析失败，使用备用策略")
        # 执行备用逻辑
except Exception as e:
    print(f"AI 引擎错误: {e}")
    # 降级到传统策略
```

### 2. 结果验证

```python
# 验证 AI 信号的合理性
if signal.confidence < 0.5:
    print("信心度过低，跳过")

if signal.entry_price and abs(signal.entry_price - market_price) > 0.05 * market_price:
    print("价格偏离过大，重新分析")
```

### 3. 组合使用

```python
# AI 信号 + 技术指标
if signal.action == "BUY" and rsi < 30:
    execute_trade()  # AI 和技术指标都支持买入
```

### 4. 日志记录

```python
import logging

logging.basicConfig(level=logging.INFO)

# 引擎会自动记录详细日志
# 包括 API 调用、成本、缓存命中等
```

### 5. 定期复盘

```python
# 每天结束时批量复盘
daily_trades = get_completed_trades()

for trade in daily_trades:
    analysis = engine.post_trade_review(trade)
    save_analysis(analysis)  # 保存以供学习
```

## 常见问题

### Q: DeepSeek 和 GPT 有什么区别？

A: DeepSeek 使用 OpenAI 兼容 API，但成本更低（约为 GPT-4 的 1/10），在量化分析任务上表现出色。

### Q: 如何减少 API 成本？

A:
1. 启用缓存（默认启用）
2. 降低 `max_tokens` 参数
3. 只对关键决策使用 AI
4. 批量处理非紧急任务

### Q: 缓存会影响准确性吗？

A: 不会。缓存只在市场状态高度相似（>95%）时复用，对快速变化的市场会重新分析。

### Q: 支持哪些市场数据格式？

A: 支持任意 JSON 格式的市场数据，引擎会自动提取关键信息。建议包含：价格、成交量、技术指标等。

### Q: 如何处理 API 限流？

A:
```python
import time

try:
    signal = engine.analyze_market(market_data)
except Exception as e:
    if "rate limit" in str(e).lower():
        time.sleep(60)  # 等待1分钟后重试
        signal = engine.analyze_market(market_data)
```

## 相关资源

- [DeepSeek 官方文档](https://platform.deepseek.com/docs)
- [HyperQuant AI 文档](../README.md)
- [Hyperliquid 交易接口](hyperliquid_usage.md)

## 技术支持

遇到问题请：
1. 查看日志文件 `logs/trading.log`
2. 检查 API 密钥配置
3. 验证网络连接
4. 提交 Issue 到项目仓库

---

**版本**: 1.0.0
**更新日期**: 2025-01-31
