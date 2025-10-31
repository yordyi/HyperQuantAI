# Hyperliquid 测试网配置指南

## 📋 目录
1. [⚠️ 常见误解](#常见误解)
2. [获取测试网私钥](#获取测试网私钥)
3. [配置环境变量](#配置环境变量)
4. [验证配置](#验证配置)
5. [获取测试网资金](#获取测试网资金)
6. [常见问题](#常见问题)

---

## ⚠️ 常见误解

### 🚨 重要：Hyperliquid 不使用 API Key/Secret！

如果你认为需要在 https://app.hyperliquid.xyz/trade 获取 API Key，那你可能对 Hyperliquid 的认证机制存在误解。

#### 错误配置示例：
```yaml
# ❌ 这是错误的！Hyperliquid 不使用这种配置
exchange:
  name: "hyperliquid"
  api_key: "${EXCHANGE_API_KEY}"
  api_secret: "${EXCHANGE_API_SECRET}"
  testnet: true
```

#### 正确配置应该是：
```yaml
# ✅ 这才是正确的！使用以太坊私钥
exchange:
  name: "hyperliquid"
  private_key: "${HYPERLIQUID_PRIVATE_KEY}"
  testnet: true
```

### 为什么会产生误解？

**1. 混淆了交易所类型**

Hyperliquid 是**去中心化交易所（DEX）**，而非传统中心化交易所（CEX）：

| 特性 | 传统CEX<br>(Binance, OKX) | Hyperliquid<br>(DEX) |
|------|--------------------------|---------------------|
| 认证方式 | API Key + Secret | 以太坊私钥 |
| 账户管理 | 在网站注册 | 自托管钱包 |
| 资金托管 | 交易所托管 | 用户控制 |

**2. 混淆了交易界面和API端点**

- `https://app.hyperliquid.xyz/trade` - **网页交易界面**（前端），用于人工交易
- `https://api.hyperliquid.xyz` - **API端点**（后端），用于程序化交易

你无法在网页界面获取 API Key，因为 Hyperliquid 根本不使用这种认证方式！

### 详细说明

如果你有上述疑问，请务必阅读：**[HYPERLIQUID_CONFIG_CORRECTION.md](./HYPERLIQUID_CONFIG_CORRECTION.md)**

该文档详细解释了：
- Hyperliquid 的认证机制
- 为什么不使用 API Key/Secret
- 如何从错误配置迁移到正确配置
- 与传统交易所的对比

---

## 🔑 获取测试网私钥

### 方法1: 使用MetaMask钱包（推荐）

#### 步骤1: 安装MetaMask
1. 访问 https://metamask.io/
2. 下载并安装MetaMask浏览器插件
3. 创建新钱包或导入现有钱包

#### 步骤2: 导出私钥
1. 打开MetaMask
2. 点击右上角账户图标
3. 选择"账户详情"（Account Details）
4. 点击"导出私钥"（Export Private Key）
5. 输入MetaMask密码确认
6. **复制显示的私钥**（格式：0x开头的64位十六进制字符串）

⚠️ **安全提示**:
- 这个私钥控制你的资产，**永远不要分享给任何人**
- 建议创建专门用于测试的新账户
- 不要在测试账户中存放真实资产

#### 步骤3: 连接到Arbitrum网络
Hyperliquid测试网基于Arbitrum，需要切换网络：

1. 打开MetaMask
2. 点击顶部网络选择器
3. 选择"Arbitrum One"
   - 如果没有，点击"添加网络" → "Arbitrum One"
4. 记录你的钱包地址（0x开头的42位字符）

---

### 方法2: 使用Python生成新钱包

如果你不想使用MetaMask，可以直接生成新的测试钱包：

```python
from eth_account import Account
import secrets

# 生成随机私钥
private_key = "0x" + secrets.token_hex(32)

# 创建账户
account = Account.from_key(private_key)

print("=" * 60)
print("新测试网钱包已生成")
print("=" * 60)
print(f"钱包地址: {account.address}")
print(f"私钥: {private_key}")
print("=" * 60)
print("⚠️  请将私钥保存到安全位置！")
print("⚠️  这个私钥控制你的测试网资产。")
print("=" * 60)
```

**运行脚本**:
```bash
cd /Users/guoshuaihao/hyperquant-ai
python3 -c "from eth_account import Account; import secrets; pk='0x'+secrets.token_hex(32); acc=Account.from_key(pk); print(f'Address: {acc.address}\nPrivate Key: {pk}')"
```

---

## ⚙️ 配置环境变量

### 方法1: 使用.env文件（推荐）

在项目根目录创建或编辑`.env`文件：

```bash
# Hyperliquid 测试网配置
HYPERLIQUID_TESTNET_PRIVATE_KEY=0x你的私钥（64位十六进制）
HYPERLIQUID_TESTNET=true

# 其他配置
HYPERLIQUID_TIMEOUT=30
HYPERLIQUID_MAX_RETRIES=3
```

**创建.env文件**:
```bash
cd /Users/guoshuaihao/hyperquant-ai

# 使用nano编辑器
nano .env

# 或使用vim
vim .env

# 或直接echo创建
echo "HYPERLIQUID_TESTNET_PRIVATE_KEY=0x你的私钥" >> .env
echo "HYPERLIQUID_TESTNET=true" >> .env
```

### 方法2: 直接设置环境变量（临时）

**macOS/Linux**:
```bash
export HYPERLIQUID_TESTNET_PRIVATE_KEY="0x你的私钥"
export HYPERLIQUID_TESTNET=true
```

**Windows (PowerShell)**:
```powershell
$env:HYPERLIQUID_TESTNET_PRIVATE_KEY="0x你的私钥"
$env:HYPERLIQUID_TESTNET="true"
```

**Windows (CMD)**:
```cmd
set HYPERLIQUID_TESTNET_PRIVATE_KEY=0x你的私钥
set HYPERLIQUID_TESTNET=true
```

### 方法3: 添加到Shell配置文件（永久）

**macOS/Linux (Bash)**:
```bash
# 编辑 ~/.bashrc 或 ~/.zshrc
echo 'export HYPERLIQUID_TESTNET_PRIVATE_KEY="0x你的私钥"' >> ~/.bashrc
echo 'export HYPERLIQUID_TESTNET=true' >> ~/.bashrc

# 重新加载配置
source ~/.bashrc
```

**macOS (Zsh)**:
```bash
echo 'export HYPERLIQUID_TESTNET_PRIVATE_KEY="0x你的私钥"' >> ~/.zshrc
echo 'export HYPERLIQUID_TESTNET=true' >> ~/.zshrc
source ~/.zshrc
```

---

## ✅ 验证配置

### 检查环境变量

```bash
# 检查是否已配置
env | grep HYPERLIQUID

# 应该看到类似输出:
# HYPERLIQUID_TESTNET_PRIVATE_KEY=0x...
# HYPERLIQUID_TESTNET=true
```

### 运行验证脚本

```python
# 验证配置
import os
from eth_account import Account

private_key = os.getenv('HYPERLIQUID_TESTNET_PRIVATE_KEY')

if not private_key:
    print("❌ 环境变量未配置")
    print("请设置 HYPERLIQUID_TESTNET_PRIVATE_KEY")
    exit(1)

if not private_key.startswith('0x'):
    print("❌ 私钥格式错误")
    print("私钥应该以 0x 开头")
    exit(1)

if len(private_key) != 66:  # 0x + 64位十六进制
    print("❌ 私钥长度错误")
    print(f"当前长度: {len(private_key)}，应该是66位（0x + 64位）")
    exit(1)

try:
    account = Account.from_key(private_key)
    print("✅ 配置验证成功！")
    print(f"钱包地址: {account.address}")
    print(f"私钥格式: 正确")
except Exception as e:
    print(f"❌ 私钥无效: {e}")
    exit(1)
```

**运行验证**:
```bash
cd /Users/guoshuaihao/hyperquant-ai
python3 scripts/verify_testnet_config.py
```

### 运行连接测试

```bash
# 运行测试网连接测试（跳过的集成测试）
pytest tests/test_testnet_connection.py::TestRealConnection -v
```

---

## 💰 获取测试网资金

### Hyperliquid测试网水龙头

1. **访问测试网界面**
   - 网址: https://app.hyperliquid-testnet.xyz/

2. **连接钱包**
   - 点击"Connect Wallet"
   - 选择MetaMask
   - 确保网络切换到Arbitrum
   - 授权连接

3. **申请测试币**
   - 在界面中找到"Faucet"或"测试币申请"
   - 输入你的钱包地址
   - 点击申请
   - 等待1-2分钟到账

4. **查看余额**
   ```python
   from core.exchange import HyperliquidClient

   config = {
       'private_key': os.getenv('HYPERLIQUID_TESTNET_PRIVATE_KEY'),
       'testnet': True
   }

   client = HyperliquidClient(config)
   account = client.get_account_state()

   print(f"账户余额: ${account.equity:.2f}")
   print(f"可用余额: ${account.available_balance:.2f}")
   ```

### 备用方法：Discord/Telegram社区

如果水龙头不可用：

1. 加入Hyperliquid Discord: https://discord.gg/hyperliquid
2. 前往#testnet-faucet频道
3. 发送你的钱包地址
4. 社区成员会帮你发送测试币

---

## 🛠️ 运行Task 7测试

配置完成后，运行测试网验证测试：

```bash
# 设置环境变量（如果未永久配置）
export HYPERLIQUID_TESTNET_PRIVATE_KEY="0x你的私钥"

# 运行Task 7测试
pytest tests/test_testnet_validation.py -v --tb=short

# 或运行之前跳过的集成测试
pytest tests/test_testnet_connection.py::TestRealConnection -v
```

---

## ❓ 常见问题

### Q1: 私钥格式是什么样的？

**A**: 私钥格式为：
```
0x + 64位十六进制字符
总长度: 66个字符
示例: 0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef
```

### Q2: 我的私钥是否安全？

**A**: 安全建议：
- ✅ 使用专门的测试账户
- ✅ 不要在测试账户中存放真实资产
- ✅ 使用.env文件（已添加到.gitignore）
- ✅ 永远不要提交私钥到Git
- ❌ 不要分享私钥给任何人
- ❌ 不要在公共代码中硬编码私钥

### Q3: 如何确认私钥是否正确？

**A**: 运行验证脚本：
```bash
python3 -c "
import os
from eth_account import Account

pk = os.getenv('HYPERLIQUID_TESTNET_PRIVATE_KEY')
if pk:
    acc = Account.from_key(pk)
    print(f'✅ 私钥正确')
    print(f'地址: {acc.address}')
else:
    print('❌ 环境变量未设置')
"
```

### Q4: 测试网和主网有什么区别？

**A**:
| 特性 | 测试网 | 主网 |
|------|--------|------|
| 资金 | 测试币（无价值） | 真实资金 |
| 风险 | 无风险 | 有风险 |
| 用途 | 开发测试 | 真实交易 |
| URL | app.hyperliquid-testnet.xyz | app.hyperliquid.xyz |
| 配置 | `testnet: True` | `testnet: False` |

### Q5: 如何从测试网切换到主网？

**A**:
1. 修改配置:
   ```python
   config = {
       'private_key': os.getenv('HYPERLIQUID_MAINNET_PRIVATE_KEY'),
       'testnet': False  # 切换到主网
   }
   ```

2. 或修改.env:
   ```bash
   HYPERLIQUID_MAINNET_PRIVATE_KEY=0x你的主网私钥
   HYPERLIQUID_TESTNET=false
   ```

⚠️ **警告**: 主网使用真实资金，务必充分测试后再切换！

### Q6: 私钥在哪里存储？

**A**: 私钥存储建议：
1. **.env文件**（开发环境）
   ```bash
   # 项目根目录/.env
   HYPERLIQUID_TESTNET_PRIVATE_KEY=0x...
   ```

2. **环境变量**（生产环境）
   ```bash
   # 服务器环境变量
   export HYPERLIQUID_TESTNET_PRIVATE_KEY="0x..."
   ```

3. **密钥管理服务**（企业级）
   - AWS Secrets Manager
   - HashiCorp Vault
   - Azure Key Vault

### Q7: 测试网资金用完了怎么办？

**A**: 重新申请：
1. 访问水龙头网站
2. 或加入Discord社区请求
3. 或创建新的测试账户

---

## 🔒 安全检查清单

在配置私钥前，请确认：

- [ ] 我使用的是专门的测试账户
- [ ] 我已将.env添加到.gitignore
- [ ] 我没有在代码中硬编码私钥
- [ ] 我没有将私钥分享给任何人
- [ ] 我在测试账户中没有真实资产
- [ ] 我已经备份了私钥（离线存储）
- [ ] 我理解测试网资金没有真实价值

---

## 📚 相关文档

- [Hyperliquid Usage Guide](./docs/hyperliquid_usage.md)
- [TDD Phase 2 Summary](./TDD_PHASE2_SUMMARY.md)
- [Quick Start Guide](./QUICK_START.md)
- [Security Checklist](./SECURITY_CHECKLIST.md)

---

## 💬 需要帮助？

如果遇到问题：

1. **检查日志**: `logs/trading.log`
2. **运行诊断**: `python3 scripts/diagnose_config.py`
3. **查看文档**: [Hyperliquid官方文档](https://hyperliquid.gitbook.io/)
4. **社区支持**: [Discord](https://discord.gg/hyperliquid)

---

**配置完成后，你就可以运行Task 7的测试网验证测试了！** 🚀
