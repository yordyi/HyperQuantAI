# Skill Integration Plan - HyperQuant AI
# Skill集成计划

**Date**: 2025-10-31
**Version**: 1.0.0
**Skill Package**: hyperliquid-trading.skill

---

## 📦 Skill 概述

### 来源
- **文件**: `/Users/guoshuaihao/Downloads/hyperliquid-trading.skill`
- **类型**: 专业Hyperliquid交易管理系统
- **包含模块**: 3个核心Python模块 + 3个参考文档

### 核心模块

1. **hyperliquid_client.py** (378行)
   - 异步Hyperliquid API客户端
   - 账户/订单/市场数据/WebSocket支持
   - 使用aiohttp和websockets

2. **position_manager.py** (537行)
   - 高级仓位管理策略
   - 试仓/分批加仓/分批止盈/追踪止损
   - 后台持续监控

3. **risk_manager.py** (501行)
   - 全面风险管理系统
   - ATR自适应止损/风险评分/紧急保护
   - 7项开仓前检查

---

## 🔍 功能对比分析

### 1. Exchange Client 对比

| 功能 | 现有 (core/exchange.py) | Skill | 集成策略 |
|------|------------------------|-------|----------|
| **HTTP请求** | ✅ 同步(requests) | ✅ 异步(aiohttp) | 保持同步 |
| **WebSocket** | ❌ 无 | ✅ 异步WebSocket | ➕ 添加同步WebSocket |
| **订单管理** | ✅ 基础 | ✅ 完整+批量操作 | ➕ 增强批量功能 |
| **数据结构** | ✅ 基础 | ✅ dataclass | 🔄 优化数据结构 |
| **错误处理** | ✅ 完整 | ✅ 完整 | 保持现有 |

**结论**: 保持同步模式,增强订单管理和WebSocket支持

---

### 2. Position Manager 对比

| 功能 | 现有 (core/position_manager.py) | Skill | 集成策略 |
|------|--------------------------------|-------|----------|
| **基础开平仓** | ✅ 完整 | ✅ 完整 | 保持现有 |
| **止损止盈** | ✅ 固定SL/TP | ✅ 固定+追踪SL | ➕ 添加追踪止损 |
| **试仓策略** | ❌ 无 | ✅ 完整实现 | ➕ 添加试仓功能 |
| **分批加仓** | ❌ 无 | ✅ 金字塔策略 | ➕ 添加分批功能 |
| **分批止盈** | ❌ 无 | ✅ 阶梯止盈 | ➕ 添加阶梯止盈 |
| **后台监控** | ⚠️ 主循环检查 | ✅ 独立监控任务 | 🔄 改进监控机制 |

**结论**: 保留现有基础功能,添加所有高级策略

---

### 3. Risk Manager 对比

| 功能 | 现有 (core/risk_manager.py) | Skill | 集成策略 |
|------|----------------------------|-------|----------|
| **开仓检查** | ✅ 10项静态检查 | ✅ 7项动态检查 | 🔄 合并为12项检查 |
| **风险指标** | ✅ 基础指标 | ✅ 完整指标+评分 | ➕ 添加风险评分 |
| **ATR止损** | ❌ 无 | ✅ 自适应ATR | ➕ 添加ATR止损 |
| **连续亏损** | ✅ 限制3次 | ✅ 限制+冷却 | 🔄 增强冷却机制 |
| **紧急保护** | ❌ 无 | ✅ 一键平仓 | ➕ 添加紧急平仓 |
| **保证金监控** | ⚠️ 基础 | ✅ 多级警报 | ➕ 增强监控 |

**结论**: 合并检查项,添加ATR止损和风险评分系统

---

## 🎯 集成策略: 方案B (保持同步,吸收功能)

### 选择理由

1. **稳定性优先**
   - 现有系统已完成全面测试(150+测试用例,85%覆盖率)
   - 大规模异步改造会导致测试失效
   - 用户要求"完善功能"而非"重写系统"

2. **风险可控**
   - 保持同步架构,逐模块增强
   - 可以单独测试每个新功能
   - 出问题可快速回滚

3. **实施可行**
   - Skill的核心逻辑与异步无关,可改为同步
   - 主要改动是去除async/await关键字
   - 性能影响可接受(交易频率不高)

### 不采用全异步改造的原因

1. **工作量巨大**
   - 需改造main.py和所有模块
   - 数据库操作需要改为异步(aiosqlite)
   - 日志/配置/所有依赖都需异步化

2. **风险太高**
   - 现有150+测试用例全部失效
   - 需要重新设计和测试
   - 可能引入新bug

3. **收益有限**
   - 我们的交易频率较低(60-300秒检查一次)
   - 异步优势主要在高并发场景
   - 同步版本性能完全够用

---

## 📋 详细集成计划

### Phase 1: 增强 core/exchange.py

#### 1.1 添加WebSocket支持 (同步版本)

```python
import websocket  # 使用 websocket-client 库

class HyperliquidClient:
    def subscribe_ticker(self, symbol: str, callback):
        """同步WebSocket订阅"""
        ws = websocket.WebSocketApp(
            self.ws_url,
            on_message=lambda ws, msg: callback(json.loads(msg))
        )
        # 在单独线程中运行
        import threading
        thread = threading.Thread(target=ws.run_forever)
        thread.daemon = True
        thread.start()
```

#### 1.2 增强订单管理

- ✅ 已有: place_order, cancel_order
- ➕ 添加: cancel_all_orders, get_open_orders
- ➕ 添加: 批量下单支持

#### 1.3 完善数据结构

- 使用dataclass优化Position和Order结构
- 添加更多便捷属性(如pnl_percentage)

**预计时间**: 2-3小时
**测试用例**: 10-15个新测试

---

### Phase 2: 增强 core/position_manager.py

#### 2.1 添加试仓策略

```python
def open_test_position(
    self,
    symbol: str,
    side: str,
    test_percentage: Decimal = Decimal("3"),
    test_duration: timedelta = timedelta(minutes=10),
    profit_threshold: Decimal = Decimal("2")
) -> dict:
    """
    试仓策略:
    1. 用3%资金开仓
    2. 10分钟内观察
    3. 盈利>2%则继续加仓,否则平仓
    """
```

#### 2.2 添加分批加仓

```python
def setup_scale_in(
    self,
    symbol: str,
    base_price: Decimal,
    levels: List[Tuple[Decimal, Decimal]]
):
    """
    分批加仓:
    回撤2%加仓30%, 回撤4%加仓30%, ...
    """
```

#### 2.3 添加分批止盈

```python
def setup_take_profit_levels(
    self,
    symbol: str,
    levels: List[Tuple[Decimal, Decimal]]
):
    """
    阶梯止盈:
    涨5%平仓25%, 涨10%平仓30%, ...
    """
```

#### 2.4 添加追踪止损

```python
def set_trailing_stop(
    self,
    symbol: str,
    trailing_distance: Decimal = Decimal("3"),
    activation_gain: Decimal = Decimal("5")
):
    """
    追踪止损:
    盈利达到5%后激活,追踪距离3%
    """
```

#### 2.5 改进监控机制

- 当前: 在主循环中检查
- 改进: 添加专用监控线程
- 好处: 不阻塞主流程,响应更及时

**预计时间**: 4-5小时
**测试用例**: 20-25个新测试

---

### Phase 3: 增强 core/risk_manager.py

#### 3.1 添加ATR自适应止损

```python
def calculate_adaptive_stop_loss(
    self,
    symbol: str,
    entry_price: Decimal,
    side: str,
    atr_multiplier: Decimal = Decimal("2")
) -> Decimal:
    """
    基于ATR计算止损:
    1. 获取14周期ATR
    2. 止损距离 = ATR × 2
    3. 根据市场波动自适应调整
    """
```

#### 3.2 添加风险评分系统

```python
def calculate_risk_score(self) -> Decimal:
    """
    综合风险评分 (0-100):
    - 保证金使用率: 0-30分
    - 杠杆倍数: 0-25分
    - 最大仓位: 0-20分
    - 连续亏损: 0-25分
    """
```

#### 3.3 添加紧急保护

```python
def emergency_close_all(self, reason: str = "手动触发"):
    """
    紧急平仓:
    1. 立即平掉所有持仓
    2. 暂停交易
    3. 记录原因
    """
```

#### 3.4 增强开仓检查

**现有10项检查**:
1. 账户余额充足
2. 仓位数量限制
3. 单仓位大小限制
4. 最大杠杆限制
5. 日内交易次数限制
6. 日内最大亏损限制
7. 最大回撤限制
8. 止损价格合理
9. 止盈价格合理
10. 连续亏损限制

**Skill的7项检查**:
1. 交易暂停状态
2. 冷却期检查
3. 日内亏损限制
4. 单笔风险限制
5. 总杠杆限制
6. 单币种仓位限制
7. 保证金使用率

**合并后12项检查**:
1. 交易暂停状态 (新)
2. 冷却期检查 (新)
3. 账户余额充足 (原有)
4. 单笔风险限制 (新,替代原止损检查)
5. 日内最大亏损 (合并)
6. 仓位数量限制 (原有)
7. 单币种仓位限制 (合并)
8. 总杠杆限制 (合并)
9. 保证金使用率 (新)
10. 日内交易次数 (原有)
11. 连续亏损限制 (合并+增强)
12. 风险评分检查 (新)

**预计时间**: 3-4小时
**测试用例**: 15-20个新测试

---

### Phase 4: 添加配置支持

#### 4.1 扩展config.yaml

```yaml
# 新增高级策略配置
advanced_strategies:
  # 试仓配置
  test_position:
    enabled: true
    test_percentage: 3        # 试仓资金比例%
    test_duration: 10         # 试仓时间(分钟)
    profit_threshold: 2       # 盈利阈值%

  # 分批加仓配置
  scale_in:
    enabled: true
    levels:
      - percentage: 30        # 加仓比例%
        pullback: 2          # 回撤触发%
      - percentage: 30
        pullback: 4
      - percentage: 20
        pullback: 6
      - percentage: 20
        pullback: 8

  # 分批止盈配置
  take_profit:
    enabled: true
    levels:
      - percentage: 25        # 平仓比例%
        gain: 5              # 涨幅触发%
      - percentage: 30
        gain: 10
      - percentage: 25
        gain: 15
      - percentage: 20
        gain: 20

  # 追踪止损配置
  trailing_stop:
    enabled: true
    trailing_distance: 3      # 追踪距离%
    activation_gain: 5        # 激活涨幅%

# 增强风险配置
risk:
  # 原有配置保持
  max_position_size: 0.1
  max_leverage: 5
  # ... 其他原有配置

  # 新增ATR止损
  use_adaptive_stops: true
  atr_multiplier: 2
  atr_period: 14

  # 新增保证金监控
  margin_usage_warning: 70
  margin_usage_critical: 85

  # 增强连续亏损保护
  cooldown_after_losses_minutes: 60
```

**预计时间**: 1小时
**测试用例**: 5个配置测试

---

### Phase 5: 更新测试

#### 5.1 新增测试文件

```
tests/
├── test_exchange.py (现有,需更新)
├── test_position_manager.py (现有,需更新)
├── test_risk_manager.py (现有,需更新)
└── test_advanced_strategies.py (新增)
```

#### 5.2 测试覆盖目标

- Exchange增强: +15个测试
- Position Manager增强: +25个测试
- Risk Manager增强: +20个测试
- 配置测试: +5个测试
- **总计新增**: ~65个测试用例

**目标覆盖率**: 保持≥85%

**预计时间**: 3-4小时

---

### Phase 6: 更新文档

#### 6.1 README.md
- 添加高级策略说明
- 更新功能列表
- 添加配置示例

#### 6.2 QUICK_START.md
- 添加高级策略使用示例
- 更新故障排除

#### 6.3 新增文档
- **docs/advanced_strategies.md**: 高级策略详细说明
- **docs/risk_management.md**: 风险管理系统文档
- **docs/atr_stop_loss.md**: ATR止损使用指南

#### 6.4 更新检查文档
- CODE_REVIEW.md: 重新审查新代码
- RELEASE_CHECKLIST.md: 更新功能清单
- PROJECT_REPORT.md: 更新项目报告

**预计时间**: 2-3小时

---

## ⏱️ 时间估算

| 阶段 | 任务 | 预计时间 |
|------|------|----------|
| Phase 1 | 增强 Exchange | 2-3小时 |
| Phase 2 | 增强 Position Manager | 4-5小时 |
| Phase 3 | 增强 Risk Manager | 3-4小时 |
| Phase 4 | 配置扩展 | 1小时 |
| Phase 5 | 测试更新 | 3-4小时 |
| Phase 6 | 文档更新 | 2-3小时 |
| **总计** | | **15-20小时** |

---

## ✅ 验收标准

### 功能验收

1. **试仓策略**
   - ✅ 可以设置试仓参数
   - ✅ 自动评估试仓结果
   - ✅ 根据结果决定是否继续

2. **分批加仓**
   - ✅ 可以设置多个加仓级别
   - ✅ 价格回撤时自动触发
   - ✅ 正确计算加仓数量

3. **分批止盈**
   - ✅ 可以设置多个止盈级别
   - ✅ 价格上涨时自动触发
   - ✅ 正确计算平仓数量

4. **追踪止损**
   - ✅ 盈利达到阈值后激活
   - ✅ 跟随最高价移动
   - ✅ 回撤触发平仓

5. **ATR自适应止损**
   - ✅ 正确计算ATR
   - ✅ 根据波动率调整止损距离
   - ✅ 高波动时放宽,低波动时收紧

6. **风险评分**
   - ✅ 综合4个维度计算评分
   - ✅ 评分范围0-100
   - ✅ 高风险时拒绝开仓

7. **紧急保护**
   - ✅ 一键平掉所有持仓
   - ✅ 自动暂停交易
   - ✅ 记录触发原因

### 质量验收

1. **测试覆盖率**: ≥85%
2. **所有测试通过**: 100%
3. **代码质量**: PEP8规范,完整类型注解
4. **文档完整**: 所有新功能有文档
5. **配置正确**: 示例配置可用

---

## 🚨 风险和缓解

### 风险1: 同步改造可能遗漏异步特性

**缓解措施**:
- 仔细review skill代码,理解每个功能的核心逻辑
- 确保功能完整性,不因去除async而丢失功能
- 对比测试异步版和同步版的行为一致性

### 风险2: 新功能可能与现有代码冲突

**缓解措施**:
- 保持向后兼容,不修改现有接口
- 新功能通过配置开关控制
- 充分测试集成后的完整流程

### 风险3: 测试覆盖率可能下降

**缓解措施**:
- 为每个新功能编写测试
- 运行覆盖率报告,确保≥85%
- 优先测试核心逻辑和边界情况

---

## 📊 成功指标

### 技术指标

- ✅ 新增3大高级策略(试仓/分批/追踪)
- ✅ 新增ATR自适应止损
- ✅ 新增风险评分系统
- ✅ 测试覆盖率≥85%
- ✅ 所有测试通过

### 功能指标

- ✅ 试仓策略可用且准确
- ✅ 分批加仓/止盈自动触发
- ✅ 追踪止损正确跟随价格
- ✅ ATR止损根据波动率自适应
- ✅ 风险评分准确反映风险水平

### 文档指标

- ✅ 所有新功能有文档
- ✅ 配置示例完整
- ✅ 使用指南清晰
- ✅ API文档更新

---

## 🎯 下一步行动

1. ✅ **创建此文档** (已完成)
2. ⏳ **开始Phase 1**: 增强core/exchange.py
3. ⏳ **开始Phase 2**: 增强core/position_manager.py
4. ⏳ **开始Phase 3**: 增强core/risk_manager.py
5. ⏳ **Phase 4-6**: 配置/测试/文档

**预计完成时间**: 2-3个工作日 (全职) 或 1周 (兼职)

---

**文档创建**: 2025-10-31
**计划版本**: v1.0.0
**状态**: ✅ Ready to Execute
