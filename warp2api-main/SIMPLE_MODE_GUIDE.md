# 简单顺序模式使用指南

## 📌 模式说明

已取消并发模式，改为**简单顺序模式**：
- 从 `D:\work\windsurf\warp_accounts.txt` 顺序读取账号
- 每次使用一个账号，用完标记为已使用
- 遇到429/401错误自动切换到下一个未使用的账号

## 🔄 工作流程

```
1. 启动时加载所有账号
2. 收到请求 → 使用当前账号
3. 遇到429错误 → 标记当前账号已使用 → 切换下一个
4. 遇到401错误 → 尝试Firebase刷新 → 失败则切换下一个
5. 所有账号用完 → 需要手动重置或添加新账号
```

## ⚙️ 配置

在 `.env` 文件中：

```env
# 使用简单顺序模式
USE_SIMPLE_MODE=true
ACCOUNT_FILE=D:\work\windsurf\warp_accounts.txt

# 禁用并发
ENABLE_CONCURRENT=false
ENABLE_PARALLEL=false
MAX_PARALLEL=1
```

## 📂 账号文件格式

文件路径：`D:\work\windsurf\warp_accounts.txt`

```
=====================
账号序号：#1
邮箱：xxx@example.com
RefreshToken：AMf-vBy...
Authorization：Bearer eyJhbGc...
时间：2025-01-06 12:00:00
=====================
账号序号：#2
邮箱：yyy@example.com
RefreshToken：AMf-vBz...
Authorization：Bearer eyJhbGc...
时间：2025-01-06 12:00:00
```

## 🚀 使用命令

### 1. 启动服务
```bash
cd d:\work\warp_2api\warp2api-main
py start.py
```

### 2. 检查账号状态
```bash
py check_simple_status.py
```
输出示例：
```
📊 账号统计:
   总数: 50
   已使用: 10
   剩余可用: 40
```

### 3. 重置账号标记
当所有账号都被标记为已使用时：
```bash
py reset_simple_accounts.py
```

### 4. 测试错误处理
```bash
py test_error_recovery.py
```

## 🔧 错误处理

| 错误码 | 处理方式 | 说明 |
|--------|---------|------|
| 401 | Firebase刷新 → 切换账号 | JWT过期 |
| 429 | 立即切换账号 | 配额用尽 |
| 其他 | 重试最多5次 | 网络等问题 |

## 📊 状态监控

运行 `check_simple_status.py` 查看：
- 总账号数
- 已使用数量
- 剩余可用数量
- 每个账号的JWT状态

## ⚠️ 注意事项

1. **账号消耗**：每个账号用完就标记，不会重复使用
2. **手动重置**：需要运行 `reset_simple_accounts.py` 重新使用
3. **账号补充**：及时添加新账号到文件
4. **JWT刷新**：401错误会尝试Firebase刷新，成功可继续使用

## 💡 优势

- ✅ 简单直接，无并发复杂性
- ✅ 账号使用清晰可控
- ✅ 错误处理更稳定
- ✅ 资源消耗更低

## 🆚 对比

| 特性 | 并发模式 | 简单模式 |
|-----|---------|---------|
| 速度 | 快(5个并发) | 正常 |
| 账号消耗 | 5倍 | 1倍 |
| 复杂度 | 高 | 低 |
| 稳定性 | 一般 | 高 |
| 适用场景 | 高并发需求 | 一般使用 |

## 📝 日志

关键日志信息：
- `📌 使用账号 #1: xxx@example.com` - 切换账号
- `⚠️ 429错误 (额度用尽)` - 配额用尽
- `⚠️ 401错误 (JWT过期)` - JWT过期
- `✅ Firebase刷新成功` - 刷新成功
- `❌ 没有可用账号了` - 账号耗尽

## 🔍 故障排查

1. **所有账号都用完了**
   ```bash
   py reset_simple_accounts.py
   ```

2. **账号文件找不到**
   - 检查路径：`D:\work\windsurf\warp_accounts.txt`
   - 确认文件存在

3. **JWT一直过期**
   - 检查代理设置：`USE_PROXY=true`
   - 确认Firebase刷新可用

4. **需要添加新账号**
   - 直接编辑 `warp_accounts.txt`
   - 按照格式添加到文件末尾
