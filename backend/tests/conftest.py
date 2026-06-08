"""测试 fixture。

强约束：测试期间必须用独立的 cohors_test 库，不能碰 cohors_dev。
通过环境变量 TEST_DATABASE_URL 显式配置；conftest 在 import app 模块前
覆盖 settings.database_url，确保 module-level engine 指向测试库。

CI 在 ci.yml 通过 services.postgres + DATABASE_URL env 走 GitHub
runner 上的独立容器，本地通过 .env / .env.test 走 RDS 上的 cohors_test。
"""

import os
from pathlib import Path

import pytest

# 在 import 任何 app 模块前覆盖 DATABASE_URL：
# - 优先用 TEST_DATABASE_URL（CI / 本地都能注入）
# - 否则从 .env 读 DATABASE_URL，把 cohors_dev 改成 cohors_test 写回 env（开发期 fallback）
_test_url = os.environ.get("TEST_DATABASE_URL")
if not _test_url:
    _dev_url = os.environ.get("DATABASE_URL", "")
    if not _dev_url:
        # 从 .env 文件直接读
        env_file = Path(__file__).resolve().parent.parent / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                if line.startswith("DATABASE_URL="):
                    _dev_url = line.split("=", 1)[1].strip()
                    break
    if "/cohors_dev" in _dev_url:
        _test_url = _dev_url.replace("/cohors_dev", "/cohors_test")
if _test_url:
    os.environ["DATABASE_URL"] = _test_url

# 之后才能 import app
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

import app.admin.models  # noqa: E402, F401
import app.auth.models  # noqa: E402, F401
import app.chat.models  # noqa: E402, F401
import app.squad.models  # noqa: E402, F401
from app.db import Base, engine  # noqa: E402
from app.db.session import AsyncSessionFactory  # noqa: E402
from app.main import app  # noqa: E402

# 防御：测试结束 drop_all 是清表操作，必须确保连的不是开发库
_engine_url = str(engine.url)
assert "cohors_test" in _engine_url or "localhost" in _engine_url, (
    f"测试 engine 指向了非测试库（{_engine_url}），拒绝跑测试避免清空开发数据。"
    "请设置 TEST_DATABASE_URL 或确保 .env 的 DATABASE_URL 里库名包含 cohors_dev "
    "（会自动替换为 cohors_test）。"
)


@pytest.fixture(scope="session", autouse=True)
async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db() -> AsyncSession:
    async with AsyncSessionFactory() as session, session.begin():
        yield session
        await session.rollback()


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
