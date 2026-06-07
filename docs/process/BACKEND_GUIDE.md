# 后端开发规范

> 适用于：CohorsAI 后端（FastAPI + Python 3.12 + SQLAlchemy 2.0 + asyncpg）
> 配套文档：[API_CONTRACT.md](./API_CONTRACT.md) · [TESTING_GUIDE.md](./TESTING_GUIDE.md) · [DEVELOPMENT_PROCESS.md](./DEVELOPMENT_PROCESS.md)
> **本文档在开始写任何业务代码前必须读完。规则一旦跑偏，技术债极难清理。**

---

## 0. 速查表

| 类别 | 决策 |
|---|---|
| 目录结构 | 按业务模块（`app/{auth,squad,chat,admin}/`），模块内按需拆文件 |
| 错误处理 | 自定义业务异常 + FastAPI 全局 exception handler，路由层不写 try/except |
| 日志 | structlog，JSON 输出，每条带 `request_id` / `user_id` / `event` |
| 配置 | pydantic-settings 全局单例 `settings`，从 `.env` 加载 |
| 加密字段 | SQLAlchemy `TypeDecorator` 自定义 `EncryptedStr` 列类型 |
| 审计日志 | Service 层主动调用 `audit_log()`，事件清单在 §7 |
| 数据库 | 全异步：SQLAlchemy 2.0 `AsyncSession` + asyncpg |
| 依赖注入 | 路由层 `Depends`，service 函数接受 `db: AsyncSession` 等参数 |
| Alembic | 手动 `alembic upgrade head`，不允许 drop column |

---

## 1. 目录结构

### 1.1 顶层布局

```
backend/
├── app/
│   ├── main.py              # FastAPI app 初始化、middleware、router 挂载
│   ├── core/
│   │   ├── config.py        # pydantic-settings Settings 单例
│   │   ├── crypto.py        # EncryptedStr TypeDecorator + 加解密函数
│   │   ├── exceptions.py    # 自定义业务异常基类
│   │   ├── handlers.py      # FastAPI exception handler 注册
│   │   ├── logging.py       # structlog 配置
│   │   ├── audit.py         # audit_log() 函数
│   │   └── deps.py          # 公共 Depends（get_db, get_current_user 等）
│   ├── db/
│   │   ├── base.py          # DeclarativeBase + 公共字段（id, created_at）
│   │   └── session.py       # AsyncSession factory + lifespan
│   ├── auth/
│   │   ├── router.py
│   │   ├── service.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   └── exceptions.py    # auth 专属异常（可选，小模块直接用 core/exceptions.py）
│   ├── squad/
│   │   ├── router.py
│   │   ├── schemas.py
│   │   ├── models.py
│   │   └── services/        # squad 业务复杂，拆成多个 service 文件
│   │       ├── squad_service.py
│   │       └── agent_service.py
│   ├── chat/
│   │   ├── router.py
│   │   ├── schemas.py
│   │   ├── models.py
│   │   └── service.py       # chat 逻辑（含 LangGraph 调用）
│   └── admin/
│       ├── router.py
│       ├── service.py
│       ├── models.py
│       └── schemas.py
├── alembic/
│   ├── env.py
│   └── versions/
├── tests/
│   ├── conftest.py
│   ├── unit/
│   ├── integration/
│   └── security/
└── pyproject.toml
```

### 1.2 按业务模块的理由

**为什么不用按层分（routers/services/models/...）？**

按层分在项目小时清晰，但改一个功能要跨 5 个目录修改。按业务模块分后：
- 改 squad 功能 → 只进 `app/squad/`
- 新建 chat 功能 → 建 `app/chat/`，不影响其他
- Code review 时看 diff 能立刻知道影响范围

**模块内按需拆文件：**
- 模块小 → `service.py` 一个文件多函数
- 模块大（如 chat 接 LangGraph 后逻辑复杂）→ 拆成 `services/` 子包
- 不要过度预设，等到 service.py 超过 300 行再拆

### 1.3 约定

- 每个业务模块 router 在 `app/main.py` 里统一 `include_router`
- 跨模块 import：`app.auth.models` 可以 import `User`，但 auth service 不依赖 squad service
- 循环依赖 → 提取公共部分到 `app/core/`

---

## 2. 错误处理

### 2.1 机制

**路由层不写 `try/except`，业务层抛自定义异常，全局 handler 统一捕捉转换。**

```
业务层 raise CohorsException(子类) → 全局 handler → API_CONTRACT 格式的 {error, meta}
```

**为什么这样做？**
- 路由函数保持干净，只做参数解析 + 调用 service + 返回
- HTTP 状态码和业务码的映射集中在一处，不散落在各路由里
- 业务层不需要知道 HTTP，service 函数测试时不依赖 HTTP 上下文

### 2.2 异常基类

```python
# app/core/exceptions.py
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CohorsException(Exception):
    """所有业务异常的基类。"""
    code: str                              # 业务码（见 API_CONTRACT.md 附录 A）
    message: str                           # 面向用户的中文描述
    http_status: int = 400
    details: dict[str, Any] = field(default_factory=dict)


# --- 预定义异常类（按需添加到此处） ---

class AuthError(CohorsException):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code=code, message=message, http_status=401)


class PermissionDenied(CohorsException):
    def __init__(self, message: str = "无访问权限") -> None:
        super().__init__(
            code="PERMISSION_DENIED", message=message, http_status=403
        )


class NotFound(CohorsException):
    def __init__(self, resource: str) -> None:
        super().__init__(
            code=f"NOT_FOUND_{resource.upper()}",
            message=f"{resource} 不存在",
            http_status=404,
        )


class ConflictError(CohorsException):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code=code, message=message, http_status=409)


class UpstreamError(CohorsException):
    def __init__(self, service: str) -> None:
        super().__init__(
            code=f"UPSTREAM_{service.upper()}_UNAVAILABLE",
            message=f"{service} 服务暂时不可用，请稍后重试",
            http_status=503,
        )
```

### 2.3 全局 handler

```python
# app/core/handlers.py
import uuid
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.core.exceptions import CohorsException

logger = structlog.get_logger()


def register_handlers(app: FastAPI) -> None:
    @app.exception_handler(CohorsException)
    async def cohors_exception_handler(
        request: Request, exc: CohorsException
    ) -> JSONResponse:
        request_id = request.state.request_id
        logger.warning(
            "业务异常",
            request_id=request_id,
            code=exc.code,
            http_status=exc.http_status,
        )
        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                    "requestId": request_id,
                },
                "meta": {"requestId": request_id},
            },
        )

    @app.exception_handler(ValidationError)
    async def validation_exception_handler(
        request: Request, exc: ValidationError
    ) -> JSONResponse:
        request_id = request.state.request_id
        field_errors = {
            ".".join(str(loc) for loc in e["loc"]): e["msg"]
            for e in exc.errors()
        }
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "请求参数有误",
                    "fieldErrors": field_errors,
                    "requestId": request_id,
                },
                "meta": {"requestId": request_id},
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
        logger.exception("未处理异常", request_id=request_id, exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "服务器开小差了，请稍后重试",
                    "requestId": request_id,
                },
                "meta": {"requestId": request_id},
            },
        )
```

### 2.4 使用示例

```python
# app/auth/service.py
from app.core.exceptions import AuthError, ConflictError

async def register_user(db: AsyncSession, email: str, password: str) -> User:
    existing = await db.scalar(select(User).where(User.email_encrypted == email))
    if existing:
        raise ConflictError(
            code="CONFLICT_EMAIL_EXISTS",
            message="该邮箱已注册，请直接登录",
        )
    # ...不写 try/except，直接业务逻辑
```

---

## 3. 日志规范

### 3.1 方案

**structlog + JSON 输出。每条日志包含 `request_id`（来自 middleware），不泄露加密字段明文。**

为什么用 structlog 而不是 logging？
- `structlog` 支持 context binding：`log = logger.bind(request_id="...")` 后续所有 log 自动带这个字段
- JSON 输出，Sentry / 云日志平台直接解析，不需要 regex
- 与 asyncio 兼容，不会出现日志顺序乱的问题

### 3.2 配置

```python
# app/core/logging.py
import logging
import structlog


def configure_logging(level: str = "INFO") -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper())
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
    )
```

### 3.3 Request ID middleware

```python
# app/main.py（middleware 片段）
import uuid
import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = structlog.get_logger()


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = f"req_{uuid.uuid4().hex[:16]}"
        request.state.request_id = request_id
        # 绑定到 structlog context，本次请求后续所有日志自动带 request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response
```

### 3.4 日志字段约定

| 字段 | 类型 | 说明 |
|---|---|---|
| `request_id` | string | 每次请求唯一，由 middleware 绑定 |
| `user_id` | string / null | 登录后绑定 |
| `event` | string | 日志事件名，动词名词格式，如 `user.registered` |
| `squad_id` | string | 涉及智囊团时绑定 |
| `error` | string | 异常类型（不是完整 traceback） |

**安全约定：**
- ❌ 不在日志里记录任何加密字段的明文（邮箱、消息内容等）
- ❌ 不在日志里记录 token / session / api_key
- ✅ 记录 `user_id`（UUID，不含 PII）+ `event` 描述

```python
# 正确
logger.info("用户登录成功", user_id=str(user.id), event="auth.login")

# 错误：泄露明文
logger.info("用户登录", email="user@example.com")
```

---

## 4. 配置管理

### 4.1 Settings 定义

```python
# app/core/config.py
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # 数据库
    database_url: str = Field(description="AsyncPG DSN，如 postgresql+asyncpg://...")

    # 加密
    encryption_key: str = Field(description="Fernet 32 字节 base64 编码密钥")

    # 鉴权
    session_secret_key: str = Field(description="Cookie 签名密钥")
    session_max_age_seconds: int = 604800  # 7 天

    # 模型网关
    model_gateway_base_url: str = Field(description="OpenAI 协议网关地址")
    model_gateway_api_key: str = Field(description="网关 API Key")

    # 第三方服务
    tavily_api_key: str = Field(default="", description="Tavily 搜索 Key，留空则禁用搜索")
    aliyun_content_check_access_key: str = Field(default="")
    aliyun_content_check_secret_key: str = Field(default="")

    # 观测
    langsmith_api_key: str = Field(default="")
    sentry_dsn: str = Field(default="")

    # 应用
    debug: bool = False
    log_level: str = "INFO"


# 全局单例——所有地方 `from app.core.config import settings` 即可
settings = Settings()
```

### 4.2 使用方式

```python
# 直接引用单例（推荐）
from app.core.config import settings

url = settings.model_gateway_base_url
```

### 4.3 测试中覆盖

```python
# tests/conftest.py（片段）
from unittest.mock import patch

@pytest.fixture
def override_settings():
    with patch("app.core.config.settings") as mock_settings:
        mock_settings.encryption_key = "test_key_32_bytes_base64_encoded=="
        yield mock_settings
```

### 4.4 .env 文件规范

`.env` 放在 `backend/` 根目录，已被 `.gitignore` 忽略。`.env.example` **必须**提交，列出所有 key 名（值留空或留示例）：

```bash
# backend/.env.example
DATABASE_URL=postgresql+asyncpg://cohors:password@localhost/cohors_dev
ENCRYPTION_KEY=
SESSION_SECRET_KEY=
MODEL_GATEWAY_BASE_URL=
MODEL_GATEWAY_API_KEY=
TAVILY_API_KEY=
ALIYUN_CONTENT_CHECK_ACCESS_KEY=
ALIYUN_CONTENT_CHECK_SECRET_KEY=
LANGSMITH_API_KEY=
SENTRY_DSN=
DEBUG=false
LOG_LEVEL=INFO
```

---

## 5. 数据库

### 5.1 Session 工厂

```python
# app/db/session.py
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

engine = create_async_engine(
    settings.database_url,
    pool_size=10,
    max_overflow=20,
    echo=settings.debug,
)

AsyncSessionFactory = async_sessionmaker(
    engine,
    expire_on_commit=False,  # 避免 commit 后访问属性再次触发查询
    autoflush=False,
)


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

### 5.2 公共字段基类

```python
# app/db/base.py
import uuid
from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    """所有业务表继承，自动维护 created_at / updated_at。"""

    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )


class UUIDMixin:
    """UUID v4 主键。"""

    id: Mapped[str] = mapped_column(
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
```

### 5.3 Depends 注入

```python
# app/core/deps.py
from collections.abc import AsyncGenerator
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionFactory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

### 5.4 事务边界约定

**一个 HTTP 请求 = 一个事务。**

- 路由层通过 `Depends(get_db)` 拿到 session，commit/rollback 由 `get_db` 管理
- Service 函数接受 `db: AsyncSession` 参数，**不主动 commit**，由调用方管理边界
- LangGraph 内部的 DB 操作另起单独 session（LangGraph checkpointer 有自己的连接池）

```python
# app/auth/router.py
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.deps import get_db
from app.auth import service
from app.auth.schemas import RegisterRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
async def register(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    user = await service.register_user(db, body.email, body.password, body.nickname)
    return UserResponse.model_validate(user)
```

---

## 6. 加密字段

### 6.1 EncryptedStr TypeDecorator

```python
# app/core/crypto.py
from cryptography.fernet import Fernet
from sqlalchemy import String
from sqlalchemy.engine.interfaces import Dialect
from sqlalchemy.types import TypeDecorator

from app.core.config import settings


def _get_fernet() -> Fernet:
    return Fernet(settings.encryption_key.encode())


class EncryptedStr(TypeDecorator[str]):
    """字符串加密列类型。写入时加密，读取时解密。业务层完全透明。"""

    impl = String
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return _get_fernet().encrypt(value.encode()).decode()

    def process_result_value(self, value: str | None, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return _get_fernet().decrypt(value.encode()).decode()
```

### 6.2 在 Model 中使用

```python
# app/auth/models.py
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, TimestampMixin, UUIDMixin
from app.core.crypto import EncryptedStr


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    email_encrypted: Mapped[str] = mapped_column(EncryptedStr, nullable=False)
    nickname: Mapped[str] = mapped_column(nullable=False)
    password_hash: Mapped[str] = mapped_column(nullable=False)
    tier: Mapped[str] = mapped_column(default="free", nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    deleted_at: Mapped[str | None] = mapped_column(default=None)
```

### 6.3 约定

- 加密字段列名统一加 `_encrypted` 后缀（Alembic migration 和 DBA 一眼能看出）
- 查询时用 `where(User.email_encrypted == email)`——EncryptedStr 的 `process_bind_param` 会自动加密查询参数
- 后台 API 响应：加密字段在 Pydantic schema 里用 `exclude=True` 或返回脱敏后的格式
- 测试中断言加密字段时，直接对比业务值（ORM 自动解密）；SQL 层断言要确认 DB 存的不是明文

### 6.4 密钥管理

- 主密钥放 `.env`（`ENCRYPTION_KEY`），不进 git
- 生成方式：`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
- 密钥轮换：V1 不做，V1.x 接 secrets manager（阿里云 KMS）

---

## 7. 审计日志

### 7.1 audit_log 函数

```python
# app/core/audit.py
from datetime import datetime, timezone
from typing import Any
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger()


async def audit_log(
    db: AsyncSession,
    *,
    user_id: str,
    event_kind: str,
    payload: dict[str, Any] | None = None,
) -> None:
    """
    记录审计事件到 audit_logs 表。
    payload 中不能包含任何明文 PII（邮箱、消息内容等）。
    """
    from app.core.audit_models import AuditLog  # 避免循环 import

    entry = AuditLog(
        user_id=user_id,
        event_kind=event_kind,
        payload=payload or {},
        occurred_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    # 不 commit，由调用方的事务管理（get_db）统一提交
    logger.info("audit", user_id=user_id, event_kind=event_kind)
```

### 7.2 必须记录的事件清单

| event_kind | 触发时机 | payload 关键字段 |
|---|---|---|
| `auth.register` | 用户注册成功 | `{"tier": "free"}` |
| `auth.login` | 用户登录成功 | `{}` |
| `auth.logout` | 用户登出 | `{}` |
| `auth.password_reset` | 密码重置 | `{}` |
| `user.delete_requested` | 用户申请删除账号 | `{"delete_at": "..."}` |
| `squad.created` | 创建智囊团 | `{"squad_id": "..."}` |
| `squad.deleted` | 删除智囊团 | `{"squad_id": "..."}` |
| `chat.message_blocked` | 消息内容审核拦截 | `{"reason": "..."}` |
| `admin.config_changed` | 管理员修改系统配置 | `{"key": "...", "old": "...", "new": "..."}` |

### 7.3 使用示例

```python
# app/auth/service.py
async def register_user(
    db: AsyncSession, email: str, password: str, nickname: str
) -> User:
    # ... 业务逻辑 ...
    db.add(user)
    await db.flush()  # 获取 user.id，但不 commit

    await audit_log(
        db,
        user_id=user.id,
        event_kind="auth.register",
        payload={"tier": user.tier},
    )
    return user
```

---

## 8. 依赖注入约定

### 8.1 路由层 Depends，service 层接受参数

```
路由函数 → Depends 拿依赖 → 作为参数传给 service
```

**为什么这样分？**
- Service 函数可以脱离 HTTP 上下文独立测试（直接传 mock session）
- Depends 只出现在路由层，不散落到 service 里

```python
# 正确：service 接受参数
async def register_user(db: AsyncSession, email: str, ...) -> User: ...

# 错误：service 内部用 Depends
async def register_user(db: AsyncSession = Depends(get_db), ...) -> User: ...  # 禁止
```

### 8.2 常用 Depends

```python
# app/core/deps.py
from fastapi import Depends, Cookie, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionFactory
from app.auth.models import User


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    # （见 §5.3）
    ...


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    session_token: str | None = Cookie(default=None, alias="cohors_session"),
) -> User:
    if not session_token:
        raise AuthError("AUTH_TOKEN_INVALID", "请先登录")
    user = await verify_session_token(db, session_token)
    if not user:
        raise AuthError("AUTH_TOKEN_EXPIRED", "登录已过期，请重新登录")
    return user


async def get_current_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_admin:
        raise PermissionDenied("仅管理员可访问")
    return current_user
```

---

## 9. Alembic 工作流

### 9.1 初始化（一次性）

```bash
cd backend
uv run alembic init alembic
```

修改 `alembic/env.py` 使用 asyncpg：

```python
# alembic/env.py（关键片段）
from app.db.base import Base
from app.core.config import settings

target_metadata = Base.metadata

def run_migrations_online() -> None:
    connectable = create_async_engine(settings.database_url)
    # ... 异步迁移配置
```

### 9.2 日常工作流

```bash
# 1. 改完 model 后，生成迁移文件
uv run alembic revision --autogenerate -m "add_users_table"

# 2. 检查生成的迁移文件（必须人工看一眼，autogenerate 有时会漏字段）
# alembic/versions/xxx_add_users_table.py

# 3. 应用到本地开发库
uv run alembic upgrade head

# 4. 部署时在目标环境执行（不自动，手动触发）
uv run alembic upgrade head
```

### 9.3 仅进不退原则

**不允许在迁移文件里 drop column / drop table。**

理由：灰度发布期间新旧版本并行，旧版本代码还在读这一列，drop 了直接 500。

**正确的字段废弃流程：**

1. 第一次迁移：把列标记为可空（`nullable=True`）、停止写入
2. 灰度完成、旧版本全部下线后
3. 第二次迁移：才允许 drop（需团队 review，单兵项目 V1 基本不会到这一步）

```python
# 迁移文件里禁止出现这些
op.drop_column("users", "old_field")   # ❌
op.drop_table("legacy_table")          # ❌

# 允许
op.add_column("users", sa.Column("new_field", sa.String(), nullable=True))   # ✅
op.alter_column("users", "field", nullable=True)                              # ✅
```

### 9.4 alembic 输出物不进 lint

`alembic/versions/*.py` 由 `script.py.mako` 模板自动生成，使用 `Union[str, ...]` 等老语法（触发 ruff UP007）；`alembic/env.py` 是 `alembic init` 的样板代码（import 排序触发 I001）。这些都是**样板代码 / 自动生成代码，不应受用户代码 lint 标准约束**。

`backend/pyproject.toml` 默认配置 `[tool.ruff].extend-exclude = ["alembic"]`：

```toml
[tool.ruff]
target-version = "py312"
line-length = 100
extend-exclude = ["alembic"]
```

**不要修改这条配置**。后续 `alembic revision --autogenerate` 出来的迁移文件即使含老语法，也不会触发 CI 失败。

如果你的 IDE 仍报 alembic 文件警告，那是 IDE 的 ruff 集成没读 `extend-exclude`，可在 IDE 设置里同步排除 `alembic/` 目录。

---

## 10. 完整集成示例：用户注册

这个示例把上面所有规则串起来：错误处理 + 日志 + 加密 + 审计 + 依赖注入。

```python
# app/auth/schemas.py
from pydantic import BaseModel, EmailStr, Field
from pydantic.alias_generators import to_camel
from app.db.base import BaseSchema


class RegisterRequest(BaseSchema):
    email: EmailStr = Field(..., description="用户邮箱", examples=["user@example.com"])
    password: str = Field(..., min_length=8, description="密码，最少 8 位")
    nickname: str = Field(..., min_length=1, max_length=20, description="昵称")


class UserResponse(BaseSchema):
    id: str
    nickname: str
    tier: str
    created_at: str

    model_config = {"from_attributes": True}
```

```python
# app/auth/service.py
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.core.audit import audit_log
from app.core.exceptions import ConflictError
from app.core.security import hash_password


async def register_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    nickname: str,
) -> User:
    # 重复邮箱检查
    existing = await db.scalar(
        select(User).where(User.email_encrypted == email)
    )
    if existing:
        raise ConflictError(
            code="CONFLICT_EMAIL_EXISTS",
            message="该邮箱已注册，请直接登录",
        )

    user = User(
        email_encrypted=email,   # EncryptedStr 自动加密
        password_hash=hash_password(password),
        nickname=nickname,
    )
    db.add(user)
    await db.flush()  # 刷入但不 commit，获取 user.id

    await audit_log(
        db,
        user_id=user.id,
        event_kind="auth.register",
        payload={"tier": user.tier},
    )

    return user
```

```python
# app/auth/router.py
import structlog
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service
from app.auth.schemas import RegisterRequest, UserResponse
from app.core.deps import get_db

logger = structlog.get_logger()
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    summary="用户注册",
    description="邮箱注册新账号，成功后自动登录（写入 session cookie）。",
    status_code=201,
    responses={409: {"description": "邮箱已注册"}},
)
async def register(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    user = await service.register_user(
        db,
        email=body.email,
        password=body.password,
        nickname=body.nickname,
    )
    logger.info("注册成功", user_id=user.id, event="auth.register")
    return UserResponse.model_validate(user)
```

观察这个示例：
- 路由函数没有 `try/except`，没有加密逻辑，没有日志细节
- Service 函数只关心业务逻辑，不知道 HTTP
- 加密、日志、审计各司其职，互不渗透

---

## 11. 反模式清单

| 反模式 | 示例 | 正确做法 |
|---|---|---|
| 路由里写 SQL | `await db.execute(select(User).where(...))` 在 router.py | 移到 service / repository 层 |
| Service 里用 Depends | `async def foo(db = Depends(get_db))` | service 接受参数，Depends 只在路由层 |
| 路由里写 try/except | 路由函数里 `try: ... except Exception: return JSONResponse(...)` | 业务层抛异常，全局 handler 捕捉 |
| 日志记录明文 PII | `logger.info("login", email=email)` | `logger.info("login", user_id=user.id)` |
| Service 主动 commit | `await db.commit()` 在 service.py 里 | 只 flush，commit 由路由层 get_db 管理 |
| 直接用 `logging.info` | `import logging; logging.info(...)` | `import structlog; logger = structlog.get_logger()` |
| 业务层返回 dict | `return {"id": user.id, "email": ...}` | 返回 ORM model 对象，路由层用 Pydantic schema 转换 |
| 迁移文件 drop column | `op.drop_column(...)` | 只能加列，不能删列（见 §9.3） |
| 硬编码 settings 值 | `GATEWAY_URL = "http://..."` 写死在代码里 | 通过 `settings.model_gateway_base_url` |
| 跨模块循环 import | `auth.service` import `chat.service` | 公共逻辑提取到 `app/core/` |

---

## 12. 边界说明（本文不写的内容）

| 内容 | 在哪里找 |
|---|---|
| API 字段命名、响应结构、错误码体系 | [API_CONTRACT.md](./API_CONTRACT.md) |
| 测试文件组织、pytest 约定、覆盖率 | [TESTING_GUIDE.md](./TESTING_GUIDE.md) |
| 分支策略、PR 流程、commit 规范 | [DEVELOPMENT_PROCESS.md](./DEVELOPMENT_PROCESS.md) |
| LangGraph agent 编排规范 | 待写（W1 接入 LangGraph 时补充） |
| 部署 / 环境配置 | 待写（RELEASE_GUIDE.md，W6 前写） |
| 前端开发规范 | 待写（FRONTEND_GUIDE.md，W2 前写） |
