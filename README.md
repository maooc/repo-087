# 地理围栏签到服务 (GeoFence Checkin Service)

基于 FastAPI + SQLAlchemy + SQLite 的地理围栏签到后端服务，支持地点围栏、用户签到、距离校验和异常记录。

## 技术栈

- **Python**: 3.11+
- **Web Framework**: FastAPI 0.109
- **ORM**: SQLAlchemy 2.0
- **Database**: SQLite (可扩展 PostgreSQL/MySQL)
- **Data Validation**: Pydantic 2.5
- **Testing**: pytest 7.4

## 快速开始

### 1. 依赖安装

```bash
# 进入项目目录
cd fastapi-schema

# 安装依赖
pip install -r requirements.txt
```

依赖包清单：
```
fastapi==0.109.0          # Web框架
uvicorn==0.27.0            # ASGI服务器
sqlalchemy==2.0.25         # ORM
pydantic==2.5.3            # 数据验证
pydantic-settings==2.1.0   # 配置管理
pytest==7.4.4               # 测试框架
httpx==0.26.0               # HTTP客户端（测试用）
python-multipart==0.0.6    # 表单解析
```

### 2. 服务启动

#### 开发模式（自动重载）
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

#### 生产模式
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

启动后访问：
- **API 文档**: http://localhost:8000/docs
- **OpenAPI Schema**: http://localhost:8000/api/v1/openapi.json
- **健康检查**: http://localhost:8000/

### 3. 运行测试

```bash
# 运行所有测试
python -m pytest tests/ -v

# 运行特定测试文件
python -m pytest tests/test_distance.py -v
python -m pytest tests/test_checkin.py -v

# 生成覆盖率报告（需要安装 pytest-cov）
python -m pytest tests/ --cov=. --cov-report=html
```

测试覆盖范围：
- ✅ 距离计算模块（Haversine公式）
- ✅ 围栏内正常签到
- ✅ 围栏外签到（记录签到 + 生成异常）
- ✅ 重复签到（标记重复 + 生成异常）
- ✅ 围栏启用/禁用切换
- ✅ 签到历史查询
- ✅ 异常列表查询

---

## 核心 API 接口

所有接口前缀：`/api/v1`

### 用户管理

#### 1. 创建用户
```bash
curl -X POST "http://localhost:8000/api/v1/users/" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "zhangsan",
    "name": "张三"
  }'
```

**响应示例**：
```json
{
  "id": 1,
  "username": "zhangsan",
  "name": "张三",
  "created_at": "2026-04-29T10:00:00",
  "updated_at": null
}
```

#### 2. 获取用户列表
```bash
curl "http://localhost:8000/api/v1/users/?skip=0&limit=100"
```

#### 3. 获取单个用户
```bash
curl "http://localhost:8000/api/v1/users/1"
```

#### 4. 更新用户
```bash
curl -X PUT "http://localhost:8000/api/v1/users/1" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "张三（更新）"
  }'
```

#### 5. 删除用户
```bash
curl -X DELETE "http://localhost:8000/api/v1/users/1"
```

---

### 地理围栏管理

#### 1. 创建围栏
```bash
curl -X POST "http://localhost:8000/api/v1/geofences/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "北京办公室",
    "description": "北京市朝阳区望京SOHO",
    "latitude": 40.0030,
    "longitude": 116.4800,
    "radius": 500.0,
    "is_active": true,
    "fence_type": "circle"
  }'
```

**参数说明**：
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | string | 是 | 围栏名称 |
| description | string | 否 | 描述 |
| latitude | float | 是 | 中心纬度 (-90 ~ 90) |
| longitude | float | 是 | 中心经度 (-180 ~ 180) |
| radius | float | 是 | 半径（米）|
| is_active | boolean | 否 | 是否启用（默认 true）|
| fence_type | string | 否 | 围栏类型：circle/polygon（默认 circle）|

**响应示例**：
```json
{
  "id": 1,
  "name": "北京办公室",
  "description": "北京市朝阳区望京SOHO",
  "latitude": 40.0030,
  "longitude": 116.4800,
  "radius": 500.0,
  "is_active": true,
  "fence_type": "circle",
  "created_at": "2026-04-29T10:00:00",
  "updated_at": null
}
```

#### 2. 获取围栏列表
```bash
# 获取所有围栏
curl "http://localhost:8000/api/v1/geofences/"

# 仅获取启用的围栏
curl "http://localhost:8000/api/v1/geofences/?is_active=true"

# 分页获取
curl "http://localhost:8000/api/v1/geofences/?skip=0&limit=10"
```

#### 3. 获取单个围栏
```bash
curl "http://localhost:8000/api/v1/geofences/1"
```

#### 4. 更新围栏
```bash
curl -X PUT "http://localhost:8000/api/v1/geofences/1" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "北京办公室（新地址）",
    "radius": 800.0
  }'
```

#### 5. 启用/禁用围栏（切换状态）
```bash
curl -X PUT "http://localhost:8000/api/v1/geofences/1/toggle"
```

#### 6. 删除围栏
```bash
curl -X DELETE "http://localhost:8000/api/v1/geofences/1"
```

---

### 签到管理

#### 1. 用户签到
```bash
curl -X POST "http://localhost:8000/api/v1/checkin/" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "geofence_id": 1,
    "latitude": 40.0030,
    "longitude": 116.4800,
    "checkin_time": "2026-04-29T09:30:00",
    "device_id": "iPhone-15-Pro-Max"
  }'
```

**参数说明**：
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| user_id | integer | 是 | 用户ID |
| geofence_id | integer | 是 | 围栏ID |
| latitude | float | 是 | 签到纬度 |
| longitude | float | 是 | 签到经度 |
| checkin_time | datetime | 否 | 签到时间（默认当前时间）|
| device_id | string | 否 | 设备标识 |

**响应示例**（正常签到）：
```json
{
  "id": 1,
  "user_id": 1,
  "geofence_id": 1,
  "latitude": 40.0030,
  "longitude": 116.4800,
  "checkin_time": "2026-04-29T09:30:00",
  "device_id": "iPhone-15-Pro-Max",
  "distance_to_center": 0.0,
  "is_in_fence": true,
  "is_duplicate": false,
  "created_at": "2026-04-29T09:30:00"
}
```

**响应示例**（围栏外签到）：
```json
{
  "id": 2,
  "user_id": 1,
  "geofence_id": 1,
  "latitude": 40.0100,
  "longitude": 116.4900,
  "checkin_time": "2026-04-29T10:00:00",
  "device_id": "iPhone-15-Pro-Max",
  "distance_to_center": 1234.56,
  "is_in_fence": false,
  "is_duplicate": false,
  "created_at": "2026-04-29T10:00:00"
}
```

**响应示例**（重复签到）：
```json
{
  "id": 3,
  "user_id": 1,
  "geofence_id": 1,
  "latitude": 40.0030,
  "longitude": 116.4800,
  "checkin_time": "2026-04-29T11:00:00",
  "device_id": "iPhone-15-Pro-Max",
  "distance_to_center": 0.0,
  "is_in_fence": true,
  "is_duplicate": true,
  "created_at": "2026-04-29T11:00:00"
}
```

#### 2. 获取用户签到历史
```bash
# 获取最近100条记录
curl "http://localhost:8000/api/v1/checkin/history/1"

# 分页获取
curl "http://localhost:8000/api/v1/checkin/history/1?skip=0&limit=20"
```

**响应示例**：
```json
[
  {
    "id": 1,
    "user_id": 1,
    "geofence_id": 1,
    "geofence_name": "北京办公室",
    "latitude": 40.0030,
    "longitude": 116.4800,
    "checkin_time": "2026-04-29T09:30:00",
    "device_id": "iPhone-15-Pro-Max",
    "distance_to_center": 0.0,
    "is_in_fence": true,
    "is_duplicate": false,
    "has_exception": false
  },
  {
    "id": 2,
    "user_id": 1,
    "geofence_id": 1,
    "geofence_name": "北京办公室",
    "latitude": 40.0100,
    "longitude": 116.4900,
    "checkin_time": "2026-04-29T10:00:00",
    "device_id": "iPhone-15-Pro-Max",
    "distance_to_center": 1234.56,
    "is_in_fence": false,
    "is_duplicate": false,
    "has_exception": true
  }
]
```

#### 3. 获取用户异常列表
```bash
# 获取所有异常
curl "http://localhost:8000/api/v1/checkin/exceptions/1"

# 获取未解决的异常
curl "http://localhost:8000/api/v1/checkin/exceptions/1?is_resolved=0"

# 获取已解决的异常
curl "http://localhost:8000/api/v1/checkin/exceptions/1?is_resolved=1"
```

**响应示例**：
```json
[
  {
    "id": 1,
    "user_id": 1,
    "geofence_id": 1,
    "geofence_name": "北京办公室",
    "checkin_record_id": 2,
    "exception_type": "out_of_fence",
    "reason": "Checkin location is outside the geofence boundary",
    "is_resolved": 0,
    "resolved_at": null,
    "resolved_by": null,
    "created_at": "2026-04-29T10:00:00"
  },
  {
    "id": 2,
    "user_id": 1,
    "geofence_id": 1,
    "geofence_name": "北京办公室",
    "checkin_record_id": 3,
    "exception_type": "duplicate_checkin",
    "reason": "User has already checked in today for this geofence",
    "is_resolved": 0,
    "resolved_at": null,
    "resolved_by": null,
    "created_at": "2026-04-29T11:00:00"
  }
]
```

#### 4. 解决异常
```bash
curl -X PUT "http://localhost:8000/api/v1/checkin/exceptions/1/resolve?resolved_by=admin&resolution_notes=用户申请补卡，已批准"
```

---

### 批量签到导入

支持一次提交多条签到请求，并返回每条记录的详细处理结果。

#### 1. 批量签到导入
```bash
curl -X POST "http://localhost:8000/api/v1/checkin/batch/" \
  -H "Content-Type: application/json" \
  -d '{
    "batch_number": "BATCH-20260430-001",
    "items": [
      {
        "user_id": 1,
        "geofence_id": 1,
        "latitude": 40.0030,
        "longitude": 116.4800,
        "checkin_time": "2026-04-30T09:30:00",
        "device_id": "iPhone-15-Pro-Max"
      },
      {
        "user_id": 2,
        "geofence_id": 1,
        "latitude": 40.0031,
        "longitude": 116.4801,
        "checkin_time": "2026-04-30T09:31:00",
        "device_id": "Android-Samsung"
      }
    ]
  }'
```

**参数说明**：
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| batch_number | string | 否 | 批次号，用于幂等去重。同一批次号重复提交时不会重复落库 |
| items | array | 是 | 签到记录列表（至少1条）|
| items[].user_id | integer | 是 | 用户ID |
| items[].geofence_id | integer | 是 | 围栏ID |
| items[].latitude | float | 是 | 签到纬度 |
| items[].longitude | float | 是 | 签到经度 |
| items[].checkin_time | datetime | 否 | 签到时间（默认当前时间）|
| items[].device_id | string | 否 | 设备标识 |

**响应示例**（正常处理）：
```json
{
  "batch_id": 1,
  "batch_number": "BATCH-20260430-001",
  "status": "completed",
  "is_idempotent": false,
  "summary": {
    "total_count": 2,
    "success_count": 2,
    "failure_count": 0,
    "exception_count": 1
  },
  "results": [
    {
      "index": 0,
      "success": true,
      "error_reason": null,
      "record_id": 1,
      "is_in_fence": true,
      "is_duplicate": false,
      "has_exception": false,
      "user_id": 1,
      "geofence_id": 1
    },
    {
      "index": 1,
      "success": true,
      "error_reason": null,
      "record_id": 2,
      "is_in_fence": true,
      "is_duplicate": true,
      "has_exception": true,
      "user_id": 2,
      "geofence_id": 1
    }
  ]
}
```

**响应示例**（混合成功失败）：
```json
{
  "batch_id": 2,
  "batch_number": "BATCH-20260430-002",
  "status": "completed",
  "is_idempotent": false,
  "summary": {
    "total_count": 3,
    "success_count": 1,
    "failure_count": 2,
    "exception_count": 0
  },
  "results": [
    {
      "index": 0,
      "success": true,
      "error_reason": null,
      "record_id": 3,
      "is_in_fence": true,
      "is_duplicate": false,
      "has_exception": false,
      "user_id": 1,
      "geofence_id": 1
    },
    {
      "index": 1,
      "success": false,
      "error_reason": "User not found",
      "record_id": null,
      "is_in_fence": null,
      "is_duplicate": null,
      "has_exception": null,
      "user_id": 99999,
      "geofence_id": 1
    },
    {
      "index": 2,
      "success": false,
      "error_reason": "GeoFence not found",
      "record_id": null,
      "is_in_fence": null,
      "is_duplicate": null,
      "has_exception": null,
      "user_id": 1,
      "geofence_id": 99999
    }
  ]
}
```

**响应示例**（围栏外签到）：
```json
{
  "batch_id": 3,
  "batch_number": "BATCH-20260430-003",
  "status": "completed",
  "is_idempotent": false,
  "summary": {
    "total_count": 1,
    "success_count": 1,
    "failure_count": 0,
    "exception_count": 1
  },
  "results": [
    {
      "index": 0,
      "success": true,
      "error_reason": null,
      "record_id": 4,
      "is_in_fence": false,
      "is_duplicate": false,
      "has_exception": true,
      "user_id": 1,
      "geofence_id": 1
    }
  ]
}
```

**响应示例**（幂等返回 - 同一批次号重复提交）：
```json
{
  "batch_id": 1,
  "batch_number": "BATCH-20260430-001",
  "status": "completed",
  "is_idempotent": true,
  "summary": {
    "total_count": 2,
    "success_count": 2,
    "failure_count": 0,
    "exception_count": 1
  },
  "results": [...]
}
```

**响应字段说明**：
| 字段 | 类型 | 说明 |
|------|------|------|
| batch_id | integer | 批次ID |
| batch_number | string | 批次号（自动生成或用户指定）|
| status | string | 处理状态（processing/completed）|
| is_idempotent | boolean | 是否为幂等返回（true表示之前已处理过）|
| summary.total_count | integer | 总记录数 |
| summary.success_count | integer | 成功数 |
| summary.failure_count | integer | 失败数 |
| summary.exception_count | integer | 异常数（围栏外/重复签到）|
| results[].index | integer | 在请求中的索引位置 |
| results[].success | boolean | 是否处理成功 |
| results[].error_reason | string | 失败原因（如用户不存在、围栏未启用等）|
| results[].record_id | integer | 签到记录ID（成功时返回）|
| results[].is_in_fence | boolean | 是否在围栏内 |
| results[].is_duplicate | boolean | 是否重复签到 |
| results[].has_exception | boolean | 是否生成异常记录 |

#### 2. 按批次ID查询状态
```bash
curl "http://localhost:8000/api/v1/checkin/batch/1"
```

**响应示例**：
```json
{
  "batch_id": 1,
  "batch_number": "BATCH-20260430-001",
  "status": "completed",
  "summary": {
    "total_count": 2,
    "success_count": 2,
    "failure_count": 0,
    "exception_count": 1
  },
  "created_at": "2026-04-30T10:00:00",
  "completed_at": "2026-04-30T10:00:01"
}
```

#### 3. 按批次号查询状态
```bash
curl "http://localhost:8000/api/v1/checkin/batch/number/BATCH-20260430-001"
```

**响应示例**：同上

---

## 审计日志

系统支持完整的操作审计日志功能，记录所有关键操作的**操作人、操作时间、操作类型、资源信息、变更前后值**。

### 1. 操作人传递方式

在调用创建、更新、删除、解决异常等操作时，可以通过以下方式传递操作人标识：

#### 方式一：请求头 X-Operator（推荐）
```bash
curl -X POST "http://localhost:8000/api/v1/users/" \
  -H "Content-Type: application/json" \
  -H "X-Operator: admin" \
  -d '{
    "username": "testuser",
    "name": "Test User"
  }'
```

#### 方式二：查询参数 operator
```bash
curl -X PUT "http://localhost:8000/api/v1/users/1?operator=manager" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Updated Name"
  }'
```

#### 优先级与默认值
- **优先级**：查询参数 `operator` > 请求头 `X-Operator`
- **默认值**：未传递操作人时，使用默认值 `"system"`

#### 支持操作人传递的接口

| 接口 | HTTP 方法 | 说明 |
|------|-----------|------|
| `/api/v1/users/` | POST | 创建用户 |
| `/api/v1/users/{id}` | PUT | 更新用户 |
| `/api/v1/users/{id}` | DELETE | 删除用户 |
| `/api/v1/geofences/` | POST | 创建围栏 |
| `/api/v1/geofences/{id}` | PUT | 更新围栏 |
| `/api/v1/geofences/{id}/toggle` | PUT | 切换围栏状态 |
| `/api/v1/geofences/{id}` | DELETE | 删除围栏 |
| `/api/v1/checkin/` | POST | 用户签到 |
| `/api/v1/checkin/exceptions/{id}/resolve` | PUT | 解决异常 |
| `/api/v1/checkin/batch/` | POST | 批量签到 |

---

### 2. 审计日志记录的操作类型

| 操作类型 | 枚举值 | 触发场景 | 记录的变更信息 |
|----------|--------|----------|----------------|
| 创建 | `create` | 创建用户、创建围栏 | `new_value` 包含完整对象 |
| 更新 | `update` | 更新用户、更新围栏、切换围栏状态 | `old_value` + `new_value` + `changed_fields` |
| 删除 | `delete` | 删除用户、删除围栏 | `old_value` 包含被删除对象 |
| 异常解决 | `resolve_exception` | 解决签到异常 | 记录状态变更前后值 |
| 签到 | `checkin` | 用户签到 | 记录签到信息 |
| 批量签到 | `batch_checkin` | 批量签到导入 | 记录批次信息 |

---

### 3. 审计日志查询接口

所有接口前缀：`/api/v1/audit/logs`

#### 查询审计日志列表
```bash
# 获取所有审计日志（默认返回最近 100 条）
curl "http://localhost:8000/api/v1/audit/logs/"

# 分页获取
curl "http://localhost:8000/api/v1/audit/logs/?skip=0&limit=20"

# 按操作人筛选
curl "http://localhost:8000/api/v1/audit/logs/?operator=admin"

# 按操作类型筛选
curl "http://localhost:8000/api/v1/audit/logs/?action=update"

# 按资源类型筛选
curl "http://localhost:8000/api/v1/audit/logs/?resource_type=user"

# 按资源ID筛选
curl "http://localhost:8000/api/v1/audit/logs/?resource_type=user&resource_id=1"

# 按时间范围筛选
curl "http://localhost:8000/api/v1/audit/logs/?start_time=2026-04-29T00:00:00&end_time=2026-04-30T23:59:59"

# 组合条件查询
curl "http://localhost:8000/api/v1/audit/logs/?operator=admin&action=delete&resource_type=user&skip=0&limit=50"
```

**查询参数说明**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| operator | string | 否 | 操作人（模糊匹配）|
| action | string | 否 | 操作类型：`create/update/delete/resolve_exception/checkin/batch_checkin` |
| resource_type | string | 否 | 资源类型：`user/geofence/checkin_record/checkin_exception/batch_checkin` |
| resource_id | integer | 否 | 资源ID（需配合 resource_type 使用）|
| start_time | datetime | 否 | 开始时间（ISO 格式）|
| end_time | datetime | 否 | 结束时间（ISO 格式）|
| skip | integer | 否 | 跳过的记录数（默认 0）|
| limit | integer | 否 | 返回最大记录数（默认 100，最大 1000）|

**响应示例**：
```json
{
  "logs": [
    {
      "id": 1,
      "operator": "admin",
      "action": "create",
      "resource_type": "user",
      "resource_id": 1,
      "old_value": null,
      "new_value": {
        "id": 1,
        "username": "zhangsan",
        "name": "张三",
        "created_at": "2026-04-29T10:00:00",
        "updated_at": null
      },
      "changed_fields": ["id", "username", "name", "created_at", "updated_at"],
      "details": "创建用户: zhangsan",
      "created_at": "2026-04-29T10:00:00"
    },
    {
      "id": 2,
      "operator": "manager",
      "action": "update",
      "resource_type": "user",
      "resource_id": 1,
      "old_value": {
        "id": 1,
        "username": "zhangsan",
        "name": "张三",
        "created_at": "2026-04-29T10:00:00",
        "updated_at": null
      },
      "new_value": {
        "id": 1,
        "username": "zhangsan",
        "name": "张三（更新）",
        "created_at": "2026-04-29T10:00:00",
        "updated_at": "2026-04-29T11:00:00"
      },
      "changed_fields": ["name", "updated_at"],
      "details": "更新用户: zhangsan",
      "created_at": "2026-04-29T11:00:00"
    }
  ],
  "total": 2,
  "skip": 0,
  "limit": 100
}
```

---

#### 获取单个审计日志详情
```bash
curl "http://localhost:8000/api/v1/audit/logs/1"
```

---

#### 按资源查询审计历史
查询某个资源的所有操作历史，用于追踪特定记录的变更轨迹。

```bash
# 查询用户 ID=1 的所有操作历史
curl "http://localhost:8000/api/v1/audit/logs/resource/user/1"

# 查询围栏 ID=1 的所有操作历史
curl "http://localhost:8000/api/v1/audit/logs/resource/geofence/1"

# 分页获取
curl "http://localhost:8000/api/v1/audit/logs/resource/user/1?skip=0&limit=20"
```

**路径参数说明**：

| 参数 | 类型 | 说明 |
|------|------|------|
| resource_type | string | 资源类型：`user/geofence/checkin_record/checkin_exception/batch_checkin` |
| resource_id | integer | 资源ID |

**使用场景**：
- 追踪某个用户的创建、更新、删除历史
- 追踪某个围栏的配置变更历史
- 追踪某个异常记录的解决历史

---

### 4. 审计日志字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| id | integer | 日志ID（主键）|
| operator | string | 操作人标识（未传递时为 "system"）|
| action | string | 操作类型 |
| resource_type | string | 资源类型 |
| resource_id | integer | 资源ID |
| old_value | object | 变更前的值（JSON 对象），`create` 操作时为 `null` |
| new_value | object | 变更后的值（JSON 对象），`delete` 操作时为 `null` |
| changed_fields | array | 变更的字段名列表，`delete` 操作时为 `null` |
| details | string | 操作详情/备注 |
| created_at | datetime | 日志创建时间（操作执行时间）|

---

### 5. 典型使用示例

#### 示例 1：追踪用户的完整操作历史
```bash
# 1. 创建用户（传递操作人）
curl -X POST "http://localhost:8000/api/v1/users/" \
  -H "Content-Type: application/json" \
  -H "X-Operator: hr_admin" \
  -d '{"username": "lisi", "name": "李四"}'

# 2. 更新用户信息
curl -X PUT "http://localhost:8000/api/v1/users/1" \
  -H "Content-Type: application/json" \
  -H "X-Operator: hr_admin" \
  -d '{"name": "李四（新员工）"}'

# 3. 查询该用户的所有操作历史
curl "http://localhost:8000/api/v1/audit/logs/resource/user/1"
```

#### 示例 2：审计异常解决操作
```bash
# 1. 解决某个异常
curl -X PUT "http://localhost:8000/api/v1/checkin/exceptions/5/resolve?resolved_by=admin&resolution_notes=用户申请补卡，已批准" \
  -H "X-Operator: audit_supervisor"

# 2. 查询所有异常解决记录
curl "http://localhost:8000/api/v1/audit/logs/?action=resolve_exception"
```

#### 示例 3：查询特定操作人的所有操作
```bash
# 查询 admin 用户的所有删除操作
curl "http://localhost:8000/api/v1/audit/logs/?operator=admin&action=delete"
```

---

## 距离计算与围栏判定规则

### 1. 距离计算算法：Haversine 公式

#### 什么是 Haversine 公式？
Haversine 公式用于计算地球表面上两点之间的**球面距离**，适用于 GPS 坐标（经纬度）的距离计算。

#### 数学原理

**公式**：
```
a = sin²(Δφ/2) + cos(φ1) × cos(φ2) × sin²(Δλ/2)
c = 2 × atan2(√a, √(1-a))
d = R × c
```

**参数说明**：
| 符号 | 说明 | 单位 |
|------|------|------|
| φ1, φ2 | 点1和点2的纬度 | 弧度 |
| λ1, λ2 | 点1和点2的经度 | 弧度 |
| Δφ | 纬度差 (φ2 - φ1) | 弧度 |
| Δλ | 经度差 (λ2 - λ1) | 弧度 |
| R | 地球半径 | 6371.0 公里 |
| d | 两点距离 | 公里 |

#### 代码实现

文件位置：`core/distance.py`

```python
class HaversineDistanceCalculator(BaseDistanceCalculator):
    EARTH_RADIUS_KM = 6371.0  # 地球平均半径（公里）

    def calculate(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        # 1. 角度转弧度
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)

        # 2. 计算差值
        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad

        # 3. 应用 Haversine 公式
        a = math.sin(dlat / 2) ** 2 + \
            math.cos(lat1_rad) * math.cos(lat2_rad) * \
            math.sin(dlon / 2) ** 2
        
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        # 4. 计算距离（公里转米）
        distance_km = self.EARTH_RADIUS_KM * c
        distance_m = distance_km * 1000
        
        return distance_m
```

#### 计算示例

**示例 1：同一点距离**
```python
calculator = DistanceCalculator()
distance = calculator.calculate(39.9042, 116.4074, 39.9042, 116.4074)
# 结果：0.0 米
```

**示例 2：北京到上海**
```python
# 北京：39.9042°N, 116.4074°E
# 上海：31.2304°N, 121.4737°E
distance = calculator.calculate(39.9042, 116.4074, 31.2304, 121.4737)
# 结果：约 1,067,000 米（1067 公里）
```

---

### 2. 圆形围栏判定规则

#### 判定逻辑

文件位置：`core/distance.py` - `is_point_in_circle()`

```python
def is_point_in_circle(
    self, 
    point_lat: float,    # 签到点纬度
    point_lon: float,    # 签到点经度
    center_lat: float,   # 围栏中心纬度
    center_lon: float,   # 围栏中心经度
    radius: float        # 围栏半径（米）
) -> Tuple[bool, float]:  # (是否在围栏内, 实际距离)
    # 步骤1：计算签到点到围栏中心的距离
    distance = self.calculate(point_lat, point_lon, center_lat, center_lon)
    
    # 步骤2：比较距离与半径
    is_inside = distance <= radius
    
    return is_inside, distance
```

#### 判定流程图

```
┌─────────────────────────────────────────────────────────────┐
│                    围栏内/外判定流程                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  输入：                                                       │
│    • 签到点坐标：(lat_p, lon_p)                              │
│    • 围栏中心：(lat_c, lon_c)                                │
│    • 围栏半径：radius（米）                                   │
│                                                              │
│  步骤1：计算两点距离                                           │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  distance = Haversine(lat_p, lon_p, lat_c, lon_c)  │   │
│  │  （返回单位：米）                                      │   │
│  └─────────────────────────────────────────────────────┘   │
│                          ↓                                   │
│  步骤2：距离比较                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              distance ≤ radius ?                     │   │
│  │                  /         \                         │   │
│  │                 是          否                       │   │
│  │                /             \                       │   │
│  └─────────────────────────────────────────────────────┘   │
│          ↓                     ↓                             │
│   ┌─────────────┐      ┌─────────────┐                     │
│   │ is_inside = │      │ is_inside = │                     │
│   │    True     │      │    False    │                     │
│   │ （围栏内）  │      │ （围栏外）  │                     │
│   └─────────────┘      └─────────────┘                     │
│          ↓                     ↓                             │
│   正常签到                记录签到 +                          │
│                        生成异常记录                           │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

#### 实际判定示例

**场景：北京办公室围栏**
- 围栏中心：北纬 40.0030°，东经 116.4800°
- 围栏半径：500 米

**签到点 A（围栏内）**：
- 坐标：北纬 40.0030°，东经 116.4800°
- 距离中心：0 米
- 判定：`0 ≤ 500` → **在围栏内** ✅

**签到点 B（边界附近）**：
- 坐标：北纬 40.0050°，东经 116.4800°
- 距离中心：约 222 米（0.002 纬度差）
- 判定：`222 ≤ 500` → **在围栏内** ✅

**签到点 C（围栏外）**：
- 坐标：北纬 40.0100°，东经 116.4900°
- 距离中心：约 1234 米
- 判定：`1234 > 500` → **在围栏外** ❌

---

### 3. 距离计算精度说明

#### 影响因素

| 因素 | 影响程度 | 说明 |
|------|----------|------|
| 地球模型 | 中等 | Haversine 假设地球是完美球体，实际是椭球体 |
| 坐标精度 | 高 | GPS 坐标精度影响结果（一般手机 GPS 精度 5-10 米）|
| 海拔高度 | 低 | 忽略海拔差异（公式假设在海平面）|

#### 误差范围

- **短距离**（< 10 公里）：误差约 0.1-0.5%
- **中距离**（10-1000 公里）：误差约 0.5-1%
- **长距离**（> 1000 公里）：使用更精确的 Vincenty 公式

#### 与实际应用的对比

| 应用场景 | 推荐半径 | 说明 |
|----------|----------|------|
| 办公室签到 | 200-500 米 | 考虑 GPS 误差和建筑遮挡 |
| 工厂/园区 | 500-2000 米 | 大面积区域 |
| 城市级 | 5000-10000 米 | 城市区域覆盖 |

---

### 4. 异常类型说明

| 异常类型 | 触发条件 | 处理建议 |
|----------|----------|----------|
| `out_of_fence` | 签到点到围栏中心距离 > 围栏半径 | 核实用户位置，可能需要补卡 |
| `duplicate_checkin` | 同一用户同一天在同一围栏已有签到记录 | 检查是否重复操作，合并记录 |

---

## 数据库模型

### ER 图

```
┌─────────────┐       ┌─────────────────┐       ┌─────────────────┐
│    User     │       │  CheckinRecord  │       │    GeoFence     │
├─────────────┤       ├─────────────────┤       ├─────────────────┤
│ id (PK)     │◄──────│ user_id (FK)    │──────►│ id (PK)         │
│ username    │       │ geofence_id (FK)│       │ name            │
│ name        │       │ latitude        │       │ latitude        │
│ created_at  │       │ longitude       │       │ longitude       │
│ updated_at  │       │ checkin_time    │       │ radius          │
└─────────────┘       │ device_id       │       │ is_active       │
         │            │ distance_to_c...│       │ fence_type      │
         │            │ is_in_fence     │       │ created_at      │
         │            │ is_duplicate    │       │ updated_at      │
         │            │ checkin_date    │       └────────┬────────┘
         │            │ created_at      │                │
         │            └────────┬────────┘                │
         │                     │                          │
         │                     ▼                          │
         │            ┌─────────────────┐                │
         │            │CheckinException │                │
         │            ├─────────────────┤                │
         └───────────►│ user_id (FK)    │◄───────────────┘
                      │ geofence_id (FK)│
                      │ checkin_record_id(FK)
                      │ exception_type  │
                      │ reason          │
                      │ is_resolved     │
                      │ resolved_at     │
                      │ resolved_by     │
                      │ created_at      │
                      └─────────────────┘
```

### 表结构说明

#### users 表
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| username | VARCHAR(50) | 用户名（唯一）|
| name | VARCHAR(100) | 姓名 |
| created_at | DATETIME | 创建时间 |
| updated_at | DATETIME | 更新时间 |

#### geofences 表
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| name | VARCHAR(100) | 围栏名称 |
| description | VARCHAR(500) | 描述 |
| latitude | FLOAT | 中心纬度 |
| longitude | FLOAT | 中心经度 |
| radius | FLOAT | 半径（米）|
| is