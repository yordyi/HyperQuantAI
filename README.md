# HyperQuant AI - AI驱动的量化交易系统

<div align="center">

[![Python Version](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-development-orange.svg)]()

</div>

## 📖 项目简介

HyperQuant AI 是一个基于人工智能的量化交易系统，集成了深度学习、强化学习和传统量化策略，支持多交易所、多币种的自动化交易。

### ✨ 核心特性

- 🤖 **AI驱动**: 使用深度学习模型进行市场预测和信号生成
- 📊 **多策略支持**: 集成多种量化策略和AI策略
- 🔄 **实时交易**: 支持实盘、模拟和回测模式
- 🛡️ **风险管理**: 完善的风险控制和仓位管理系统
- 📈 **可视化监控**: 实时监控仪表板和告警系统
- 🔌 **多交易所**: 支持 Binance、OKX、Bybit 等主流交易所

## 🏗️ 项目结构

```
hyperquant-ai/
├── config/              # 配置文件
│   ├── config.yaml      # 主配置文件
│   └── __init__.py
├── core/                # 核心模块
│   ├── exchange.py      # 交易所连接器
│   ├── ai_engine.py     # AI引擎
│   ├── order_manager.py # 订单管理
│   ├── position_manager.py  # 仓位管理
│   ├── risk_manager.py  # 风险管理
│   └── __init__.py
├── data/                # 数据层
│   ├── collector.py     # 数据采集
│   ├── storage.py       # 数据存储
│   ├── indicators.py    # 技术指标
│   ├── market_feed.py   # 市场数据流
│   └── __init__.py
├── strategies/          # 策略模块
│   ├── base_strategy.py # 策略基类
│   ├── ai_strategy.py   # AI策略
│   └── __init__.py
├── backtest/            # 回测模块
│   ├── engine.py        # 回测引擎
│   ├── metrics.py       # 性能指标
│   ├── reports.py       # 报告生成
│   └── __init__.py
├── monitor/             # 监控模块
│   ├── dashboard.py     # 监控仪表板
│   ├── alerts.py        # 告警系统
│   ├── logger.py        # 日志管理
│   └── __init__.py
├── utils/               # 工具模块
│   ├── helpers.py       # 辅助函数
│   ├── validators.py    # 验证器
│   ├── formatters.py    # 格式化工具
│   └── __init__.py
├── tests/               # 测试文件
│   └── __init__.py
├── scripts/             # 脚本工具
├── docs/                # 文档
├── logs/                # 日志目录
├── main.py              # 主程序入口
├── requirements.txt     # 依赖包
├── .env.example         # 环境变量模板
├── .gitignore          # Git忽略文件
└── README.md            # 项目说明
```

## 🚀 快速开始

### 1. 环境要求

- Python 3.9+
- pip 或 conda

### 2. 安装依赖

```bash
# 克隆项目
git clone <your-repo-url>
cd hyperquant-ai

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，填入你的API密钥
vim .env

# 修改配置文件（可选）
vim config/config.yaml
```

### 4. 运行

```bash
# 回测模式
python main.py --mode backtest

# 模拟交易
python main.py --mode paper --dashboard

# 实盘交易（谨慎使用）
python main.py --mode live --dashboard
```

## 📊 使用示例

### 回测示例

```python
from backtest.engine import BacktestEngine
from strategies.ai_strategy import AIStrategy

# 配置回测参数
config = {
    'initial_capital': 10000,
    'start_date': '2023-01-01',
    'end_date': '2024-01-01',
}

# 创建策略实例
strategy = AIStrategy(config)

# 运行回测
engine = BacktestEngine(config, strategy)
results = engine.run()

# 查看结果
print(f"总收益率: {results['total_return']:.2%}")
print(f"夏普比率: {results['sharpe_ratio']:.2f}")
print(f"最大回撤: {results['max_drawdown']:.2%}")
```

### 实盘交易示例

```python
from core.exchange import ExchangeConnector
from strategies.ai_strategy import AIStrategy

# 创建交易所连接
exchange = ExchangeConnector({
    'name': 'binance',
    'api_key': 'YOUR_API_KEY',
    'api_secret': 'YOUR_API_SECRET'
})

# 创建策略
strategy = AIStrategy(exchange=exchange)

# 运行策略
strategy.run(paper_trading=True)  # 模拟交易
```

## 🧪 测试

```bash
# 运行所有测试
pytest tests/

# 运行特定测试
pytest tests/test_strategy.py

# 生成覆盖率报告
pytest --cov=. tests/
```

## 📈 性能指标

系统会自动计算以下性能指标：

- **收益指标**: 总收益率、年化收益率、月度收益
- **风险指标**: 波动率、最大回撤、夏普比率、索提诺比率
- **交易指标**: 胜率、盈亏比、平均持仓时间
- **效率指标**: 卡玛比率、信息比率

## ⚠️ 风险提示

1. **投资有风险**: 量化交易存在亏损风险，请谨慎使用
2. **测试先行**: 在实盘前务必进行充分的回测和模拟交易
3. **风险控制**: 合理设置止损、仓位限制等风险参数
4. **API安全**: 妥善保管API密钥，建议使用只读或限制权限的密钥
5. **市场监控**: 密切关注市场变化，及时调整策略参数

## 🛠️ 开发计划

- [ ] 多时间框架分析
- [ ] 高频交易支持
- [ ] 更多AI模型集成（Transformer、GAN等）
- [ ] 情绪分析和新闻因子
- [ ] 链上数据整合
- [ ] 移动端监控APP
- [ ] 策略市场和分享平台

## 📝 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

## 🤝 贡献

欢迎贡献代码、报告问题或提出建议！

1. Fork 本项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

## 📧 联系方式

- 项目地址: [GitHub](https://github.com/yourusername/hyperquant-ai)
- 问题反馈: [Issues](https://github.com/yourusername/hyperquant-ai/issues)

## 🙏 致谢

感谢所有开源项目和社区的支持。

---

**⚡ Made with passion by HyperQuant AI Team**
