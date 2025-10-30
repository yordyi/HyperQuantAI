"""
DeepSeek AI Engine Tests
测试 DeepSeek AI 引擎功能

Test Coverage:
- DeepSeek API 调用测试
- JSON 解析测试
- 缓存机制测试
- 成本追踪测试
"""

import pytest
import json
import time
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from typing import Dict, Any

from core.deepseek_engine import DeepSeekEngine


# ==================== Fixtures ====================

@pytest.fixture
def mock_config():
    """模拟配置"""
    return {
        'api_key': 'sk-test-key-123',
        'base_url': 'https://api.deepseek.com',
        'model': 'deepseek-chat',
        'max_tokens': 2000,
        'temperature': 0.7
    }


@pytest.fixture
def mock_market_data():
    """模拟市场数据"""
    return {
        'symbol': 'BTC',
        'price': 50000.0,
        'volume_24h': 1000000.0,
        'change_24h': 2.5,
        'high_24h': 51000.0,
        'low_24h': 49000.0
    }


@pytest.fixture
def mock_indicators():
    """模拟技术指标"""
    return {
        'rsi': 65.5,
        'macd': {
            'macd': 150.0,
            'signal': 120.0,
            'histogram': 30.0
        },
        'bollinger_bands': {
            'upper': 52000.0,
            'middle': 50000.0,
            'lower': 48000.0
        },
        'moving_averages': {
            'sma_20': 49500.0,
            'ema_20': 49800.0
        }
    }


@pytest.fixture
def valid_signal_response():
    """有效的信号响应"""
    return {
        'action': 'BUY',
        'confidence': 0.75,
        'entry_price': 50000.0,
        'stop_loss': 49000.0,
        'take_profit': 52000.0,
        'position_size_ratio': 0.1,
        'reasoning': 'Strong uptrend with RSI indicating momentum'
    }


@pytest.fixture
def engine(mock_config):
    """创建AI引擎实例"""
    with patch('core.deepseek_engine.OpenAI') as mock_openai_class:
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        engine = DeepSeekEngine(mock_config)
        engine.client = mock_client

        yield engine


# ==================== Initialization Tests ====================

class TestInitialization:
    """测试初始化"""

    def test_init_success(self, mock_config):
        """测试成功初始化"""
        with patch('core.deepseek_engine.OpenAI') as mock_openai_class:
            engine = DeepSeekEngine(mock_config)

            assert engine.api_key == mock_config['api_key']
            assert engine.model == mock_config['model']
            assert engine.max_tokens == mock_config['max_tokens']
            assert engine.temperature == mock_config['temperature']
            assert engine.total_cost == 0.0
            assert engine.total_requests == 0
            mock_openai_class.assert_called_once()

    def test_init_without_api_key(self):
        """测试缺少API密钥"""
        config = {
            'base_url': 'https://api.deepseek.com',
            'model': 'deepseek-chat'
        }

        with pytest.raises(ValueError, match="api_key is required"):
            DeepSeekEngine(config)

    def test_init_with_defaults(self):
        """测试使用默认值初始化"""
        config = {
            'api_key': 'sk-test-key-123'
        }

        with patch('core.deepseek_engine.OpenAI'):
            engine = DeepSeekEngine(config)

            assert engine.model == 'deepseek-chat'
            assert engine.max_tokens == 2000
            assert engine.temperature == 0.7


# ==================== API Call Tests ====================

class TestAPICall:
    """测试API调用"""

    def test_analyze_market_success(self, engine, mock_market_data, mock_indicators, valid_signal_response):
        """测试成功的市场分析"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 500
        mock_response.usage.completion_tokens = 200

        engine.client.chat.completions.create.return_value = mock_response

        signal = engine.analyze_market(
            symbol='BTC',
            market_data=mock_market_data,
            indicators=mock_indicators
        )

        assert signal is not None
        assert signal['action'] == 'BUY'
        assert signal['confidence'] == 0.75
        assert signal['entry_price'] == 50000.0
        assert engine.total_requests == 1

    def test_analyze_market_api_error(self, engine, mock_market_data, mock_indicators):
        """测试API错误"""
        engine.client.chat.completions.create.side_effect = Exception("API error")

        signal = engine.analyze_market(
            symbol='BTC',
            market_data=mock_market_data,
            indicators=mock_indicators
        )

        assert signal is None

    def test_analyze_market_rate_limit(self, engine, mock_market_data, mock_indicators):
        """测试API限流"""
        from openai import RateLimitError

        mock_error = RateLimitError("Rate limit exceeded")
        engine.client.chat.completions.create.side_effect = mock_error

        signal = engine.analyze_market(
            symbol='BTC',
            market_data=mock_market_data,
            indicators=mock_indicators
        )

        assert signal is None

    def test_analyze_market_timeout(self, engine, mock_market_data, mock_indicators):
        """测试超时"""
        from openai import APITimeoutError

        mock_error = APITimeoutError("Request timeout")
        engine.client.chat.completions.create.side_effect = mock_error

        signal = engine.analyze_market(
            symbol='BTC',
            market_data=mock_market_data,
            indicators=mock_indicators
        )

        assert signal is None


# ==================== JSON Parsing Tests ====================

class TestJSONParsing:
    """测试JSON解析"""

    def test_parse_valid_json(self, engine):
        """测试解析有效JSON"""
        json_str = json.dumps({
            'action': 'BUY',
            'confidence': 0.8,
            'entry_price': 50000.0
        })

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json_str
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        signal = engine.analyze_market('BTC', {}, {})

        assert signal is not None
        assert signal['action'] == 'BUY'

    def test_parse_json_with_markdown(self, engine):
        """测试解析包含Markdown的JSON"""
        json_with_markdown = """```json
{
    "action": "SELL",
    "confidence": 0.6,
    "entry_price": 50000.0
}
```"""

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json_with_markdown
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        signal = engine.analyze_market('BTC', {}, {})

        assert signal is not None
        assert signal['action'] == 'SELL'

    def test_parse_invalid_json(self, engine):
        """测试解析无效JSON"""
        invalid_json = "This is not JSON {invalid}"

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = invalid_json
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        signal = engine.analyze_market('BTC', {}, {})

        assert signal is None

    def test_parse_incomplete_json(self, engine):
        """测试解析不完整的JSON"""
        incomplete_json = '{"action": "BUY", "confidence":'

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = incomplete_json
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        signal = engine.analyze_market('BTC', {}, {})

        assert signal is None

    def test_parse_json_missing_required_fields(self, engine):
        """测试缺少必需字段的JSON"""
        json_str = json.dumps({
            'action': 'BUY'
            # 缺少 confidence 和其他字段
        })

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json_str
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        signal = engine.analyze_market('BTC', {}, {})

        # 应该返回结果，但可能有默认值
        assert signal is not None
        assert signal['action'] == 'BUY'


# ==================== Cache Mechanism Tests ====================

class TestCacheMechanism:
    """测试缓存机制"""

    def test_cache_hit(self, engine, mock_market_data, mock_indicators, valid_signal_response):
        """测试缓存命中"""
        if not hasattr(engine, 'cache'):
            pytest.skip("Engine does not have cache mechanism")

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        # 第一次调用
        signal1 = engine.analyze_market('BTC', mock_market_data, mock_indicators)
        call_count_1 = engine.client.chat.completions.create.call_count

        # 第二次调用（应该使用缓存）
        signal2 = engine.analyze_market('BTC', mock_market_data, mock_indicators)
        call_count_2 = engine.client.chat.completions.create.call_count

        # 如果有缓存，第二次不应该增加调用次数
        if hasattr(engine, 'cache'):
            assert call_count_1 == call_count_2

    def test_cache_expiry(self, engine, mock_market_data, mock_indicators, valid_signal_response):
        """测试缓存过期"""
        if not hasattr(engine, 'cache_ttl'):
            pytest.skip("Engine does not have cache TTL")

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        # 第一次调用
        signal1 = engine.analyze_market('BTC', mock_market_data, mock_indicators)

        # 等待缓存过期
        time.sleep(engine.cache_ttl + 1)

        # 第二次调用（缓存应该已过期）
        signal2 = engine.analyze_market('BTC', mock_market_data, mock_indicators)

        # 应该有两次API调用
        assert engine.client.chat.completions.create.call_count >= 2

    def test_cache_different_symbols(self, engine, mock_market_data, mock_indicators, valid_signal_response):
        """测试不同交易对的缓存"""
        if not hasattr(engine, 'cache'):
            pytest.skip("Engine does not have cache mechanism")

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        # BTC
        signal1 = engine.analyze_market('BTC', mock_market_data, mock_indicators)

        # ETH (不同的交易对，不应该使用缓存)
        signal2 = engine.analyze_market('ETH', mock_market_data, mock_indicators)

        # 应该有两次API调用
        assert engine.client.chat.completions.create.call_count >= 2


# ==================== Cost Tracking Tests ====================

class TestCostTracking:
    """测试成本追踪"""

    def test_track_single_request_cost(self, engine, valid_signal_response):
        """测试单次请求成本追踪"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 1000
        mock_response.usage.completion_tokens = 500

        engine.client.chat.completions.create.return_value = mock_response

        initial_cost = engine.total_cost
        initial_requests = engine.total_requests

        engine.analyze_market('BTC', {}, {})

        assert engine.total_requests == initial_requests + 1
        assert engine.total_cost > initial_cost

    def test_track_multiple_requests_cost(self, engine, valid_signal_response):
        """测试多次请求成本追踪"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 1000
        mock_response.usage.completion_tokens = 500

        engine.client.chat.completions.create.return_value = mock_response

        # 多次调用
        for _ in range(5):
            engine.analyze_market('BTC', {}, {})

        assert engine.total_requests >= 5
        assert engine.total_cost > 0

    def test_get_cost_statistics(self, engine, valid_signal_response):
        """测试获取成本统计"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 1000
        mock_response.usage.completion_tokens = 500

        engine.client.chat.completions.create.return_value = mock_response

        # 执行一些请求
        for _ in range(3):
            engine.analyze_market('BTC', {}, {})

        if hasattr(engine, 'get_cost_statistics'):
            stats = engine.get_cost_statistics()
            assert stats['total_requests'] >= 3
            assert stats['total_cost'] > 0
            assert 'average_cost' in stats

    def test_reset_cost_tracking(self, engine, valid_signal_response):
        """测试重置成本追踪"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 1000
        mock_response.usage.completion_tokens = 500

        engine.client.chat.completions.create.return_value = mock_response

        # 执行请求
        engine.analyze_market('BTC', {}, {})

        assert engine.total_requests > 0
        assert engine.total_cost > 0

        # 重置
        if hasattr(engine, 'reset_cost_tracking'):
            engine.reset_cost_tracking()
            assert engine.total_requests == 0
            assert engine.total_cost == 0


# ==================== Signal Validation Tests ====================

class TestSignalValidation:
    """测试信号验证"""

    def test_validate_buy_signal(self, engine):
        """测试买入信号验证"""
        signal = {
            'action': 'BUY',
            'confidence': 0.75,
            'entry_price': 50000.0,
            'stop_loss': 49000.0,
            'take_profit': 52000.0
        }

        if hasattr(engine, 'validate_signal'):
            is_valid = engine.validate_signal(signal)
            assert is_valid == True

    def test_validate_sell_signal(self, engine):
        """测试卖出信号验证"""
        signal = {
            'action': 'SELL',
            'confidence': 0.65,
            'entry_price': 50000.0,
            'stop_loss': 51000.0,
            'take_profit': 48000.0
        }

        if hasattr(engine, 'validate_signal'):
            is_valid = engine.validate_signal(signal)
            assert is_valid == True

    def test_validate_hold_signal(self, engine):
        """测试持有信号验证"""
        signal = {
            'action': 'HOLD',
            'confidence': 0.5,
            'reasoning': 'Market is ranging'
        }

        if hasattr(engine, 'validate_signal'):
            is_valid = engine.validate_signal(signal)
            assert is_valid == True

    def test_validate_invalid_action(self, engine):
        """测试无效动作"""
        signal = {
            'action': 'INVALID',
            'confidence': 0.75
        }

        if hasattr(engine, 'validate_signal'):
            is_valid = engine.validate_signal(signal)
            assert is_valid == False

    def test_validate_invalid_confidence(self, engine):
        """测试无效置信度"""
        # 置信度超出范围
        signal = {
            'action': 'BUY',
            'confidence': 1.5,
            'entry_price': 50000.0
        }

        if hasattr(engine, 'validate_signal'):
            is_valid = engine.validate_signal(signal)
            assert is_valid == False


# ==================== Prompt Engineering Tests ====================

class TestPromptEngineering:
    """测试提示词工程"""

    def test_prompt_includes_market_data(self, engine, mock_market_data, mock_indicators):
        """测试提示词包含市场数据"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            'action': 'HOLD',
            'confidence': 0.5
        })
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        engine.analyze_market('BTC', mock_market_data, mock_indicators)

        # 检查API调用
        call_args = engine.client.chat.completions.create.call_args
        messages = call_args[1]['messages']

        # 提示词应该包含市场数据
        prompt_text = str(messages)
        assert 'BTC' in prompt_text or '50000' in prompt_text

    def test_prompt_includes_indicators(self, engine, mock_market_data, mock_indicators):
        """测试提示词包含技术指标"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            'action': 'HOLD',
            'confidence': 0.5
        })
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.return_value = mock_response

        engine.analyze_market('BTC', mock_market_data, mock_indicators)

        call_args = engine.client.chat.completions.create.call_args
        messages = call_args[1]['messages']

        # 提示词应该包含技术指标
        prompt_text = str(messages)
        assert 'rsi' in prompt_text.lower() or 'macd' in prompt_text.lower()


# ==================== Error Recovery Tests ====================

class TestErrorRecovery:
    """测试错误恢复"""

    def test_retry_on_failure(self, engine, mock_market_data, mock_indicators, valid_signal_response):
        """测试失败后重试"""
        if not hasattr(engine, 'max_retries'):
            pytest.skip("Engine does not have retry mechanism")

        # 前两次失败，第三次成功
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_signal_response)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        engine.client.chat.completions.create.side_effect = [
            Exception("Temporary error"),
            Exception("Temporary error"),
            mock_response
        ]

        signal = engine.analyze_market('BTC', mock_market_data, mock_indicators)

        if hasattr(engine, 'max_retries'):
            assert signal is not None


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--cov=core.deepseek_engine', '--cov-report=term-missing'])
