# HyperQuant AI Test Suite

完整的测试套件，覆盖核心模块和集成测试。

## 📁 测试文件结构

```
tests/
├── __init__.py              # 测试包初始化
├── conftest.py              # Pytest配置和共享fixtures
├── README.md                # 测试文档（本文件）
├── test_exchange.py         # 交易所客户端测试
├── test_ai_engine.py        # AI引擎测试
├── test_risk_manager.py     # 风险管理器测试
└── test_integration.py      # 集成测试
```

## 🚀 运行测试

### 安装测试依赖

```bash
pip install -r requirements-test.txt
```

### 运行所有测试

```bash
# 运行所有测试
pytest

# 详细输出
pytest -v

# 显示打印信息
pytest -s
```

### 运行特定测试文件

```bash
# 测试交易所模块
pytest tests/test_exchange.py -v

# 测试AI引擎
pytest tests/test_ai_engine.py -v

# 测试风险管理器
pytest tests/test_risk_manager.py -v

# 测试集成
pytest tests/test_integration.py -v
```

### 运行特定测试类或函数

```bash
# 运行特定测试类
pytest tests/test_exchange.py::TestConnection -v

# 运行特定测试函数
pytest tests/test_exchange.py::TestConnection::test_init_success -v
```

### 使用标记运行测试

```bash
# 只运行单元测试
pytest -m unit

# 只运行集成测试
pytest -m integration

# 排除慢速测试
pytest -m "not slow"

# 只运行风险管理相关测试
pytest -m risk

# 只运行AI相关测试
pytest -m ai
```

## 📊 代码覆盖率

### 生成覆盖率报告

```bash
# 终端显示覆盖率
pytest --cov=core --cov=data --cov-report=term-missing

# 生成HTML报告
pytest --cov=core --cov=data --cov-report=html

# 查看HTML报告
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux
start htmlcov/index.html  # Windows
```

### 覆盖率要求

- **最低要求**: 80%
- **目标**: 90%+

## 📝 测试分类

### 1. 单元测试 (Unit Tests)

测试单个模块的功能：

```bash
pytest -m unit
```

包括：
- 交易所连接测试
- 订单管理测试
- AI信号生成测试
- 风险检查测试
- 仓位计算测试

### 2. 集成测试 (Integration Tests)

测试多个模块协作：

```bash
pytest -m integration
```

包括：
- 完整交易流程测试
- 模拟交易测试
- 多模块协作测试

### 3. 性能测试 (Performance Tests)

测试系统性能：

```bash
pytest -m slow
```

## 🧪 测试覆盖范围

### test_exchange.py (交易所测试)

✅ 连接测试
- 成功初始化
- 缺少必需参数
- 获取交易所信息

✅ 账户测试
- 获取账户状态
- 获取持仓信息
- 余额查询

✅ 订单测试
- 市价单下单
- 限价单下单
- 订单参数验证
- API错误处理

✅ 撤单测试
- 单个订单撤销
- 批量撤单
- 撤单失败处理

✅ 异常处理
- 网络超时
- 连接错误
- API限流
- 余额不足

### test_ai_engine.py (AI引擎测试)

✅ 初始化测试
- 配置验证
- 默认参数

✅ API调用测试
- 成功调用
- 错误处理
- 超时处理
- 限流处理

✅ JSON解析测试
- 有效JSON
- Markdown格式
- 无效JSON
- 缺少字段

✅ 缓存机制测试
- 缓存命中
- 缓存过期
- 不同交易对

✅ 成本追踪测试
- 单次请求
- 多次请求
- 成本统计

### test_risk_manager.py (风险管理测试)

✅ 仓位计算测试
- 基础计算
- 带杠杆计算
- 仓位上限
- 无效参数

✅ 风控检查测试
- 有效信号
- 仓位超限
- 杠杆超限
- 止损止盈验证
- 持仓数量限制
- 交易次数限制

✅ 每日亏损测试
- P&L更新
- 连续亏损
- 亏损限制
- 每日重置

✅ 回撤测试
- 正常回撤
- 回撤超限
- 峰值更新

### test_integration.py (集成测试)

✅ 完整交易流程
- 买入流程
- 卖出流程
- 风控拒绝

✅ 模拟交易
- 买卖测试
- 多币种测试
- 止损测试

✅ 多模块协作
- 交易所+风险管理
- AI+订单管理
- 订单+仓位管理
- 完整系统集成

✅ 错误处理
- 连接失败
- API错误
- 下单失败
- 优雅降级

## 🔧 编写新测试

### 测试模板

```python
import pytest
from unittest.mock import Mock, patch

class TestYourFeature:
    """测试你的功能"""

    def test_basic_functionality(self, sample_config):
        """测试基本功能"""
        # Arrange (准备)
        input_data = {...}

        # Act (执行)
        result = your_function(input_data)

        # Assert (断言)
        assert result is not None
        assert result['status'] == 'success'

    def test_error_handling(self):
        """测试错误处理"""
        with pytest.raises(ValueError):
            your_function(invalid_data)
```

### 使用 Fixtures

```python
def test_with_fixtures(sample_config, sample_account_state):
    """使用共享fixtures"""
    # 直接使用fixture提供的数据
    assert sample_config['risk']['max_leverage'] == 5
    assert sample_account_state['account_value'] == 10000.0
```

### Mock 外部依赖

```python
def test_with_mock(self):
    """使用mock测试"""
    with patch('module.ExternalAPI') as mock_api:
        mock_api.return_value.call.return_value = {'status': 'ok'}

        result = your_function()

        assert result['status'] == 'ok'
        mock_api.return_value.call.assert_called_once()
```

## 📈 持续集成

### GitHub Actions 配置示例

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: '3.9'
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install -r requirements-test.txt
      - name: Run tests
        run: |
          pytest --cov=. --cov-report=xml
      - name: Upload coverage
        uses: codecov/codecov-action@v2
```

## ⚠️ 注意事项

1. **不要在测试中使用真实API密钥**
2. **使用mock避免真实的API调用**
3. **测试数据使用fixtures，保持可复用**
4. **每个测试应该独立，不依赖其他测试**
5. **测试名称要清晰描述测试内容**

## 🐛 调试测试

### 运行失败的测试

```bash
# 只运行上次失败的测试
pytest --lf

# 第一个失败就停止
pytest -x

# 显示详细错误信息
pytest -vv
```

### 使用 pdb 调试

```bash
# 失败时进入调试器
pytest --pdb

# 在测试开始时进入调试器
pytest --trace
```

### 查看打印输出

```bash
# 显示所有打印信息
pytest -s

# 只显示失败测试的打印
pytest --tb=short
```

## 📚 更多资源

- [Pytest 文档](https://docs.pytest.org/)
- [Pytest-cov 文档](https://pytest-cov.readthedocs.io/)
- [Python Mock 文档](https://docs.python.org/3/library/unittest.mock.html)

---

**Happy Testing! 🧪**
