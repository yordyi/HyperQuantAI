# 🔐 环境变量配置指南

**HyperQuant AI 使用环境变量管理敏感信息（API Keys）**

---

## 📋 所需环境变量

### 必须设置

根据使用的交易所和 AI 引擎，需要设置不同的环境变量：

#### DeepSeek AI（必须）

```bash
export DEEPSEEK_API_KEY="your_deepseek_api_key"
```

**获取方式**:
- 访问: https://platform.deepseek.com/
- 注册并创建 API Key

#### Binance（如果使用 Binance）

```bash
export BINANCE_API_KEY="your_binance_api_key"
export BINANCE_API_SECRET="your_binance_secret"
```

**获取方式**:
- 测试网: https://testnet.binancefuture.com/
- 主网: https://www.binance.com/

#### Hyperliquid（如果使用 Hyperliquid）

```bash
export HYPERLIQUID_PRIVATE_KEY="0x..."
```

**获取方式**:
- 使用 MetaMask 或其他钱包导出私钥

---

## 🚀 快速设置

### 方法 1: 使用交互式脚本（最简单）

```bash
./setup_env.sh
```

脚本会引导你:
1. 输入所有需要的 API Keys
2. 自动生成 `.env` 文件
3. 自动添加到 shell 配置文件
4. 运行测试验证

### 方法 2: 手动设置（临时）

在当前终端会话中设置（关闭终端后失效）:

```bash
# DeepSeek AI
export DEEPSEEK_API_KEY="sk-xxx"

# Binance
export BINANCE_API_KEY="xxx"
export BINANCE_API_SECRET="xxx"

# Hyperliquid
export HYPERLIQUID_PRIVATE_KEY="0x..."
```

### 方法 3: 永久设置

#### 对于 Bash/Zsh 用户

编辑 `~/.bashrc` 或 `~/.zshrc`:

```bash
# 添加到文件末尾
echo 'export DEEPSEEK_API_KEY="sk-xxx"' >> ~/.bashrc
echo 'export BINANCE_API_KEY="xxx"' >> ~/.bashrc
echo 'export BINANCE_API_SECRET="xxx"' >> ~/.bashrc

# 重新加载配置
source ~/.bashrc
```

#### 对于 macOS 用户

如果使用默认 shell (zsh):

```bash
echo 'export DEEPSEEK_API_KEY="sk-xxx"' >> ~/.zshrc
echo 'export BINANCE_API_KEY="xxx"' >> ~/.zshrc
echo 'export BINANCE_API_SECRET="xxx"' >> ~/.zshrc

source ~/.zshrc
```

### 方法 4: 使用 .env 文件（推荐）

创建 `.env` 文件:

```bash
cat > .env << 'EOF'
# DeepSeek AI API Key
DEEPSEEK_API_KEY=sk-xxx

# Binance API Keys（测试网或主网）
BINANCE_API_KEY=xxx
BINANCE_API_SECRET=xxx

# Hyperliquid Private Key
HYPERLIQUID_PRIVATE_KEY=0x...
EOF
```

然后加载:

```bash
# 每次启动前运行
source .env

# 或使用 export
set -a
source .env
set +a
```

**重要**: 确保 `.env` 在 `.gitignore` 中：

```bash
echo ".env" >> .gitignore
```

---

## 🔍 验证环境变量

### 检查是否已设置

```bash
# 检查所有 API Keys
env | grep -E "DEEPSEEK|BINANCE|HYPERLIQUID"
```

### 使用验证脚本

```bash
python3 verify_env.py
```

预期输出:
```
✅ DEEPSEEK_API_KEY: 已设置 (sk-a74a...)
✅ BINANCE_API_KEY: 已设置 (QxrZT...)
✅ BINANCE_API_SECRET: 已设置 (sFONm...)
```

---

## 📖 配置文件中的使用

### 环境变量语法

配置文件 (`config.yaml`) 支持以下格式:

#### 1. 必须存在的环境变量

```yaml
api_key: "${DEEPSEEK_API_KEY}"
```

如果环境变量未设置，系统会报错并退出。

#### 2. 带默认值的环境变量

```yaml
api_key: "${DEEPSEEK_API_KEY:sk-default-key}"
```

如果环境变量未设置，使用默认值。

#### 3. 直接值（不推荐）

```yaml
api_key: "sk-hardcoded-key"
```

不建议在配置文件中硬编码敏感信息。

---

## 🔒 安全最佳实践

### ✅ 应该做

1. **使用环境变量** 而不是硬编码
2. **使用 .env 文件** 并加入 `.gitignore`
3. **定期轮换** API Keys
4. **限制 API 权限** 只启用必要的权限
5. **使用测试网** 先验证策略

### ❌ 不应该做

1. ❌ 将 API Keys 提交到 Git
2. ❌ 在代码中硬编码密钥
3. ❌ 分享你的 `.env` 文件
4. ❌ 在公共场合展示密钥
5. ❌ 使用同一个 API Key 在多个地方

---

## 🐛 故障排查

### 问题 1: 环境变量未设置错误

**错误**:
```
❌ 环境变量错误: 环境变量 DEEPSEEK_API_KEY 未设置且没有默认值。
```

**解决**:
```bash
export DEEPSEEK_API_KEY="your_key_here"
```

### 问题 2: 环境变量不生效

**原因**: 可能在不同的 shell 会话中

**解决**:
```bash
# 检查当前 shell
echo $SHELL

# 确保在正确的配置文件中设置
# Bash: ~/.bashrc
# Zsh: ~/.zshrc

# 重新加载
source ~/.bashrc  # 或 ~/.zshrc
```

### 问题 3: .env 文件不生效

**解决**:
```bash
# 正确加载方式
set -a
source .env
set +a

# 验证
echo $DEEPSEEK_API_KEY
```

### 问题 4: 配置文件中的环境变量没有被替换

**原因**: 可能使用了旧版本代码

**解决**:
1. 确保使用最新的 `main.py`
2. `load_config` 函数应包含环境变量替换逻辑

---

## 📚 相关命令

### 查看所有环境变量

```bash
env
printenv
```

### 查看特定环境变量

```bash
echo $DEEPSEEK_API_KEY
echo $BINANCE_API_KEY
```

### 取消设置环境变量

```bash
unset DEEPSEEK_API_KEY
unset BINANCE_API_KEY
```

### 临时设置（仅当前命令）

```bash
DEEPSEEK_API_KEY="sk-xxx" python3 main.py
```

---

## 🎯 推荐工作流

**开发环境**:

1. 创建 `.env` 文件（加入 .gitignore）
2. 使用 `source .env` 加载
3. 运行系统

**生产环境**:

1. 在服务器上永久设置环境变量
2. 添加到 shell 配置文件
3. 使用系统环境变量管理工具（如 systemd, Docker secrets）

**多环境管理**:

```bash
# 开发环境
source .env.development

# 生产环境
source .env.production

# 测试环境
source .env.test
```

---

## 📞 获取帮助

**遇到问题?**

1. 运行验证脚本: `python3 verify_env.py`
2. 检查日志: 启动时会显示加载的配置
3. 查看示例: `./setup_env.sh --help`

---

*环境变量配置指南 v1.0*
*HyperQuant AI v2.1*
