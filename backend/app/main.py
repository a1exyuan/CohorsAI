import uuid
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

# 确保所有 model 注册到 SQLAlchemy metadata
from app.admin import models as _admin_models  # noqa: F401
from app.auth import models as _auth_models  # noqa: F401
from app.auth.router import router as auth_router
from app.chat import models as _chat_models  # noqa: F401
from app.chat.router import router as chat_router
from app.core.config import settings
from app.core.handlers import register_handlers
from app.routers import health
from app.squad import models as _squad_models  # noqa: F401
from app.squad.router import router as squad_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # AsyncPostgresSaver.from_conn_string 是 async context manager，
    # 用 AsyncExitStack 让 connection 活到 app 关闭。
    # conn_string 是 psycopg 直连字符串，剥掉 SQLAlchemy 的 +asyncpg 后缀。
    db_url = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    async with AsyncExitStack() as stack:
        checkpointer = await stack.enter_async_context(AsyncPostgresSaver.from_conn_string(db_url))
        await checkpointer.setup()
        app.state.checkpointer = checkpointer
        yield


app = FastAPI(
    title="CohorsAI API",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = f"req_{uuid.uuid4().hex[:16]}"
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response


app.add_middleware(RequestIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_handlers(app)

app.include_router(health.router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(squad_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
