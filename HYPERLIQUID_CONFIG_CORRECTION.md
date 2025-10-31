# Hyperliquid 配置纠正指南

## ⚠️ 重要提示

**Hyperliquid 不使用传统的 API Key/Secret 认证方式！**

如果你看到以下错误配置，说明你对 Hyperliquid 的认证机制存在误解：

```yaml
# ❌ 错误配置
exchange:
  name: "hyperliquid"
  api_key: "${EXCHANGE_API_KEY}"      # Hyperliquid 没有这个
  api_secret: "${EXCHANGE_API_SECRET}" # Hyperliquid 没有这个
  testnet: true
```

---

## 🔍 为什么会产生这个误解？

### 1. **混淆了交易所类型**

Hyperliquid 是**去中心化永续合约交易所（DEX）**，而非传统中心化交易所（CEX）。

| 特性 | 中心化交易所<br>(Binance, OKX, Bybit) | 去中心化交易所<br>(Hyperliquid) |
|------|--------------------------------------|--------------------------------|
| **认证方式** | API Key + API Secret | 以太坊私钥 + EIP-712 签名 |
| **账户管理** | 需要在网站注册 | 自托管（使用钱包地址） |
| **资金托管** | 交易所托管 | 用户自己控制 |
| **API配置页面** | 有专门的API管理页面 | 无需注册，无API管理页面 |

### 2. **混淆了交易界面和API端点**

- **https://app.hyperliquid.xyz/trade** 是**网页交易界面**（前端），用于人工交易
- **https://api.hyperliquid.xyz** 是**API端点**（后端），用于程序化交易

你无法在 `app.hyperliquid.xyz/trade` 获取 API Key，因为 Hyperliquid 根本不使用这种认证方式。

---

## ✅ 正确配置方式

### 配置格式

```yaml
# ✅ 正确配置
exchange:
  name: "hyperliquid"
  private_key: "${HYPERLIQUID_PRIVATE_KEY}"  # 以太坊私钥
  testnet: true
```

### 环境变量

```bash
# .env 文件
HYPERLIQUID_PRIVATE_KEY=0x你的64位十六进制私钥
HYPERLIQUID_TESTNET=true
```

或

```bash
# 命令行设置
export HYPERLIQUID_PRIVATE_KEY="0x你的64位十六进制私钥"
export HYPERLIQUID_TESTNET=true
```

---

## 🔑 如何获取私钥？

Hyperliquid 使用以太坊私钥，而非 API Key。有两种方式：

### 方法1: 从 MetaMask 导出（推荐）

1. 打开 MetaMask 浏览器插件
2. 点击右上角账户图标
3. 选择"账户详情"（Account Details）
4. 点击"导出私钥"（Export Private Key）
5. 输入密码确认
6. 复制显示的私钥（格式：0x + 64位十六进制）

⚠️ **安全提示**：
- 建议使用专门的测试账户
- 不要在测试账户中存放真实资产
- 永远不要分享私钥给任何人

### 方法2: 生成新的测试钱包

```bash
cd /Users/guoshuaihao/hyperquant-ai
python3 scripts/generate_testnet_wallet.py
```

这会生成一个新的以太坊钱包，输出：
- 钱包地址（0x开头的42位字符）
- 私钥（0x开头的66位字符）

---

## 📋 完整迁移步骤

### 步骤1: 获取私钥

选择上述任一方式获取以太坊私钥。

### 步骤2: 更新配置文件

**编辑 `config/config.yaml`**:

```yaml
# 找到这部分
exchange:
  name: "hyperliquid"
  api_key: "${EXCHANGE_API_KEY}"      # ← 删除这行
  api_secret: "${EXCHANGE_API_SECRET}" # ← 删除这行

# 替换为
exchange:
  name: "hyperliquid"
  private_key: "${HYPERLIQUID_PRIVATE_KEY}"  # ← 添加这行
  testnet: true
```

### 步骤3: 更新环境变量

**删除旧的环境变量**（如果有）:
```bash
unset EXCHANGE_API_KEY
unset EXCHANGE_API_SECRET
```

**设置新的环境变量**:
```bash
export HYPERLIQUID_PRIVATE_KEY="0x你的私钥"
export HYPERLIQUID_TESTNET=true
```

或添加到 `.env` 文件：
```bash
echo "HYPERLIQUID_PRIVATE_KEY=0x你的私钥" >> .env
echo "HYPERLIQUID_TESTNET=true" >> .env
```

### 步骤4: 验证配置

```bash
# 运行验证脚本
python3 scripts/verify_testnet_config.py

# 应该看到：
# ✅ HYPERLIQUID_PRIVATE_KEY 已设置
# ✅ 私钥格式正确
# ✅ 钱包地址: 0x...
```

### 步骤5: 获取测试网资金

1. 访问 https://app.hyperliquid-testnet.xyz/
2. 连接 MetaMask 钱包
3. 申请测试币（Faucet）

### 步骤6: 测试连接

```bash
# 运行集成测试
pytest tests/test_testnet_connection.py::TestRealConnection -v

# 或运行示例脚本
python3 scripts/test_hyperliquid.py
```

---

## 🔄 与传统交易所的对比

### Binance/OKX/Bybit 配置（传统CEX）

```yaml
exchange:
  name: "binance"
  api_key: "YOUR_API_KEY"       # 从交易所网站获取
  api_secret: "YOUR_API_SECRET" # 从交易所网站获取
  testnet: true
```

**获取方式**：
1. 登录交易所网站
2. 进入 API 管理页面
3. 创建 API Key
4. 复制 Key 和 Secret

### Hyperliquid 配置（去中心化DEX）

```yaml
exchange:
  name: "hyperliquid"
  private_key: "${HYPERLIQUID_PRIVATE_KEY}"  # 从钱包导出或生成
  testnet: true
```

**获取方式**：
1. 从 MetaMask 导出私钥
2. 或生成新的以太坊钱包
3. 无需在网站注册

---

## ❓ 常见问题

### Q1: 为什么 Hyperliquid 不用 API Key？

**A**: Hyperliquid 是去中心化交易所（DEX），采用非托管架构。用户使用以太坊私钥控制资产，通过 EIP-712 签名验证身份。这种方式：
- 更安全（无需信任交易所）
- 无需注册
- 资金自己控制

### Q2: 我在 app.hyperliquid.xyz 能找到 API Key 吗？

**A**: 不能。那是**网页交易界面**，用于人工交易。Hyperliquid 不提供 API Key/Secret，因为它使用完全不同的认证机制（以太坊私钥）。

### Q3: 私钥会不会不安全？

**A**: 只要正确保管私钥，安全性很高：
- ✅ 使用专门的测试账户
- ✅ 不要在测试账户存放真实资产
- ✅ 使用 `.env` 文件（已在 .gitignore 中）
- ✅ 永远不要分享私钥
- ✅ 永远不要在代码中硬编码私钥

### Q4: 我可以用其他DEX的私钥吗？

**A**: 可以！任何以太坊私钥都可用于 Hyperliquid。你可以：
- 使用 MetaMask 钱包的私钥
- 使用 Ledger/Trezor 硬件钱包
- 生成全新的测试钱包

### Q5: 测试网和主网用不同的私钥吗？

**A**: 私钥是通用的，但建议：
- 测试网：使用专门的测试账户
- 主网：使用独立的生产账户
- 通过 `testnet: true/false` 切换环境

### Q6: 配置错了会怎样？

**A**: 如果使用 `api_key`/`api_secret` 配置 Hyperliquid，程序会报错：
```python
ValueError: 未提供私钥
# 或
KeyError: 'private_key'
```

因为 `HyperliquidClient` 只接受 `private_key` 参数。

---

## 📚 相关文档

- **[TESTNET_SETUP_GUIDE.md](./TESTNET_SETUP_GUIDE.md)** - 详细的测试网配置指南
- **[docs/hyperliquid_usage.md](./docs/hyperliquid_usage.md)** - Hyperliquid 使用说明
- **[config/config.example.yaml](./config/config.example.yaml)** - 配置文件示例

---

## 🛠️ 快速修复命令

如果你遇到配置问题，执行以下命令快速修复：

```bash
# 1. 生成新的测试钱包
python3 scripts/generate_testnet_wallet.py

# 2. 设置环境变量（替换为上一步输出的私钥）
export HYPERLIQUID_PRIVATE_KEY="0x你的私钥"

# 3. 验证配置
python3 scripts/verify_testnet_config.py

# 4. 更新 config.yaml（如果需要）
# 手动编辑或使用 sed 命令（macOS/Linux）:
sed -i.bak 's/api_key:/private_key:/' config/config.yaml
sed -i.bak '/api_secret:/d' config/config.yaml
```

---

## ✅ 总结

| 项目 | 错误理解 | 正确理解 |
|------|---------|---------|
| **认证方式** | API Key + Secret | 以太坊私钥 |
| **配置参数** | `api_key`, `api_secret` | `private_key` |
| **获取位置** | 交易所网站 API 页面 | MetaMask 或生成新钱包 |
| **环境变量** | `EXCHANGE_API_KEY` | `HYPERLIQUID_PRIVATE_KEY` |
| **私钥格式** | N/A | `0x` + 64位十六进制（共66字符） |
| **注册需求** | 需要在交易所注册 | 无需注册，自托管 |

**关键要点**：
1. Hyperliquid 是 DEX（去中心化交易所），不是 CEX（中心化交易所）
2. 使用以太坊私钥认证，不使用 API Key/Secret
3. 无法在 app.hyperliquid.xyz 获取 API Key（因为不存在）
4. 配置格式：`private_key: "${HYPERLIQUID_PRIVATE_KEY}"`

---

**现在你应该清楚如何正确配置 Hyperliquid 了！** 🚀

如有其他问题，请查看 `TESTNET_SETUP_GUIDE.md` 或运行 `python3 scripts/verify_testnet_config.py` 进行诊断。
