# HyperQuant AI - Quick Start Guide
# 快速开始指南

**Version**: 1.0.0
**For**: 新手和有经验的用户

---

## 🚀 5分钟快速开始

### Step 1: 安装 (2分钟)

```bash
# 1. 克隆仓库
git clone <repository_url>
cd hyperquant-ai

# 2. 安装依赖
pip install -r requirements.txt

# 3. 验证安装
python -c "import yaml, pandas, openai; print('✅ Dependencies OK')"
```

### Step 2: 配置 (2分钟)

```bash
# 1. 复制配置示例
cp config/config.example.yaml config/config.yaml

# 2. 编辑配置
vim config/config.yaml
```

**最小配置**:
```yaml
hyperliquid:
  testnet: true
  private_key: "YOUR_PRIVATE_KEY"
  account_address: "YOUR_ADDRESS"

deepseek:
  api_key: "YOUR_DEEPSEEK_API_KEY"

risk:
  max_position_size: 0.1
  max_leverage: 5
```

### Step 3: 运行 (1分钟)

```bash
# 模拟交易 - 安全测试
./start_paper.sh "BTC" 60

# 观察输出
# ✅ 系统启动
# ✅ 账户状态显示
# ✅ 开始交易循环
```

**恭喜! 🎉 您的量化交易系统已经运行!**

---

## 🎉 新功能速览 (v1.1.0)

### 7大高级策略已集成！

本版本基于Hyperliquid Trading Skill新增7大专业交易策略：

#### 仓位管理策略
1. **试仓策略** - 3%资金试探，盈利后加仓
2. **分批加仓** - 回撤时金字塔加仓降低成本
3. **分批止盈** - 阶梯式止盈锁定利润
4. **追踪止损** - 动态跟随价格保护浮盈

#### 风险管理功能
5. **ATR自适应止损** - 波动率智能止损
6. **综合风险评分** - 0-100分实时风险监控
7. **保证金多级监控** - 5级保证金预警系统

**详细文档**: 查看 `ADVANCED_STRATEGIES_GUIDE.md`

**快速启用**:
```yaml
# config/config.yaml
trading:
  advanced_strategies:
    test_position:
      enabled: true  # 启用试仓
    scale_in:
      enabled: true  # 启用分批加仓
    take_profit:
      enabled: true  # 启用分批止盈
    trailing_stop:
      enabled: true  # 启用追踪止损
  risk:
    use_adaptive_stops: true  # 启用ATR止损
    risk_score_enabled: true  # 启用风险评分
```

---

## 📖 详细使用指南

### 第一次使用 - 推荐流程

#### 1. 测试网测试 (必须)

```bash
# 确保使用测试网
testnet: true

# 启动模拟交易
./start_paper.sh "BTC" 60
```

**观察内容**:
- ✅ 数据采集是否正常
- ✅ AI分析是否工作
- ✅ 订单是否正确执行
- ✅ 风控是否生效

**运行时间**: 至少1小时，建议24小时

#### 2. 检查日志

```bash
# 查看实时日志
tail -f logs/paper_trading.log

# 检查错误
grep ERROR logs/paper_trading.log

# 查看交易记录
grep "Order placed" logs/paper_trading.log
```

#### 3. 调整参数

根据测试结果调整 `config/config.yaml`:

```yaml
risk:
  max_position_size: 0.05  # 从小开始
  max_leverage: 2          # 低杠杆
  max_daily_loss: 0.02     # 严格止损
```

#### 4. 长期测试

```bash
# 运行7天模拟交易
nohup ./start_paper.sh "BTC,ETH" 60 > /dev/null 2>&1 &

# 定期检查
ps aux | grep main.py
tail logs/paper_trading.log
```

#### 5. 实盘交易 (谨慎!)

```bash
# ⚠️ 准备工作
# 1. 模拟交易至少运行7天
# 2. 胜率 > 50%
# 3. 风控正常工作
# 4. 无系统错误

# 从小资金开始 (≤ $100)
./start_live.sh "BTC" 60

# 持续监控
tail -f logs/live_trading.log
```

---

## 🎯 常见使用场景

### 场景 1: 学习量化交易

```bash
# 1. 单币种、长周期
./start_paper.sh "BTC" 300

# 2. 观察系统如何:
#    - 采集数据
#    - 分析市场
#    - 生成信号
#    - 管理风险
#    - 执行交易

# 3. 修改参数，观察变化
```

### 场景 2: 策略测试

```bash
# 1. 修改 AI prompt (core/deepseek_engine.py)
# 2. 调整风控参数 (config/config.yaml)
# 3. 运行测试
./start_paper.sh "BTC,ETH,SOL" 60

# 4. 分析结果
python -c "
from data.storage import DataStorage
db = DataStorage('data/trading.db')
stats = db.get_trading_statistics()
print(stats)
"
```

### 场景 3: 多币种交易

```bash
# 同时交易多个币种
./start_paper.sh "BTC,ETH,SOL,AVAX,MATIC" 120

# 注意:
# - 风控会限制总持仓数 (position_limit)
# - 每个币种独立分析
# - 统一的风险管理
```

### 场景 4: 实时监控

```bash
# 终端1: 运行系统
./start_paper.sh "BTC" 60

# 终端2: 实时日志
tail -f logs/paper_trading.log

# 终端3: 错误监控
watch -n 5 'grep ERROR logs/paper_trading.log | tail -10'

# 终端4: 资源监控
watch -n 5 'ps aux | grep main.py'
```

---

## 🔧 命令参考

### 启动命令

```bash
# 模拟交易
./start_paper.sh [symbols] [interval]
./start_paper.sh "BTC" 60           # 单币种
./start_paper.sh "BTC,ETH,SOL" 120  # 多币种

# 实盘交易
./start_live.sh [symbols] [interval]
./start_live.sh "BTC" 60            # ⚠️ 真实资金

# Python 直接运行
python main.py \
    --mode paper \
    --symbols BTC,ETH \
    --interval 60 \
    --config config/config.yaml \
    --log-level INFO \
    --log-file logs/trading.log
```

### 测试命令

```bash
# 运行所有测试
./run_tests.sh

# 特定测试
./run_tests.sh unit          # 单元测试
./run_tests.sh integration   # 集成测试
./run_tests.sh exchange      # 交易所测试
./run_tests.sh ai            # AI引擎测试
./run_tests.sh risk          # 风险管理测试

# 覆盖率报告
./run_tests.sh coverage
open htmlcov/index.html
```

### 数据库查询

```python
# 查看交易统计
python -c "
from data.storage import DataStorage
db = DataStorage('data/trading.db')
stats = db.get_trading_statistics()
import json
print(json.dumps(stats, indent=2))
"

# 查看最近交易
python -c "
from data.storage import DataStorage
db = DataStorage('data/trading.db')
trades = db.get_recent_trades(limit=10)
for trade in trades:
    print(trade)
"
```

---

## ⚙️ 配置详解

### 核心配置

```yaml
# Hyperliquid 交易所
hyperliquid:
  testnet: true              # true=测试网, false=主网
  private_key: "0x..."       # 钱包私钥
  account_address: "0x..."   # 账户地址

# DeepSeek AI
deepseek:
  api_key: "sk-..."          # API密钥
  base_url: "https://api.deepseek.com"
  model: "deepseek-chat"     # 模型名称
  max_tokens: 2000           # 最大token数
  temperature: 0.7           # 温度参数
```

### 风险参数

```yaml
risk:
  max_position_size: 0.1     # 单仓位最大10%
  max_leverage: 5            # 最大5倍杠杆
  max_daily_loss: 0.05       # 单日最大亏损5%
  max_drawdown: 0.15         # 最大回撤15%
  min_profit_ratio: 0.015    # 最小止盈1.5%
  max_loss_ratio: 0.01       # 最大止损1%
  position_limit: 5          # 最多5个持仓
  daily_trade_limit: 20      # 每日最多20笔交易
  consecutive_loss_limit: 3  # 连续亏损限制3次
```

### 交易参数

```yaml
trading:
  default_leverage: 3        # 默认3倍杠杆
  order_timeout: 30          # 订单超时30秒
  check_interval: 5          # 仓位检查间隔5秒
```

---

## 🛠️ 故障排除

### 问题 1: 无法连接交易所

**症状**: `Connection failed` 或 `API error`

**解决**:
```bash
# 1. 检查网络
ping hyperliquid.xyz

# 2. 检查API密钥
# 确保 private_key 和 account_address 正确

# 3. 检查测试网配置
testnet: true  # 确保使用测试网

# 4. 查看详细日志
python main.py --log-level DEBUG
```

### 问题 2: AI API调用失败

**症状**: `DeepSeek API error` 或 `Rate limit`

**解决**:
```bash
# 1. 检查API密钥
# 确保 deepseek.api_key 正确

# 2. 检查配额
# 登录 DeepSeek 查看剩余配额

# 3. 减少调用频率
# 增加 --interval 参数 (如: 300秒)

# 4. 查看成本统计
# 日志中会显示总请求数和成本
```

### 问题 3: 订单下单失败

**症状**: `Order placement failed`

**解决**:
```bash
# 1. 检查余额
# 确保账户有足够余额

# 2. 检查风控参数
# 可能被风控拒绝，查看日志原因

# 3. 检查交易对
# 确保 symbols 正确 (如: BTC, 不是 BTCUSDT)

# 4. 检查杠杆
# 可能超过最大杠杆限制
```

### 问题 4: 系统停止响应

**症状**: 程序挂起或无输出

**解决**:
```bash
# 1. 检查进程
ps aux | grep main.py

# 2. 杀死进程
pkill -f main.py

# 3. 清理数据库锁
rm data/*.db-journal

# 4. 重新启动
./start_paper.sh "BTC" 60
```

### 问题 5: 内存或CPU占用过高

**症状**: 系统资源占用高

**解决**:
```bash
# 1. 增加检查间隔
--interval 300  # 5分钟

# 2. 减少交易币种
--symbols BTC  # 仅交易BTC

# 3. 降低日志级别
--log-level WARNING

# 4. 定期清理数据库
python -c "
from data.storage import DataStorage
db = DataStorage('data/trading.db')
db.cleanup_old_data(days=7)
"
```

---

## 📊 监控和维护

### 日常监控

```bash
# 1. 检查系统状态
ps aux | grep main.py

# 2. 查看最新日志
tail -20 logs/paper_trading.log

# 3. 检查错误
grep ERROR logs/*.log | tail -20

# 4. 查看统计
python -c "
from data.storage import DataStorage
db = DataStorage('data/trading.db')
print(db.get_trading_statistics())
"
```

### 定期维护

```bash
# 每周任务
# 1. 清理旧日志
find logs/ -name "*.log" -mtime +7 -delete

# 2. 备份数据库
cp data/trading.db data/trading_backup_$(date +%Y%m%d).db

# 3. 查看性能
./run_tests.sh coverage

# 4. 更新系统
git pull
pip install -r requirements.txt --upgrade
```

---

## 💡 最佳实践

### 1. 渐进式学习

```
Week 1: 熟悉系统
  - 阅读文档
  - 运行测试
  - 模拟交易单币种

Week 2-3: 参数调优
  - 尝试不同风控参数
  - 测试多币种交易
  - 分析交易结果

Week 4+: 实盘准备
  - 长期模拟交易
  - 验证策略稳定性
  - 准备实盘资金
```

### 2. 风险管理

```yaml
# 新手配置 (保守)
risk:
  max_position_size: 0.05    # 5%
  max_leverage: 2            # 2倍
  max_daily_loss: 0.02       # 2%

# 有经验用户 (平衡)
risk:
  max_position_size: 0.1     # 10%
  max_leverage: 3            # 3倍
  max_daily_loss: 0.05       # 5%

# 激进用户 (高风险)
risk:
  max_position_size: 0.15    # 15%
  max_leverage: 5            # 5倍
  max_daily_loss: 0.10       # 10%
```

### 3. 实盘交易建议

```
1. 资金管理
   - 初始资金 ≤ $100
   - 不要投入全部资金
   - 准备承受全部损失

2. 监控频率
   - 前3天: 实时监控
   - 第1周: 每天检查2-3次
   - 稳定后: 每天检查1次

3. 风险意识
   - 设置止损
   - 及时获利了结
   - 不追涨杀跌
   - 保持冷静
```

---

## 🎓 进阶使用

### 自定义AI策略

编辑 `core/deepseek_engine.py`:

```python
# 修改分析提示词
system_prompt = """
你是一个专业的加密货币交易员。
分析市场数据和技术指标，给出交易建议。

# 你的自定义策略逻辑
...
"""
```

### 自定义风控规则

编辑 `core/risk_manager.py`:

```python
def check_signal(self, signal, account_state):
    # 添加你的自定义检查
    if self.custom_check(signal):
        return RiskCheckResult(
            is_safe=False,
            reason="Custom check failed"
        )
    ...
```

### 添加新的技术指标

编辑 `data/indicators.py`:

```python
def calculate_my_indicator(prices, period=14):
    """你的自定义指标"""
    # 实现你的指标逻辑
    ...
    return result
```

---

## 📞 获取帮助

### 文档资源

- **README.md**: 项目总览
- **tests/README.md**: 测试指南
- **docs/**: 详细文档
- **CODE_REVIEW.md**: 代码审查
- **SECURITY_CHECKLIST.md**: 安全指南

### 社区支持

- **GitHub Issues**: 报告问题
- **GitHub Discussions**: 交流讨论
- **Email**: [support@hyperquant.ai]

### 常见问题

访问项目Wiki查看更多FAQ

---

## ✅ 检查清单

### 开始前

- [ ] Python 3.9+ 已安装
- [ ] 依赖已安装
- [ ] 配置文件已设置
- [ ] 测试已通过

### 模拟交易前

- [ ] 使用测试网
- [ ] 风控参数合理
- [ ] 日志系统正常
- [ ] 了解交易逻辑

### 实盘交易前

- [ ] 模拟交易 ≥ 7天
- [ ] 系统稳定无错误
- [ ] 胜率 > 50%
- [ ] 从小资金开始
- [ ] 准备好承受损失

---

**祝您交易顺利! 🚀**

**重要提醒**: 加密货币交易有高风险，请谨慎投资！
