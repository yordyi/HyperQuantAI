# 🚰 Hyperliquid 测试网水龙头指南

## 📍 你的新测试网钱包信息

**钱包地址**: `0x58190815feafA193f25a73b0920DE41f331DAE1a`  
**私钥**: `0x937ed314606ba7a61b14765551211f2bfce7513bf46e0fc54708ebe6e47e2e9d`

⚠️ **重要**: 这是测试网专用钱包，不要用于主网！

---

## 💰 方法 1: 使用 MetaMask 获取测试币（推荐）

### 步骤 1: 导入私钥到 MetaMask

1. 打开 MetaMask 浏览器插件
2. 点击右上角账户图标 → "导入账户"
3. 选择 "私钥" 导入方式
4. 粘贴私钥：
   ```
   0x937ed314606ba7a61b14765551211f2bfce7513bf46e0fc54708ebe6e47e2e9d
   ```
5. 点击"导入"

### 步骤 2: 添加 Arbitrum 网络（如果需要）

Hyperliquid 测试网可能基于 Arbitrum，需要添加网络：

1. MetaMask → 设置 → 网络 → 添加网络
2. 填写以下信息：
   - 网络名称: `Arbitrum Sepolia Testnet`
   - RPC URL: `https://sepolia-rollup.arbitrum.io/rpc`
   - 链 ID: `421614`
   - 货币符号: `ETH`
   - 区块浏览器: `https://sepolia.arbiscan.io`

### 步骤 3: 访问测试网并申请测试币

1. 访问: https://app.hyperliquid-testnet.xyz/
2. 点击 "Connect Wallet" 连接 MetaMask
3. 寻找 "Faucet" 或 "Get Test Tokens" 按钮
4. 申请测试币

---

## 💰 方法 2: 直接使用 API 申请（如果有）

运行以下命令尝试自动申请：

```bash
python3 scripts/request_testnet_funds.py
```

---

## 💰 方法 3: 社区水龙头

### Discord 社区

1. 加入 Hyperliquid Discord: https://discord.gg/hyperliquid
2. 找到 #testnet-faucet 频道
3. 发送你的钱包地址：
   ```
   0x58190815feafA193f25a73b0920DE41f331DAE1a
   ```
4. 等待社区管理员发放测试币

### 其他水龙头

- https://faucet.arbitrum.io/（如果测试网基于 Arbitrum）
- https://faucets.chain.link/

---

## ✅ 验证余额

获取测试币后，运行以下命令检查余额：

```bash
python3 scripts/get_testnet_funds.py
```

预期输出：
```
💵 当前余额: $1000.00  # 或其他金额
```

---

## 🚀 余额到账后重启系统

余额到账后，系统会自动检测并开始交易。你也可以手动重启：

```bash
# 停止系统
pkill -9 -f main.py

# 重启系统
screen -dmS hyperquant python3 main.py --mode paper --symbols BTC --interval 180

# 查看日志
tail -f logs/trading.log
```

---

## 📊 当前系统状态

系统正在运行，每 180 秒分析一次市场：

```
✅ 数据采集: 正常
✅ AI分析: 正常
✅ 价格跟踪: $110,947.0
⚠️ 账户余额: $0.00（等待测试币）
```

**一旦测试币到账，系统将自动开始交易！**

---

## 🆘 遇到问题？

1. **水龙头找不到**: 
   - 联系 Discord 社区
   - 在 Twitter 搜索 "Hyperliquid testnet faucet"

2. **测试币申请失败**:
   - 可能每天有限额，稍后再试
   - 尝试其他水龙头

3. **余额一直是 $0**:
   - 等待 2-5 分钟让交易确认
   - 检查交易是否成功: `python3 scripts/get_testnet_funds.py`

---

## 🔗 有用链接

- Hyperliquid 官网: https://hyperliquid.xyz/
- 测试网: https://app.hyperliquid-testnet.xyz/
- 文档: https://hyperliquid.gitbook.io/
- Discord: https://discord.gg/hyperliquid
- Twitter: https://twitter.com/HyperliquidX

