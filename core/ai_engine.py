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
    """交易信号"""
    action: str                      # BUY, SELL, HOLD
    symbol: str                      # 交易对
    confidence: float                # 信心度 0-1
    entry_price: Optional[float]     # 入场价格
    stop_loss: Optional[float]       # 止损价格
    take_profit: Optional[float]     # 止盈价格
    position_size: Optional[float]   # 仓位大小
    reasoning: str                   # 推理过程
    timestamp: str                   # 时间戳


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

MARKET_ANALYSIS_TEMPLATE = """你是一个专业的量化交易分析师，专注于加密货币市场分析。

**当前市场数据：**
{market_data}

**账户状态：**
{account_state}

**任务：**
基于以上信息，进行深度市场分析并生成交易信号。

**分析要点：**
1. 技术分析：价格趋势、支撑阻力位、技术指标
2. 市场情绪：成交量、订单簿深度、资金流向
3. 风险评估：波动率、流动性、市场异常
4. 策略建议：入场时机、仓位管理、止损止盈

**输出格式（必须是有效的JSON）：**
```json
{{
  "action": "BUY|SELL|HOLD",
  "symbol": "交易对符号",
  "confidence": 0.0-1.0,
  "entry_price": 入场价格（可选）,
  "stop_loss": 止损价格（可选）,
  "take_profit": 止盈价格（可选）,
  "position_size": 仓位大小（可选）,
  "reasoning": "详细的分析推理过程"
}}
```

**注意事项：**
- 必须返回有效的JSON格式
- confidence 要基于分析确定性
- reasoning 要详细说明决策依据
- 考虑当前账户状态和风险承受能力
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
        account_state: Optional[Dict] = None
    ) -> Optional[TradingSignal]:
        """
        分析市场数据，生成交易信号

        Args:
            market_data: 市场数据
            account_state: 账户状态（可选）

        Returns:
            交易信号，失败返回 None
        """
        self.logger.info(f"开始分析市场: {market_data.get('symbol', 'Unknown')}")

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

        # 准备提示词
        account_state_str = json.dumps(account_state, indent=2) if account_state else "无账户信息"
        market_data_str = json.dumps(market_data, indent=2)

        prompt = MARKET_ANALYSIS_TEMPLATE.format(
            market_data=market_data_str,
            account_state=account_state_str
        )

        messages = [
            {"role": "system", "content": "你是一个专业的量化交易分析师。"},
            {"role": "user", "content": prompt}
        ]

        try:
            # 调用 API
            content, usage = self._call_api(messages, operation="market_analysis")

            # 解析响应
            result = safe_parse_json(content, self.logger)

            if not result:
                self.logger.error("无法解析市场分析结果")
                return None

            # 构建交易信号
            signal = TradingSignal(
                action=result.get('action', 'HOLD'),
                symbol=result.get('symbol', market_data.get('symbol', 'UNKNOWN')),
                confidence=float(result.get('confidence', 0.5)),
                entry_price=result.get('entry_price'),
                stop_loss=result.get('stop_loss'),
                take_profit=result.get('take_profit'),
                position_size=result.get('position_size'),
                reasoning=result.get('reasoning', ''),
                timestamp=datetime.now().isoformat()
            )

            # 缓存结果
            if self.cache:
                self.cache.set(cache_key, signal)

            self.logger.info(
                f"市场分析完成: {signal.action} {signal.symbol} "
                f"(信心度={signal.confidence:.2%})"
            )

            return signal

        except Exception as e:
            self.logger.error(f"市场分析失败: {e}")
            return None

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
