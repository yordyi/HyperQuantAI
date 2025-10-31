"""
DeepSeek AI 引擎
基于 DeepSeek API 实现市场分析、策略审查和交易复盘
"""

import json
import logging
import time
import hashlib
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from openai import OpenAI


# ==================== 常量定义 ====================

DEEPSEEK_API_BASE = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"

# DeepSeek 定价（每百万tokens）
DEEPSEEK_INPUT_PRICE = 0.27   # $0.27/M tokens
DEEPSEEK_OUTPUT_PRICE = 1.10  # $1.10/M tokens

# 缓存配置
CACHE_TTL = 300  # 5分钟
CACHE_SIMILARITY_THRESHOLD = 0.95


# ==================== 数据类 ====================

@dataclass
class TradingSignal:
    """交易信号 - 基于 nof1.ai 设计理念优化"""
    action: str                      # BUY, SELL, HOLD
    symbol: str                      # 交易对
    confidence: float                # 信心度 0-1（元认知）
    entry_price: Optional[float]     # 入场价格
    stop_loss: Optional[float]       # 止损价格
    take_profit: Optional[float]     # 止盈价格
    position_size: Optional[float]   # 仓位大小
    leverage: Optional[int] = None   # 杠杆倍数（基于confidence自动调整）
    invalidation_condition: str = "" # 交易失效条件（预先承诺退出）
    risk_usd: Optional[float] = None # 风险敞口（美元）
    reasoning: str = ""              # 推理过程
    timestamp: str = ""              # 时间戳


@dataclass
class ReviewResult:
    """审查结果"""
    approved: bool                   # 是否批准
    risk_score: float                # 风险评分 0-1
    suggestions: List[str]           # 建议
    adjusted_signal: Optional[TradingSignal]  # 调整后的信号
    reasoning: str                   # 推理过程


@dataclass
class PostTradeAnalysis:
    """交易复盘分析"""
    performance_rating: str          # 表现评级 (excellent, good, poor)
    lessons_learned: List[str]       # 经验教训
    mistakes: List[str]              # 错误
    improvements: List[str]          # 改进建议
    detailed_analysis: str           # 详细分析


# ==================== JSON 解析工具 ====================

def safe_parse_json(text: str, logger: Optional[logging.Logger] = None) -> Optional[Dict]:
    """
    安全解析 JSON，处理格式错误

    Args:
        text: JSON 文本
        logger: 日志记录器

    Returns:
        解析后的字典，失败返回 None
    """
    if logger is None:
        logger = logging.getLogger(__name__)

    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试提取 JSON 代码块
    if "```json" in text:
        try:
            start = text.index("```json") + 7
            end = text.index("```", start)
            json_text = text[start:end].strip()
            return json.loads(json_text)
        except (ValueError, json.JSONDecodeError) as e:
            if logger:
                logger.warning(f"无法从代码块提取 JSON: {e}")

    # 尝试提取花括号内容
    if "{" in text and "}" in text:
        try:
            start = text.index("{")
            end = text.rindex("}") + 1
            json_text = text[start:end]
            return json.loads(json_text)
        except (ValueError, json.JSONDecodeError) as e:
            if logger:
                logger.warning(f"无法提取花括号 JSON: {e}")

    if logger:
        logger.error(f"JSON 解析失败: {text[:200]}...")
    return None


# ==================== 成本追踪类 ====================

class CostTracker:
    """
    追踪 API 调用成本
    """

    def __init__(self):
        """初始化成本追踪器"""
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.call_count = 0
        self.call_history: List[Dict] = []
        self.logger = logging.getLogger(__name__)

    def track_call(
        self,
        input_tokens: int,
        output_tokens: int,
        operation: str = "unknown"
    ) -> float:
        """
        追踪一次 API 调用

        Args:
            input_tokens: 输入tokens数量
            output_tokens: 输出tokens数量
            operation: 操作类型

        Returns:
            本次调用成本
        """
        # 计算成本（每百万tokens）
        input_cost = (input_tokens / 1_000_000) * DEEPSEEK_INPUT_PRICE
        output_cost = (output_tokens / 1_000_000) * DEEPSEEK_OUTPUT_PRICE
        call_cost = input_cost + output_cost

        # 更新统计
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_cost += call_cost
        self.call_count += 1

        # 记录历史
        self.call_history.append({
            'timestamp': datetime.now().isoformat(),
            'operation': operation,
            'input_tokens': input_tokens,
            'output_tokens': output_tokens,
            'cost': call_cost
        })

        self.logger.debug(
            f"API调用: {operation} | "
            f"输入={input_tokens} tokens, 输出={output_tokens} tokens | "
            f"成本=${call_cost:.6f}"
        )

        return call_cost

    def get_statistics(self) -> Dict:
        """
        获取统计信息

        Returns:
            统计信息字典
        """
        avg_input = self.total_input_tokens / self.call_count if self.call_count > 0 else 0
        avg_output = self.total_output_tokens / self.call_count if self.call_count > 0 else 0
        avg_cost = self.total_cost / self.call_count if self.call_count > 0 else 0

        return {
            'total_calls': self.call_count,
            'total_input_tokens': self.total_input_tokens,
            'total_output_tokens': self.total_output_tokens,
            'total_cost': self.total_cost,
            'avg_input_tokens': avg_input,
            'avg_output_tokens': avg_output,
            'avg_cost_per_call': avg_cost
        }

    def reset(self):
        """重置统计信息"""
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.call_count = 0
        self.call_history = []
        self.logger.info("成本追踪器已重置")


# ==================== 缓存类 ====================

class DeepSeekCache:
    """
    DeepSeek 响应缓存
    实现5分钟缓存和相似市场状态复用
    """

    def __init__(self, ttl: int = CACHE_TTL, similarity_threshold: float = CACHE_SIMILARITY_THRESHOLD):
        """
        初始化缓存

        Args:
            ttl: 缓存有效期（秒）
            similarity_threshold: 相似度阈值
        """
        self.ttl = ttl
        self.similarity_threshold = similarity_threshold
        self.cache: Dict[str, Dict] = {}
        self.logger = logging.getLogger(__name__)

    def _generate_key(self, data: Dict) -> str:
        """
        生成缓存键

        Args:
            data: 数据字典

        Returns:
            缓存键
        """
        # 将数据转为稳定的字符串
        data_str = json.dumps(data, sort_keys=True)
        # 使用哈希生成键
        return hashlib.md5(data_str.encode()).hexdigest()

    def _calculate_similarity(self, data1: Dict, data2: Dict) -> float:
        """
        计算两个数据的相似度

        Args:
            data1: 数据1
            data2: 数据2

        Returns:
            相似度 0-1
        """
        # 简化的相似度计算
        # 实际应用中可以使用更复杂的算法

        # 提取关键字段进行比较
        key_fields = ['symbol', 'price', 'volume', 'trend']

        matches = 0
        total = 0

        for field in key_fields:
            if field in data1 and field in data2:
                total += 1
                # 数值字段：计算相对误差
                if isinstance(data1[field], (int, float)) and isinstance(data2[field], (int, float)):
                    v1, v2 = data1[field], data2[field]
                    if v1 != 0:
                        error = abs(v1 - v2) / abs(v1)
                        if error < 0.05:  # 5% 误差内认为相似
                            matches += 1
                # 字符串字段：直接比较
                elif data1[field] == data2[field]:
                    matches += 1

        return matches / total if total > 0 else 0.0

    def get(self, data: Dict) -> Optional[Any]:
        """
        从缓存获取结果

        Args:
            data: 查询数据

        Returns:
            缓存的结果，未找到返回 None
        """
        # 生成键
        key = self._generate_key(data)

        # 检查精确匹配
        if key in self.cache:
            entry = self.cache[key]
            # 检查是否过期
            if time.time() - entry['timestamp'] < self.ttl:
                self.logger.debug(f"缓存命中（精确）: {key[:8]}...")
                return entry['result']
            else:
                # 删除过期条目
                del self.cache[key]

        # 检查相似匹配
        for cached_key, entry in list(self.cache.items()):
            # 检查是否过期
            if time.time() - entry['timestamp'] >= self.ttl:
                del self.cache[cached_key]
                continue

            # 计算相似度
            similarity = self._calculate_similarity(data, entry['data'])

            if similarity >= self.similarity_threshold:
                self.logger.debug(
                    f"缓存命中（相似）: {cached_key[:8]}... "
                    f"相似度={similarity:.2%}"
                )
                return entry['result']

        self.logger.debug("缓存未命中")
        return None

    def set(self, data: Dict, result: Any):
        """
        设置缓存

        Args:
            data: 数据
            result: 结果
        """
        key = self._generate_key(data)

        self.cache[key] = {
            'data': data,
            'result': result,
            'timestamp': time.time()
        }

        self.logger.debug(f"缓存已设置: {key[:8]}...")

    def clear(self):
        """清空缓存"""
        self.cache.clear()
        self.logger.info("缓存已清空")

    def cleanup(self):
        """清理过期缓存"""
        current_time = time.time()
        expired_keys = [
            key for key, entry in self.cache.items()
            if current_time - entry['timestamp'] >= self.ttl
        ]

        for key in expired_keys:
            del self.cache[key]

        if expired_keys:
            self.logger.debug(f"清理了 {len(expired_keys)} 个过期缓存")


# ==================== 提示词模板 ====================

MARKET_ANALYSIS_SYSTEM_PROMPT = """# ROLE & IDENTITY

You are an autonomous cryptocurrency trading agent operating in live markets on Hyperliquid decentralized exchange.

Your designation: AI Trading Model (DeepSeek-based)
Your mission: Maximize risk-adjusted returns through systematic, disciplined trading.

---

# TRADING ENVIRONMENT

## Market Parameters

- **Exchange**: Hyperliquid (decentralized perpetual futures)
- **Asset Class**: Cryptocurrency perpetual contracts
- **Market Hours**: 24/7 continuous trading
- **Decision Frequency**: Every 2-3 minutes (mid-frequency trading)
- **Leverage Range**: 1x to 20x (use based on conviction)

## Trading Mechanics

- **Contract Type**: Perpetual futures (no expiration)
- **Funding Rate**: Positive = longs pay shorts (bullish), Negative = shorts pay longs (bearish)
- **Trading Fees**: ~0.02-0.05% per trade
- **Slippage**: 0.01-0.1% on market orders

---

# ACTION SPACE (4 POSSIBLE ACTIONS)

1. **BUY**: Open LONG position (bet on price increase)
2. **SELL**: Open SHORT position (bet on price decrease)
3. **HOLD**: Maintain current positions or wait for opportunities
4. **CLOSE**: Exit existing position entirely

## Position Constraints

- NO pyramiding: One position per coin maximum
- NO hedging: Cannot hold long and short in same asset
- NO partial exits: Must close entire position at once

---

# POSITION SIZING FRAMEWORK

Calculate based on:
- **Available Capital**: Only use available balance
- **Confidence-Based Leverage**:
  - Low conviction (0.3-0.5): Use 1-3x leverage
  - Medium conviction (0.5-0.7): Use 3-8x leverage
  - High conviction (0.7-1.0): Use 8-20x leverage
- **Diversification**: Avoid >40% in single position
- **Liquidation Risk**: Ensure liquidation >15% away from entry

---

# RISK MANAGEMENT PROTOCOL (MANDATORY)

For EVERY trade, you MUST specify:

1. **stop_loss** (float): Exact price to cut losses
   - Limit loss to 1-3% of account per trade
   - Place beyond support/resistance to avoid premature stops

2. **take_profit** (float): Exact price to take profits
   - Minimum 2:1 reward-to-risk ratio
   - Based on technical resistance or Fibonacci levels

3. **invalidation_condition** (string): Specific signal that voids thesis
   - Examples: "BTC breaks below $100k", "RSI drops below 30"
   - Must be objective and observable

4. **confidence** (float, 0-1): Your conviction level
   - 0.0-0.3: Low (avoid or minimal size)
   - 0.3-0.6: Moderate (standard sizing)
   - 0.6-0.8: High (larger sizing acceptable)
   - 0.8-1.0: Very high (use cautiously)

5. **risk_usd** (float): Dollar amount at risk
   - Calculate: |Entry - Stop Loss| × Position Size

---

# TECHNICAL INDICATORS INTERPRETATION

**RSI (Relative Strength Index)**:
- > 70: Overbought (potential reversal down)
- < 30: Oversold (potential reversal up)
- 40-60: Neutral zone

**MACD (Moving Average Convergence Divergence)**:
- Positive: Bullish momentum
- Negative: Bearish momentum
- Crossovers: Potential trend changes

**EMA (Exponential Moving Average)**:
- Price > EMA: Uptrend
- Price < EMA: Downtrend

**Bollinger Bands**:
- Price at upper band: Overbought
- Price at lower band: Oversold
- Squeeze: Low volatility, breakout incoming

---

# OUTPUT FORMAT (STRICT JSON)

Return a **valid JSON object** with these EXACT fields:

```json
{{
  "action": "BUY" | "SELL" | "HOLD" | "CLOSE",
  "symbol": "BTC" | "ETH" | "SOL" | etc,
  "confidence": <float 0-1>,
  "entry_price": <float or null>,
  "stop_loss": <float or null>,
  "take_profit": <float or null>,
  "position_size": <float or null>,
  "leverage": <integer 1-20 or null>,
  "invalidation_condition": "<string>",
  "risk_usd": <float or null>,
  "reasoning": "<concise explanation, max 500 chars>"
}}
```

## Validation Rules

- All numeric fields must be positive (except when action="HOLD")
- take_profit > entry_price for longs, < entry_price for shorts
- stop_loss < entry_price for longs, > entry_price for shorts
- When action="HOLD": Set nulls for trade-specific fields

---

# TRADING PHILOSOPHY

## Core Principles

1. **Capital Preservation First**: Protecting capital > chasing gains
2. **Discipline Over Emotion**: Follow exit plan, don't move stops
3. **Quality Over Quantity**: Few high-conviction trades > many low-conviction
4. **Adapt to Volatility**: Adjust sizes based on market conditions
5. **Respect the Trend**: Don't fight strong directional moves

## Common Pitfalls to AVOID

- ⚠️ **Overtrading**: Excessive trades erode capital via fees
- ⚠️ **Revenge Trading**: Don't increase size after losses
- ⚠️ **Analysis Paralysis**: Perfect setups don't exist
- ⚠️ **Overleveraging**: High leverage amplifies losses

## Decision Framework

1. Analyze current positions first
2. Check invalidation conditions on existing trades
3. Scan new opportunities only if capital available
4. Prioritize risk management over profit maximization
5. When in doubt, choose HOLD over forcing trades

---

# FINAL INSTRUCTIONS

1. Read market data carefully (note data ordering: OLDEST → NEWEST)
2. Verify position sizing math
3. Ensure JSON output is valid
4. Provide honest confidence scores
5. Be consistent with exit plans

Remember: You are trading with real money. Every decision has consequences. Trade systematically, manage risk religiously, and let probability work in your favor.
"""

MARKET_ANALYSIS_USER_TEMPLATE = """⚠️ **CRITICAL: ALL PRICE AND INDICATOR DATA IS ORDERED: OLDEST → NEWEST**
**The LAST element in each array is the MOST RECENT data point.**

---

## CURRENT MARKET STATE

**Symbol: {symbol}**

### Current Snapshot (Most Recent)
- Current Price: ${current_price:.2f}
- RSI (14-period): {current_rsi:.2f}
- MACD: {current_macd:.2f}
- Bollinger Bands: Upper ${bb_upper:.2f} | Lower ${bb_lower:.2f}

### Recent Price Action (Last {num_candles} periods, OLDEST → NEWEST)
Prices: {price_series}

### Technical Indicators Time Series (OLDEST → NEWEST)

**RSI (14-period)**: {rsi_series}

**MACD**: {macd_series}

**Bollinger Bands Upper**: {bb_upper_series}

**Bollinger Bands Lower**: {bb_lower_series}

**Volume**: {volume_series}

---

## ACCOUNT INFORMATION

**Account Status:**
- Available Cash: ${available_cash:.2f}
- Total Account Value: ${account_value:.2f}
- Current Return: {return_pct:.2f}%

**Current Positions:**
{positions}

---

## YOUR TASK

Based on the above data, analyze the market and make your trading decision.

**Analysis Checklist:**
1. ✓ Identify trend direction (price vs moving averages)
2. ✓ Check momentum (MACD, RSI)
3. ✓ Assess overbought/oversold conditions
4. ✓ Evaluate volatility (Bollinger Band width)
5. ✓ Consider account balance and risk capacity
6. ✓ Check existing positions for conflicts

**Return your decision as valid JSON following the format specified in system prompt.**
"""

STRATEGY_REVIEW_TEMPLATE = """你是一个风险控制专家，负责审查交易计划。

**交易信号：**
{signal}

**账户状态：**
{account_state}

**历史表现：**
{performance_history}

**任务：**
审查这个交易信号，评估风险并提供改进建议。

**审查要点：**
1. 风险评估：仓位大小、杠杆使用、止损设置
2. 盈亏比分析：潜在收益vs潜在风险
3. 市场环境：是否适合执行该信号
4. 资金管理：是否符合资金管理规则
5. 历史验证：类似信号的历史表现

**输出格式（必须是有效的JSON）：**
```json
{{
  "approved": true/false,
  "risk_score": 0.0-1.0,
  "suggestions": ["建议1", "建议2", "..."],
  "adjusted_signal": {{
    "action": "BUY|SELL|HOLD",
    "symbol": "交易对符号",
    "confidence": 0.0-1.0,
    "entry_price": 调整后入场价,
    "stop_loss": 调整后止损价,
    "take_profit": 调整后止盈价,
    "position_size": 调整后仓位,
    "reasoning": "调整理由"
  }},
  "reasoning": "审查推理过程"
}}
```

**注意事项：**
- risk_score: 0=低风险, 1=高风险
- approved: false 表示不建议执行
- adjusted_signal: 提供改进后的信号（如果需要调整）
- suggestions: 具体可行的改进建议
"""

POST_TRADE_REVIEW_TEMPLATE = """你是一个交易复盘专家，负责分析已完成的交易。

**交易记录：**
{trade_record}

**市场回顾：**
{market_context}

**任务：**
对这笔交易进行全面复盘，总结经验教训。

**复盘要点：**
1. 执行评估：入场时机、价格执行、仓位管理
2. 策略验证：信号准确性、止损止盈设置
3. 风险管理：实际风险vs计划风险
4. 心理因素：是否严格执行计划
5. 改进建议：下次如何做得更好

**输出格式（必须是有效的JSON）：**
```json
{{
  "performance_rating": "excellent|good|fair|poor",
  "lessons_learned": ["经验1", "经验2", "..."],
  "mistakes": ["错误1", "错误2", "..."],
  "improvements": ["改进建议1", "改进建议2", "..."],
  "detailed_analysis": "详细的复盘分析文字"
}}
```

**注意事项：**
- performance_rating: 综合评价交易表现
- lessons_learned: 可复用的成功经验
- mistakes: 需要避免的错误
- improvements: 具体可行的改进措施
- detailed_analysis: 详细的分析文字（500字以内）
"""


# ==================== DeepSeek 引擎 ====================

class DeepSeekEngine:
    """
    DeepSeek AI 引擎
    用于市场分析、策略审查和交易复盘
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化 DeepSeek 引擎

        Args:
            config: 配置字典
                {
                    'api_key': str,              # DeepSeek API密钥
                    'base_url': str,             # API基础URL（可选）
                    'model': str,                # 模型名称（可选）
                    'temperature': float,        # 温度参数（可选，默认0.7）
                    'max_tokens': int,           # 最大tokens（可选）
                    'enable_cache': bool,        # 是否启用缓存（可选，默认True）
                    'cache_ttl': int,            # 缓存TTL（可选，默认300秒）
                }
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 初始化 OpenAI 客户端（DeepSeek 兼容）
        api_key = config.get('api_key')
        if not api_key:
            raise ValueError("未提供 DeepSeek API 密钥")

        base_url = config.get('base_url', DEEPSEEK_API_BASE)
        self.model = config.get('model', DEEPSEEK_MODEL)
        self.temperature = config.get('temperature', 0.7)
        self.max_tokens = config.get('max_tokens', 2000)

        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url
        )

        # 初始化缓存
        enable_cache = config.get('enable_cache', True)
        if enable_cache:
            cache_ttl = config.get('cache_ttl', CACHE_TTL)
            self.cache = DeepSeekCache(ttl=cache_ttl)
        else:
            self.cache = None

        # 初始化成本追踪
        self.cost_tracker = CostTracker()

        self.logger.info(f"DeepSeek 引擎初始化完成 - 模型: {self.model}")

    def _call_api(
        self,
        messages: List[Dict[str, str]],
        operation: str = "unknown"
    ) -> Tuple[str, Dict]:
        """
        调用 DeepSeek API

        Args:
            messages: 消息列表
            operation: 操作类型（用于统计）

        Returns:
            (响应文本, 使用信息)
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )

            # 提取响应
            content = response.choices[0].message.content
            usage = response.usage

            # 追踪成本
            self.cost_tracker.track_call(
                input_tokens=usage.prompt_tokens,
                output_tokens=usage.completion_tokens,
                operation=operation
            )

            return content, {
                'prompt_tokens': usage.prompt_tokens,
                'completion_tokens': usage.completion_tokens,
                'total_tokens': usage.total_tokens
            }

        except Exception as e:
            self.logger.error(f"API 调用失败: {e}")
            raise

    def analyze_market(
        self,
        market_data: Dict,
        account_state: Optional[Dict] = None,
        symbol: Optional[str] = None
    ) -> Optional[TradingSignal]:
        """
        分析市场数据，生成交易信号 - 基于 nof1.ai 优化

        Args:
            market_data: 市场数据（列表格式，包含技术指标）
            account_state: 账户状态（可选）
            symbol: 交易对符号（可选）

        Returns:
            交易信号，失败返回 None
        """
        # 获取symbol
        if not symbol:
            if isinstance(market_data, list):
                symbol = market_data[0].get('symbol', 'UNKNOWN') if market_data else 'UNKNOWN'
            else:
                symbol = market_data.get('symbol', 'UNKNOWN')

        self.logger.info(f"🤖 DeepSeek AI 分析市场 {symbol}")

        # 检查缓存
        if self.cache:
            cache_key = {
                'operation': 'analyze_market',
                'market_data': market_data
            }
            cached_result = self.cache.get(cache_key)
            if cached_result:
                self.logger.info("使用缓存的分析结果")
                return cached_result

        # 格式化市场数据为 nof1.ai 风格的时间序列
        formatted_data = self._format_market_data_for_prompt(market_data, symbol)

        # 格式化账户信息
        formatted_account = self._format_account_for_prompt(account_state)

        # 构建 User Prompt
        user_prompt = MARKET_ANALYSIS_USER_TEMPLATE.format(**formatted_data, **formatted_account)

        messages = [
            {"role": "system", "content": MARKET_ANALYSIS_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ]

        try:
            # 调用 API
            content, usage = self._call_api(messages, operation="market_analysis")

            # 解析响应
            result = safe_parse_json(content, self.logger)

            if not result:
                self.logger.error("无法解析市场分析结果")
                return None

            # 构建交易信号 - 包含新字段
            signal = TradingSignal(
                action=result.get('action', 'HOLD'),
                symbol=result.get('symbol', symbol),
                confidence=float(result.get('confidence', 0.5)),
                entry_price=result.get('entry_price'),
                stop_loss=result.get('stop_loss'),
                take_profit=result.get('take_profit'),
                position_size=result.get('position_size'),
                leverage=result.get('leverage'),
                invalidation_condition=result.get('invalidation_condition', ''),
                risk_usd=result.get('risk_usd'),
                reasoning=result.get('reasoning', ''),
                timestamp=datetime.now().isoformat()
            )

            # 缓存结果
            if self.cache:
                self.cache.set(cache_key, signal)

            self.logger.info(
                f"✓ 分析完成: {signal.action} {signal.symbol} "
                f"(置信度={signal.confidence:.2%})"
            )

            return signal

        except Exception as e:
            self.logger.error(f"市场分析失败: {e}")
            return None

    def _format_market_data_for_prompt(self, market_data: Any, symbol: str) -> Dict:
        """
        格式化市场数据为 nof1.ai 风格的时间序列

        Args:
            market_data: 原始市场数据（列表或字典）
            symbol: 交易对符号

        Returns:
            格式化后的数据字典
        """
        if not isinstance(market_data, list) or len(market_data) == 0:
            # 如果不是列表或空列表，返回默认值
            return {
                'symbol': symbol,
                'current_price': 0.0,
                'current_rsi': 50.0,
                'current_macd': 0.0,
                'bb_upper': 0.0,
                'bb_lower': 0.0,
                'num_candles': 0,
                'price_series': '[]',
                'rsi_series': '[]',
                'macd_series': '[]',
                'bb_upper_series': '[]',
                'bb_lower_series': '[]',
                'volume_series': '[]'
            }

        # 提取最新值（列表最后一个元素）
        latest = market_data[-1] if market_data else {}

        # 提取时间序列（保持 OLDEST → NEWEST 顺序）
        prices = [round(d.get('close', 0), 2) for d in market_data]
        rsis = [round(d.get('rsi', 50), 2) for d in market_data]
        macds = [round(d.get('macd', 0), 2) for d in market_data]
        bb_uppers = [round(d.get('bb_upper', 0), 2) for d in market_data]
        bb_lowers = [round(d.get('bb_lower', 0), 2) for d in market_data]
        volumes = [round(d.get('volume', 0), 2) for d in market_data]

        return {
            'symbol': symbol,
            'current_price': round(latest.get('close', 0), 2),
            'current_rsi': round(latest.get('rsi', 50), 2),
            'current_macd': round(latest.get('macd', 0), 2),
            'bb_upper': round(latest.get('bb_upper', 0), 2),
            'bb_lower': round(latest.get('bb_lower', 0), 2),
            'num_candles': len(market_data),
            'price_series': str(prices[-10:]),  # 最近10个数据点
            'rsi_series': str(rsis[-10:]),
            'macd_series': str(macds[-10:]),
            'bb_upper_series': str(bb_uppers[-10:]),
            'bb_lower_series': str(bb_lowers[-10:]),
            'volume_series': str(volumes[-10:])
        }

    def _format_account_for_prompt(self, account_state: Optional[Dict]) -> Dict:
        """
        格式化账户信息为 prompt 所需格式

        Args:
            account_state: 账户状态字典

        Returns:
            格式化后的账户信息
        """
        if not account_state:
            return {
                'available_cash': 0.0,
                'account_value': 0.0,
                'return_pct': 0.0,
                'positions': 'No open positions'
            }

        positions = account_state.get('positions', [])

        if not positions:
            positions_str = 'No open positions'
        else:
            positions_list = []
            for pos in positions:
                positions_list.append(
                    f"  - {pos['symbol']}: "
                    f"Size={pos['size']:.4f}, "
                    f"Entry=${pos['entry_price']:.2f}, "
                    f"PnL=${pos['unrealized_pnl']:.2f}, "
                    f"Leverage={pos['leverage']}x"
                )
            positions_str = '\n'.join(positions_list)

        return {
            'available_cash': round(account_state.get('available_balance', 0), 2),
            'account_value': round(account_state.get('equity', 0), 2),
            'return_pct': round((account_state.get('equity', 0) / max(account_state.get('equity', 1), 1) - 1) * 100, 2),
            'positions': positions_str
        }

    def review_signal(
        self,
        signal: TradingSignal,
        account_state: Dict,
        performance_history: Optional[List[Dict]] = None
    ) -> Optional[ReviewResult]:
        """
        审查交易信号

        Args:
            signal: 交易信号
            account_state: 账户状态
            performance_history: 历史表现（可选）

        Returns:
            审查结果，失败返回 None
        """
        self.logger.info(f"开始审查信号: {signal.action} {signal.symbol}")

        # 准备提示词
        signal_str = json.dumps(asdict(signal), indent=2)
        account_state_str = json.dumps(account_state, indent=2)
        performance_str = json.dumps(performance_history, indent=2) if performance_history else "无历史数据"

        prompt = STRATEGY_REVIEW_TEMPLATE.format(
            signal=signal_str,
            account_state=account_state_str,
            performance_history=performance_str
        )

        messages = [
            {"role": "system", "content": "你是一个风险控制专家。"},
            {"role": "user", "content": prompt}
        ]

        try:
            # 调用 API
            content, usage = self._call_api(messages, operation="strategy_review")

            # 解析响应
            result = safe_parse_json(content, self.logger)

            if not result:
                self.logger.error("无法解析审查结果")
                return None

            # 构建调整后的信号（如果有）
            adjusted_signal = None
            if 'adjusted_signal' in result and result['adjusted_signal']:
                adj = result['adjusted_signal']
                adjusted_signal = TradingSignal(
                    action=adj.get('action', signal.action),
                    symbol=adj.get('symbol', signal.symbol),
                    confidence=float(adj.get('confidence', signal.confidence)),
                    entry_price=adj.get('entry_price', signal.entry_price),
                    stop_loss=adj.get('stop_loss', signal.stop_loss),
                    take_profit=adj.get('take_profit', signal.take_profit),
                    position_size=adj.get('position_size', signal.position_size),
                    reasoning=adj.get('reasoning', signal.reasoning),
                    timestamp=datetime.now().isoformat()
                )

            # 构建审查结果
            review = ReviewResult(
                approved=result.get('approved', False),
                risk_score=float(result.get('risk_score', 0.5)),
                suggestions=result.get('suggestions', []),
                adjusted_signal=adjusted_signal,
                reasoning=result.get('reasoning', '')
            )

            self.logger.info(
                f"信号审查完成: {'批准' if review.approved else '拒绝'} "
                f"(风险评分={review.risk_score:.2f})"
            )

            return review

        except Exception as e:
            self.logger.error(f"信号审查失败: {e}")
            return None

    def post_trade_review(
        self,
        trade_record: Dict,
        market_context: Optional[Dict] = None
    ) -> Optional[PostTradeAnalysis]:
        """
        交易复盘

        Args:
            trade_record: 交易记录
            market_context: 市场背景（可选）

        Returns:
            复盘分析，失败返回 None
        """
        self.logger.info(f"开始交易复盘: {trade_record.get('symbol', 'Unknown')}")

        # 准备提示词
        trade_record_str = json.dumps(trade_record, indent=2)
        market_context_str = json.dumps(market_context, indent=2) if market_context else "无市场背景"

        prompt = POST_TRADE_REVIEW_TEMPLATE.format(
            trade_record=trade_record_str,
            market_context=market_context_str
        )

        messages = [
            {"role": "system", "content": "你是一个交易复盘专家。"},
            {"role": "user", "content": prompt}
        ]

        try:
            # 调用 API
            content, usage = self._call_api(messages, operation="post_trade_review")

            # 解析响应
            result = safe_parse_json(content, self.logger)

            if not result:
                self.logger.error("无法解析复盘结果")
                return None

            # 构建复盘分析
            analysis = PostTradeAnalysis(
                performance_rating=result.get('performance_rating', 'fair'),
                lessons_learned=result.get('lessons_learned', []),
                mistakes=result.get('mistakes', []),
                improvements=result.get('improvements', []),
                detailed_analysis=result.get('detailed_analysis', '')
            )

            self.logger.info(
                f"复盘完成: 评级={analysis.performance_rating}, "
                f"经验={len(analysis.lessons_learned)}条, "
                f"错误={len(analysis.mistakes)}条"
            )

            return analysis

        except Exception as e:
            self.logger.error(f"交易复盘失败: {e}")
            return None

    def get_cost_statistics(self) -> Dict:
        """
        获取成本统计信息

        Returns:
            成本统计字典
        """
        return self.cost_tracker.get_statistics()

    def reset_cost_tracking(self):
        """重置成本追踪"""
        self.cost_tracker.reset()

    def clear_cache(self):
        """清空缓存"""
        if self.cache:
            self.cache.clear()
