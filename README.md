# HyperQuant AI - AI驱动的量化交易系统

<div align="center">

[![Python Version](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-production--ready-brightgreen.svg)]()
[![Exchange](https://img.shields.io/badge/exchange-Hyperliquid-blue.svg)]()
[![AI](https://img.shields.io/badge/AI-DeepSeek--v3-purple.svg)]()

</div>

## 📖 项目简介

HyperQuant AI 是一个基于 DeepSeek-v3 大模型的量化交易系统，集成了 Hyperliquid 交易所、技术指标分析、风险管理、订单管理、仓位管理和数据存储等完整模块，支持模拟和实盘交易。

### ✨ 核心特性

- 🤖 **AI驱动决策**: 集成 DeepSeek-v3 大模型，深度分析市场数据生成交易信号
- 🛡️ **全面风险控制**: 10项风险检查机制（杠杆、止损、仓位、波动率等）
- 📊 **智能订单管理**: 完整订单生命周期管理，支持限价/市价单，自动重试和状态监控
- 💼 **高级仓位管理**: 支持多空双向、加仓减仓、自动止损止盈、清算价格计算
- 📈 **实时数据采集**: WebSocket 实时行情订阅和历史数据采集
- 🔧 **技术指标库**: 11种技术指标（RSI、MACD、布林带、均线、成交量指标等）
- 💾 **持久化存储**: SQLite 数据库存储市场数据、交易记录、订单历史
- 🔄 **双模式运行**: 支持模拟交易（Paper Trading）和实盘交易（Live Trading）

## 🏗️ 项目结构

```
hyperquant-ai/
├── config/                      # 配置文件
│   └── config.yaml             # 主配置文件（API密钥、风险参数等）
├── core/                        # 核心模块
│   ├── hyperliquid_client.py   # Hyperliquid 交易所客户端
│   ├── deepseek_engine.py      # DeepSeek AI 分析引擎
│   ├── risk_manager.py         # 风险管理器（10项检查）
│   ├── order_manager.py        # 订单管理器（生命周期管理）
│   └── position_manager.py     # 仓位管理器（止损止盈）
├── data/                        # 数据模块
│   ├── collector.py            # 数据采集器（实时+历史）
│   ├── indicators.py           # 技术指标计算库（11种指标）
│   └── storage.py              # 数据存储（SQLite）
├── scripts/                     # 测试脚本
│   └── test_*.py               # 各模块测试脚本
├── docs/                        # 文档目录
│   ├── order_position_usage.md # 订单仓位使用文档
│   └── ORDER_POSITION_IMPLEMENTATION.md # 实现说明
├── logs/                        # 日志目录（自动创建）
├── data/                        # 数据库目录（自动创建）
├── main.py                      # 主程序入口
├── start_paper.sh              # Linux/Mac 模拟交易启动脚本
├── start_live.sh               # Linux/Mac 实盘交易启动脚本
├── start_paper.bat             # Windows 模拟交易启动脚本
├── start_live.bat              # Windows 实盘交易启动脚本
├── requirements.txt            # Python 依赖
└── README.md                   # 项目说明
```

## 🚀 快速开始

### 1. 环境要求

- Python 3.9+
- pip 包管理器

### 2. 安装依赖

```bash
# 克隆项目
git clone <your-repo-url>
cd hyperquant-ai

# 创建虚拟环境（推荐）
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

主要依赖：
- `hyperliquid-python-sdk`: Hyperliquid 交易所 SDK
- `openai`: DeepSeek API 客户端
- `pandas`, `numpy`: 数据处理
- `PyYAML`: 配置文件解析
- `websockets`: WebSocket 连接

### 3. 配置

编辑 `config/config.yaml`，填入必要的 API 密钥和参数：

```yaml
# Hyperliquid 配置
hyperliquid:
  testnet: true                    # 是否使用测试网
  private_key: "YOUR_PRIVATE_KEY"  # 钱包私钥
  account_address: "YOUR_ADDRESS"  # 账户地址

# DeepSeek API 配置
deepseek:
  api_key: "YOUR_DEEPSEEK_API_KEY" # DeepSeek API 密钥
  base_url: "https://api.deepseek.com"
  model: "deepseek-chat"

# 风险管理参数
risk:
  max_position_size: 0.1           # 单个仓位最大占账户比例
  max_leverage: 5                  # 最大杠杆倍数
  max_daily_loss: 0.05             # 单日最大亏损比例
  max_drawdown: 0.15               # 最大回撤比例
  min_profit_ratio: 0.015          # 最小止盈比例
  max_loss_ratio: 0.01             # 最大止损比例
  position_limit: 5                # 最大持仓数量
  daily_trade_limit: 20            # 单日最大交易次数
  consecutive_loss_limit: 3        # 连续亏损次数限制

# 交易参数
trading:
  default_leverage: 3              # 默认杠杆倍数
  order_timeout: 30                # 订单超时时间（秒）
  check_interval: 5                # 仓位检查间隔（秒）
```

### 4. 运行系统

#### 方式一：使用启动脚本（推荐）

**Linux / macOS:**
```bash
# 模拟交易（默认：BTC,ETH,SOL，60秒周期）
./start_paper.sh

# 自定义交易对和周期
./start_paper.sh "BTC,ETH" 120

# 实盘交易（谨慎！）
./start_live.sh "BTC" 60
```

**Windows:**
```cmd
REM 模拟交易
start_paper.bat

REM 自定义参数
start_paper.bat BTC,ETH 120

REM 实盘交易
start_live.bat BTC 60
```

#### 方式二：直接使用 Python

```bash
# 模拟交易
python main.py --mode paper --symbols BTC,ETH,SOL --interval 60

# 实盘交易
python main.py --mode live --symbols BTC --interval 60

# 自定义配置和日志
python main.py \
    --mode paper \
    --symbols BTC,ETH \
    --interval 120 \
    --config config/config.yaml \
    --log-level DEBUG \
    --log-file logs/trading.log
```

## 📊 命令行参数

| 参数 | 说明 | 默认值 | 示例 |
|------|------|--------|------|
| `--config` | 配置文件路径 | config/config.yaml | --config my_config.yaml |
| `--mode` | 运行模式（paper/live） | paper | --mode live |
| `--symbols` | 交易币种（逗号分隔） | BTC | --symbols BTC,ETH,SOL |
| `--interval` | 检查周期（秒） | 60 | --interval 120 |
| `--log-level` | 日志级别 | INFO | --log-level DEBUG |
| `--log-file` | 日志文件路径 | None | --log-file logs/trade.log |

## 🔄 交易流程

系统运行的完整交易流程：

```
1. 📊 采集市场数据
   └─ 获取实时行情、订单簿、最新成交数据

2. 📈 计算技术指标
   └─ RSI, MACD, 布林带, 均线, 成交量指标等

3. 🤖 AI 信号生成
   └─ DeepSeek 分析市场状态，生成交易信号
   └─ 包含方向、强度、入场价、止损、止盈等

4. 🛡️ 风险控制检查
   └─ 10项风险检查（杠杆、仓位、波动率等）
   └─ 不通过则拒绝信号

5. 💼 执行交易
   └─ 订单管理器下单
   └─ 仓位管理器管理仓位
   └─ 自动执行止损止盈
```

## 🛡️ 风险管理

系统内置 10 项风险检查机制：

1. **仓位大小检查**: 确保单个仓位不超过账户比例限制
2. **杠杆倍数检查**: 确保杠杆在允许范围内
3. **止损设置检查**: 确保止损价格合理（0.5%-2%）
4. **止盈设置检查**: 确保止盈比例大于最小值
5. **当前持仓数检查**: 确保不超过最大持仓数量
6. **单日交易次数检查**: 防止过度交易
7. **连续亏损检查**: 连续亏损达限制后暂停交易
8. **单日亏损检查**: 单日亏损达限制后停止交易
9. **最大回撤检查**: 账户回撤达限制后停止交易
10. **市场波动率检查**: 高波动环境下调整仓位

## 📝 日志说明

### 控制台输出
- 系统启动信息
- 账户状态和持仓情况
- 每个交易周期的执行进度
- 信号生成和风险检查结果
- 订单执行状态
- 实时统计信息

### 日志文件（可选）
通过 `--log-file` 参数指定，所有日志会同时写入文件，便于后续分析。

### 日志级别
- `DEBUG`: 最详细，包含所有调试信息
- `INFO`: 正常运行信息（默认）
- `WARNING`: 警告信息
- `ERROR`: 错误信息

## 💡 使用示例

### 示例 1：单币种模拟交易（新手推荐）
```bash
./start_paper.sh "BTC" 60
```
- 仅交易 BTC
- 每 60 秒检查一次
- 模拟环境，不使用真实资金

### 示例 2：多币种模拟交易
```bash
./start_paper.sh "BTC,ETH,SOL" 120
```
- 同时交易 BTC、ETH、SOL
- 每 120 秒检查一次
- 适合测试多币种策略

### 示例 3：实盘单币种交易（谨慎使用）
```bash
./start_live.sh "BTC" 60
```
- 实盘交易 BTC
- 需要二次确认（输入 "YES"）
- ⚠️ 使用真实资金

### 示例 4：自定义配置和日志
```bash
python main.py \
    --mode paper \
    --symbols BTC,ETH \
    --interval 60 \
    --config config/custom_config.yaml \
    --log-level DEBUG \
    --log-file logs/debug_$(date +%Y%m%d_%H%M%S).log
```

## 🔧 故障排除

### 问题 1: 无法连接到 Hyperliquid
**解决方案**:
- 检查网络连接
- 确认 API 密钥配置正确
- 检查是否在正确的网络（主网/测试网）

### 问题 2: DeepSeek API 调用失败
**解决方案**:
- 确认 API 密钥有效
- 检查 API 配额是否用完
- 查看网络是否能访问 DeepSeek API

### 问题 3: 订单下单失败
**解决方案**:
- 检查账户余额是否充足
- 确认交易对是否正确
- 查看日志了解具体错误信息
- 检查风险参数是否过于严格

### 问题 4: 系统性能问题
**解决方案**:
- 增加检查周期（`--interval`）
- 减少交易币种数量
- 降低日志级别（从 DEBUG 改为 INFO）
- 优化数据库（定期清理旧数据）

## 📚 更多文档

- [订单和仓位管理详细文档](docs/order_position_usage.md)
- [订单和仓位实现说明](docs/ORDER_POSITION_IMPLEMENTATION.md)
- [测试脚本使用](scripts/)

## ⚠️ 安全注意事项

### 1. API 密钥安全
- **不要** 将 API 密钥硬编码在代码中
- **不要** 将包含密钥的配置文件提交到 Git
- 使用 `.gitignore` 排除敏感配置文件
- 定期更换 API 密钥

### 2. 实盘交易风险
- **先在测试网充分测试**，确保策略稳定
- **从小资金开始**，逐步增加投入
- **设置合理的风险参数**，避免过度杠杆
- **持续监控系统**，及时发现异常
- **准备好紧急停止**，使用 Ctrl+C 可以优雅退出

### 3. 网络和系统稳定性
- 确保网络连接稳定
- 建议使用 VPS 或专用服务器运行
- 定期检查系统日志
- 设置告警机制（如异常时发送通知）

### 4. 数据备份
- 定期备份数据库文件（`data/*.db`）
- 保存重要的日志文件
- 记录系统配置变更

## 📄 免责声明

**重要提示**：本系统仅供学习和研究使用。加密货币交易具有高风险，可能导致全部资金损失。

- 本系统不保证盈利
- 使用本系统交易的所有风险由用户自行承担
- 作者不对任何直接或间接损失负责
- 请在充分了解风险的情况下使用本系统
- 建议先在模拟环境中充分测试

**投资有风险，入市需谨慎！**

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

- 问题反馈: [GitHub Issues](https://github.com/yourusername/hyperquant-ai/issues)

---

**🚀 Happy Trading!**
