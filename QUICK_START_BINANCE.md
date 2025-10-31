# 🚀 Binance 快速开始指南

**5 分钟完成配置和测试**

---

## 📦 步骤 1: 安装依赖

```bash
pip install python-binance
```

---

## 🔑 步骤 2: 获取 API 凭证

### 测试网（推荐新手）

1. 访问 Binance 合约测试网:
   ```
   https://testnet.binancefuture.com/
   ```

2. 使用 GitHub 账号登录

3. 点击右上角 "API Keys" → "Generate HMAC_SHA256 Key"

4. 保存 API Key 和 Secret Key

---

## ⚙️ 步骤 3: 配置环境变量

### 方法 A: 临时环境变量

```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"
```

### 方法 B: .env 文件（推荐）

创建 `.env` 文件:

```bash
# Binance API 凭证
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

确保 `.env` 在 `.gitignore` 中！

---

## 🧪 步骤 4: 测试连接

```bash
python test_binance_connection.py
```

**期望输出**:
```
✅ 初始化成功
💰 USDT 余额: 10000.00
📊 总权益: $10000.00
💲 BTC 价格: $110000.00
✅ 杠杆设置成功
✅ Binance 合约接口测试完成
```

---

## 🎯 步骤 5: 启动交易系统

### 5.1 复制配置文件

```bash
cp config/config_binance.yaml config/config.yaml
```

### 5.2 编辑配置（可选）

```yaml
exchange:
  name: "binance"
  api_key: "${BINANCE_API_KEY}"
  api_secret: "${BINANCE_API_SECRET}"
  market_type: "futures"  # futures=合约, spot=现货
  testnet: true

trading:
  symbols:
    - "BTCUSDT"
    - "ETHUSDT"

  position:
    leverage: 10  # 杠杆倍数
```

### 5.3 启动系统

```bash
python main.py --mode paper --symbols BTCUSDT --interval 180
```

**参数说明**:
- `--mode paper`: 模拟交易模式
- `--symbols BTCUSDT`: 交易 BTC/USDT
- `--interval 180`: 每 180 秒分析一次

---

## 📊 查看运行日志

```bash
# 实时查看
tail -f logs/trading.log

# 查看 AI 决策
grep "生成信号\|置信度" logs/trading.log | tail -20
```

---

## 🔄 常见操作

### 切换到现货交易

编辑 `config/config.yaml`:

```yaml
exchange:
  market_type: "spot"  # 改为现货
```

### 切换回 Hyperliquid

```yaml
exchange:
  name: "hyperliquid"
  private_key: "0x..."
```

### 查看账户余额

```bash
python -c "
from core.binance_exchange import BinanceExchange
import os

exchange = BinanceExchange(
    api_key=os.getenv('BINANCE_API_KEY'),
    api_secret=os.getenv('BINANCE_API_SECRET'),
    testnet=True,
    is_futures=True
)

print(f'余额: {exchange.get_balance(\"USDT\")} USDT')
"
```

---

## ❓ 故障排查

### 问题 1: `ImportError: No module named 'binance'`

**解决**: 安装依赖
```bash
pip install python-binance
```

### 问题 2: `APIError(code=-2015): Invalid API-key`

**原因**: API Key 未设置或错误

**解决**:
```bash
# 检查环境变量
echo $BINANCE_API_KEY
echo $BINANCE_API_SECRET

# 重新设置
export BINANCE_API_KEY="your_key"
export BINANCE_API_SECRET="your_secret"
```

### 问题 3: `APIError(code=-1021): Timestamp out of sync`

**原因**: 系统时间不同步

**解决** (macOS):
```bash
sudo sntp -sS time.apple.com
```

**解决** (Linux):
```bash
sudo ntpdate pool.ntp.org
```

### 问题 4: 测试网账户无余额

**解决**:
- 合约测试网自动分配 10,000 USDT
- 如果没有，尝试退出重新登录
- 或访问测试网论坛申请

---

## 📚 更多资源

| 资源 | 链接/文件 |
|------|----------|
| 完整集成文档 | `BINANCE_INTEGRATION_COMPLETE.md` |
| 详细配置指南 | `config/binance_setup.md` |
| 交易示例 | `examples/binance_trading_example.py` |
| 连接测试 | `test_binance_connection.py` |

---

## ✅ 检查清单

完成以下步骤确保系统正常:

- [ ] 安装 `python-binance` 依赖
- [ ] 获取 Binance 测试网 API Key
- [ ] 设置环境变量
- [ ] 运行连接测试（所有项通过）
- [ ] 复制并修改配置文件
- [ ] 启动交易系统
- [ ] 查看日志确认 AI 正常工作

---

## 🎉 完成！

如果所有步骤都成功，你现在应该看到:

```
🚀 初始化 HyperQuant AI 交易系统
📡 初始化交易所客户端...
   交易所: Binance 合约 (测试网)
✅ 所有模块初始化完成

🔍 分析交易对: BTCUSDT
📡 第1步: 采集市场数据...
   ✓ 获取101条K线数据
   ✓ 当前价格: $110,929.5
🤖 第3步: AI分析生成信号...
   ✓ 生成信号: BUY/SELL/HOLD
   ✓ 置信度: 75%
```

**系统正在自主运行！** 🎊

---

*快速开始指南 v1.0*
*系统版本: HyperQuant AI v2.1*
