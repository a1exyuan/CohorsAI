# 数据库初始化 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 backend/ 下实现 6 张业务表的 SQLAlchemy models、Alembic 迁移、EncryptedStr 加密列、LangGraph checkpoint 接入，并通过单元测试和集成测试验证。

**Architecture:** 按 BACKEND_GUIDE 的模块化目录结构，在 `app/core/` 放配置/加密/基类，`app/db/` 放 session 工厂和 base，各业务模块（auth/squad/chat）各自定义 models.py。Alembic 管理业务表迁移，LangGraph checkpoint 表由 `AsyncPostgresSaver.setup()` 自建。

**Tech Stack:** SQLAlchemy 2.0 (async) + asyncpg + Alembic + cryptography (Fernet) + pydantic-settings + langgraph-checkpoint-postgres

---

## File Structure

```
backend/
├── app/
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py          # pydantic-settings Settings 单例
│   │   └── crypto.py          # EncryptedStr TypeDecorator
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py            # DeclarativeBase + UUIDMixin + TimestampMixin
│   │   └── session.py         # AsyncSession factory + get_db
│   ├── auth/
│   │   ├── __init__.py
│   │   └── models.py          # User model
│   ├── squad/
│   │   ├── __init__.py
│   │   └── models.py          # Squad + AgentConfig models
│   ├── chat/
│   │   ├── __init__.py
│   │   └── models.py          # Session + Message models
│   └── admin/
│       ├── __init__.py
│       └── models.py          # AuditLog model
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 001_initial_schema.py
├── alembic.ini
├── tests/
│   ├── conftest.py            # (修改) 加 DB fixture
│   └── unit/
│       ├── __init__.py
│       ├── test_crypto.py
│       └── test_models.py
└── pyproject.toml             # (修改) 加依赖
```

---

## Task 1: 添加依赖

**Files:**
- Modify: `backend/pyproject.toml`

- [ ] **Step 1: 更新 pyproject.toml 添加数据库和加密依赖**

在 `dependencies` 列表中添加：

```toml
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.32.0",
    "pydantic>=2.10.0",
    "pydantic-settings>=2.7.0",
    "httpx>=0.28.0",
    "sqlalchemy[asyncio]>=2.0.36",
    "asyncpg>=0.30.0",
    "alembic>=1.14.0",
    "cryptography>=44.0.0",
    "langgraph-checkpoint-postgres>=2.0.0",
]
```

- [ ] **Step 2: 安装依赖**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv sync`
Expected: 成功安装所有依赖，无冲突

- [ ] **Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "feat(backend): 添加数据库和加密相关依赖"
```

---

## Task 2: 配置管理 (config.py)

**Files:**
- Create: `app/core/__init__.py`
- Create: `app/core/config.py`

- [ ] **Step 1: 创建 app/core/__init__.py**

```python
```

（空文件）

- [ ] **Step 2: 创建 app/core/config.py**

```python
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    database_url: str = Field(
        default="postgresql+asyncpg://cohors:password@localhost/cohors_dev",
        description="AsyncPG DSN",
    )
    encryption_key: str = Field(
        default="",
        description="Fernet 32 字节 base64 编码密钥",
    )
    debug: bool = False
    log_level: str = "INFO"


settings = Settings()
```

- [ ] **Step 3: 验证 mypy 通过**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run mypy app/core/config.py`
Expected: Success

- [ ] **Step 4: Commit**

```bash
git add app/core/
git commit -m "feat(backend): 添加 pydantic-settings 配置管理"
```

---

## Task 3: 加密列类型 (crypto.py) + 测试

**Files:**
- Create: `app/core/crypto.py`
- Create: `tests/unit/__init__.py`
- Create: `tests/unit/test_crypto.py`

- [ ] **Step 1: 编写加密测试**

```python
# tests/unit/test_crypto.py
import pytest
from unittest.mock import patch


@pytest.fixture
def fernet_key():
    from cryptography.fernet import Fernet

    return Fernet.generate_key().decode()


@pytest.fixture
def crypto_module(fernet_key: str):
    with patch("app.core.config.settings") as mock_settings:
        mock_settings.encryption_key = fernet_key
        from app.core.crypto import EncryptedStr

        yield EncryptedStr


def test_encrypt_decrypt_roundtrip(fernet_key: str) -> None:
    with patch("app.core.config.settings") as mock_settings:
        mock_settings.encryption_key = fernet_key
        from app.core.crypto import EncryptedStr

        col_type = EncryptedStr()
        original = "user@example.com"
        encrypted = col_type.process_bind_param(original, dialect=None)  # type: ignore[arg-type]
        assert encrypted is not None
        assert encrypted != original
        decrypted = col_type.process_result_value(encrypted, dialect=None)  # type: ignore[arg-type]
        assert decrypted == original


def test_encrypt_none_returns_none(fernet_key: str) -> None:
    with patch("app.core.config.settings") as mock_settings:
        mock_settings.encryption_key = fernet_key
        from app.core.crypto import EncryptedStr

        col_type = EncryptedStr()
        assert col_type.process_bind_param(None, dialect=None) is None  # type: ignore[arg-type]
        assert col_type.process_result_value(None, dialect=None) is None  # type: ignore[arg-type]


def test_encrypted_value_is_not_plaintext(fernet_key: str) -> None:
    with patch("app.core.config.settings") as mock_settings:
        mock_settings.encryption_key = fernet_key
        from app.core.crypto import EncryptedStr

        col_type = EncryptedStr()
        original = "sensitive data"
        encrypted = col_type.process_bind_param(original, dialect=None)  # type: ignore[arg-type]
        assert original not in (encrypted or "")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run pytest tests/unit/test_crypto.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 EncryptedStr**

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

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run pytest tests/unit/test_crypto.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add app/core/crypto.py tests/unit/
git commit -m "feat(backend): 实现 EncryptedStr 加密列类型"
```

---

## Task 4: 数据库基类和 Session 工厂

**Files:**
- Create: `app/db/__init__.py`
- Create: `app/db/base.py`
- Create: `app/db/session.py`

- [ ] **Step 1: 创建 app/db/__init__.py**

```python
from app.db.base import Base
from app.db.session import engine

__all__ = ["Base", "engine"]
```

- [ ] **Step 2: 创建 app/db/base.py**

```python
import uuid
from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )


class UUIDMixin:
    id: Mapped[str] = mapped_column(
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
```

- [ ] **Step 3: 创建 app/db/session.py**

```python
from collections.abc import AsyncGenerator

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
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

- [ ] **Step 4: 验证 mypy 通过**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run mypy app/db/`
Expected: Success

- [ ] **Step 5: Commit**

```bash
git add app/db/
git commit -m "feat(backend): 添加 DB 基类和 AsyncSession 工厂"
```

---

## Task 5: User model

**Files:**
- Create: `app/auth/__init__.py`
- Create: `app/auth/models.py`

- [ ] **Step 1: 创建 app/auth/__init__.py**

```python
```

（空文件）

- [ ] **Step 2: 创建 app/auth/models.py**

```python
from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedStr
from app.db.base import Base, TimestampMixin, UUIDMixin


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    email_encrypted: Mapped[str] = mapped_column(EncryptedStr, nullable=False)
    password_hash: Mapped[str] = mapped_column(nullable=False)
    nickname: Mapped[str] = mapped_column(nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(default=None)
    tier: Mapped[str] = mapped_column(default="free", nullable=False)
    is_admin: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(default=None)
```

- [ ] **Step 3: 验证 mypy 通过**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run mypy app/auth/models.py`
Expected: Success

- [ ] **Step 4: Commit**

```bash
git add app/auth/
git commit -m "feat(backend): 添加 User model"
```

---

## Task 6: Squad + AgentConfig models

**Files:**
- Create: `app/squad/__init__.py`
- Create: `app/squad/models.py`

- [ ] **Step 1: 创建 app/squad/__init__.py**

```python
```

（空文件）

- [ ] **Step 2: 创建 app/squad/models.py**

```python
from sqlalchemy import ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class Squad(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "squads"
    __table_args__ = (
        Index("ix_squads_user_updated", "user_id", "updated_at"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(nullable=False)
    description: Mapped[str | None] = mapped_column(default=None)
    is_preset: Mapped[bool] = mapped_column(default=False, nullable=False)


class AgentConfig(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "agent_configs"
    __table_args__ = (
        Index("ix_agent_configs_squad_sort", "squad_id", "sort_order"),
    )

    squad_id: Mapped[str] = mapped_column(ForeignKey("squads.id"), nullable=False)
    role: Mapped[str] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(nullable=False)
    persona: Mapped[str] = mapped_column(nullable=False)
    model_alias: Mapped[str | None] = mapped_column(default=None)
    sort_order: Mapped[int] = mapped_column(default=0, nullable=False)
```

- [ ] **Step 3: 验证 mypy 通过**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run mypy app/squad/models.py`
Expected: Success

- [ ] **Step 4: Commit**

```bash
git add app/squad/
git commit -m "feat(backend): 添加 Squad + AgentConfig models"
```

---

## Task 7: Session + Message models

**Files:**
- Create: `app/chat/__init__.py`
- Create: `app/chat/models.py`

- [ ] **Step 1: 创建 app/chat/__init__.py**

```python
```

（空文件）

- [ ] **Step 2: 创建 app/chat/models.py**

```python
from datetime import datetime

from sqlalchemy import ForeignKey, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedStr
from app.db.base import Base, TimestampMixin, UUIDMixin


class Session(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "sessions"
    __table_args__ = (
        Index("ix_sessions_user_updated", "user_id", "updated_at"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    squad_id: Mapped[str] = mapped_column(ForeignKey("squads.id"), nullable=False)
    title: Mapped[str | None] = mapped_column(default=None)
    status: Mapped[str] = mapped_column(default="active", nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(default=None)


class Message(Base, UUIDMixin):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("session_id", "seq", name="uq_messages_session_seq"),
        Index("ix_messages_session_seq", "session_id", "seq"),
        Index("ix_messages_session_created", "session_id", "created_at"),
    )

    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"), nullable=False)
    seq: Mapped[int] = mapped_column(nullable=False)
    role: Mapped[str] = mapped_column(nullable=False)
    agent_config_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_configs.id"), default=None
    )
    content_encrypted: Mapped[str] = mapped_column(EncryptedStr, nullable=False)
    message_type: Mapped[str] = mapped_column(default="text", nullable=False)
    metadata_: Mapped[dict | None] = mapped_column(
        "metadata", JSONB, default=None
    )
    created_at: Mapped[datetime] = mapped_column(
        server_default="now()", nullable=False
    )
```

- [ ] **Step 3: 验证 mypy 通过**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run mypy app/chat/models.py`
Expected: Success

- [ ] **Step 4: Commit**

```bash
git add app/chat/
git commit -m "feat(backend): 添加 Session + Message models"
```

---

## Task 8: AuditLog model

**Files:**
- Create: `app/admin/__init__.py`
- Create: `app/admin/models.py`

- [ ] **Step 1: 创建 app/admin/__init__.py**

```python
```

（空文件）

- [ ] **Step 2: 创建 app/admin/models.py**

```python
from datetime import datetime

from sqlalchemy import ForeignKey, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class AuditLog(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_user_occurred", "user_id", "occurred_at"),
        Index("ix_audit_logs_event_occurred", "event_kind", "occurred_at"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    event_kind: Mapped[str] = mapped_column(nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSONB, default=None)
    occurred_at: Mapped[datetime] = mapped_column(nullable=False)
```

- [ ] **Step 3: 验证 mypy 通过**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run mypy app/admin/models.py`
Expected: Success

- [ ] **Step 4: Commit**

```bash
git add app/admin/
git commit -m "feat(backend): 添加 AuditLog model"
```

---

## Task 9: Alembic 初始化 + 首次迁移

**Files:**
- Create: `alembic.ini`
- Create: `alembic/env.py`
- Create: `alembic/script.py.mako`
- Create: `alembic/versions/` (directory)

- [ ] **Step 1: 初始化 Alembic**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run alembic init alembic`
Expected: 生成 alembic/ 目录和 alembic.ini

- [ ] **Step 2: 修改 alembic.ini**

将 `sqlalchemy.url` 行设置为空（从 env.py 动态读取）：

```ini
sqlalchemy.url =
```

- [ ] **Step 3: 重写 alembic/env.py 支持异步 + 排除 LangGraph 表**

```python
import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.db.base import Base

# 确保所有 model 被导入，metadata 才完整
import app.auth.models  # noqa: F401
import app.squad.models  # noqa: F401
import app.chat.models  # noqa: F401
import app.admin.models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

EXCLUDED_TABLES = {"checkpoints", "checkpoint_writes", "checkpoint_migrations", "checkpoint_blobs"}


def include_name(name: object, type_: str, parent_names: dict[str, object]) -> bool:
    if type_ == "table":
        return str(name) not in EXCLUDED_TABLES
    return True


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:  # type: ignore[no-untyped-def]
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = create_async_engine(settings.database_url)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
```

- [ ] **Step 4: 生成首次迁移（需要本地 Postgres 运行）**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run alembic revision --autogenerate -m "initial_schema"`
Expected: 生成 `alembic/versions/xxx_initial_schema.py`

- [ ] **Step 5: 检查生成的迁移文件**

人工确认包含 6 张表的 `create_table` 和所有索引，无 `drop_column` / `drop_table`。

- [ ] **Step 6: 应用迁移到本地库**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run alembic upgrade head`
Expected: 成功建表

- [ ] **Step 7: Commit**

```bash
git add alembic.ini alembic/
git commit -m "feat(backend): Alembic 初始化 + 6 张业务表迁移"
```

---

## Task 10: 集成测试 conftest 更新

**Files:**
- Modify: `tests/conftest.py`

- [ ] **Step 1: 更新 tests/conftest.py 添加 DB fixture**

```python
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base, engine
from app.db.session import AsyncSessionFactory
from app.main import app


@pytest.fixture(scope="session", autouse=True)
async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db() -> AsyncSession:
    async with AsyncSessionFactory() as session:
        async with session.begin():
            yield session
            await session.rollback()


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
```

- [ ] **Step 2: Commit**

```bash
git add tests/conftest.py
git commit -m "feat(backend): 更新 conftest 添加 DB fixture"
```

---

## Task 11: Model 单元测试

**Files:**
- Create: `tests/unit/test_models.py`

- [ ] **Step 1: 编写 model 实例化测试**

```python
# tests/unit/test_models.py
"""测试 model 定义是否正确（字段、默认值、表名）。不需要 DB 连接。"""
from datetime import datetime, timezone

from app.auth.models import User
from app.squad.models import AgentConfig, Squad
from app.chat.models import Message, Session
from app.admin.models import AuditLog


def test_user_defaults() -> None:
    user = User(
        email_encrypted="encrypted",
        password_hash="hashed",
        nickname="测试用户",
    )
    assert user.tier == "free"
    assert user.is_admin is False
    assert user.is_active is True
    assert user.deleted_at is None
    assert user.__tablename__ == "users"


def test_squad_defaults() -> None:
    squad = Squad(user_id="user-1", name="测试团")
    assert squad.is_preset is False
    assert squad.description is None
    assert squad.__tablename__ == "squads"


def test_agent_config_defaults() -> None:
    config = AgentConfig(
        squad_id="squad-1",
        role="member",
        name="分析师",
        persona="擅长数据",
    )
    assert config.model_alias is None
    assert config.sort_order == 0
    assert config.__tablename__ == "agent_configs"


def test_session_defaults() -> None:
    session = Session(user_id="user-1", squad_id="squad-1")
    assert session.status == "active"
    assert session.title is None
    assert session.deleted_at is None
    assert session.__tablename__ == "sessions"


def test_message_defaults() -> None:
    msg = Message(
        session_id="sess-1",
        seq=1,
        role="user",
        content_encrypted="encrypted",
    )
    assert msg.message_type == "text"
    assert msg.agent_config_id is None
    assert msg.metadata_ is None
    assert msg.__tablename__ == "messages"


def test_audit_log_fields() -> None:
    now = datetime.now(timezone.utc)
    log = AuditLog(
        user_id="user-1",
        event_kind="auth.register",
        payload={"tier": "free"},
        occurred_at=now,
    )
    assert log.event_kind == "auth.register"
    assert log.payload == {"tier": "free"}
    assert log.__tablename__ == "audit_logs"
```

- [ ] **Step 2: 运行测试确认通过**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run pytest tests/unit/test_models.py -v`
Expected: 6 passed

- [ ] **Step 3: Commit**

```bash
git add tests/unit/test_models.py
git commit -m "test(backend): 添加 model 字段和默认值单元测试"
```

---

## Task 12: .env.example + .gitignore 更新

**Files:**
- Create: `backend/.env.example`
- Modify: `backend/.gitignore` (如果存在) 或确认 `.env` 已被忽略

- [ ] **Step 1: 创建 .env.example**

```bash
# backend/.env.example
DATABASE_URL=postgresql+asyncpg://cohors:password@localhost/cohors_dev
ENCRYPTION_KEY=
DEBUG=false
LOG_LEVEL=INFO
```

- [ ] **Step 2: 确认 .env 在 .gitignore 中**

检查项目根目录或 backend/ 下的 .gitignore 是否已包含 `.env`。如果没有，添加。

- [ ] **Step 3: Commit**

```bash
git add backend/.env.example
git commit -m "chore(backend): 添加 .env.example"
```

---

## Task 13: 全量检查

- [ ] **Step 1: ruff 格式检查**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run ruff check app/ tests/`
Expected: 无错误

- [ ] **Step 2: ruff format 检查**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run ruff format --check app/ tests/`
Expected: 无需格式化

- [ ] **Step 3: mypy 全量检查**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run mypy app/`
Expected: Success

- [ ] **Step 4: 全量测试（unit 标记）**

Run: `cd /Users/juehu/Code/CohorsAI/backend && uv run pytest tests/unit/ -v`
Expected: 全部通过

- [ ] **Step 5: 修复任何 lint/type/test 问题后 commit**

```bash
git add -A
git commit -m "fix(backend): lint 和类型修复"
```

（仅在有修复时执行此 commit）

---

## 前置条件

- 本地需要运行 Postgres（Task 9 的迁移需要连接数据库）
- 推荐使用 Docker：`docker run -d --name cohors-pg -e POSTGRES_DB=cohors_dev -e POSTGRES_USER=cohors -e POSTGRES_PASSWORD=password -p 5432:5432 pgvector/pgvector:pg17`
- 生成 encryption key：`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`，写入 `backend/.env`

---

## 完成标准

1. `uv run alembic upgrade head` 成功建表
2. `uv run pytest tests/unit/ -v` 全绿
3. `uv run mypy app/` 无错误
4. `uv run ruff check app/ tests/` 无错误
5. 所有 6 张表在数据库中可见（`\dt` 验证）
