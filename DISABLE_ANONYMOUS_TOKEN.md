# 禁用匿名Token的方法

## 方法1：通过环境变量禁用账号池服务

在 `.env` 文件中添加：
```env
USE_POOL_SERVICE=false
```

## 方法2：修改代码，使用Refresh Token刷新

修改以下文件，将匿名token申请改为使用您的refresh token：

### 1. `warp2protobuf/warp/api_client.py` 第108-118行

**原代码：**
```python
logger.warning("WARP API 返回 429 (配额用尽)。尝试申请匿名token并重试一次…")
try:
    new_jwt = await acquire_anonymous_access_token()
except Exception:
    new_jwt = None
```

**改为：**
```python
logger.warning("WARP API 返回 429 (配额用尽)。尝试使用refresh token刷新JWT…")
try:
    from ..core.auth import refresh_jwt_token
    token_data = await refresh_jwt_token()
    new_jwt = token_data.get("access_token") if token_data else None
except Exception as e:
    logger.error(f"刷新JWT失败: {e}")
    new_jwt = None
```

### 2. `warp2protobuf/api/protobuf_routes.py` 第519-523行

**原代码：**
```python
logger.warning("Warp API 返回 429 (额度用尽, SSE 代理)。尝试获取新token并重试一次…")
try:
    new_jwt = await acquire_pool_or_anonymous_token()
except Exception:
    new_jwt = None
```

**改为：**
```python
logger.warning("Warp API 返回 429 (额度用尽, SSE 代理)。尝试使用refresh token刷新JWT…")
try:
    from ..core.auth import refresh_jwt_token
    token_data = await refresh_jwt_token()
    new_jwt = token_data.get("access_token") if token_data else None
except Exception as e:
    logger.error(f"刷新JWT失败: {e}")
    new_jwt = None
```

## 方法3：设置环境变量控制行为

在 `.env` 文件中添加：
```env
# 禁用账号池服务
USE_POOL_SERVICE=false

# 禁用匿名token（需要代码支持）
DISABLE_ANONYMOUS_TOKEN=true

# 确保有您的refresh token
WARP_REFRESH_TOKEN=您的refresh_token
```

## 注意事项

1. 确保您的 `WARP_REFRESH_TOKEN` 已经正确配置
2. Refresh Token的有效期比JWT Token长，可以多次使用
3. 如果refresh也失效了，需要重新登录获取新的token
