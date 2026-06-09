from typing import Any

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service
from app.auth.models import User
from app.auth.schemas import LoginRequest, RegisterRequest, UserOut
from app.core.config import settings
from app.core.deps import get_current_user, get_db
from app.core.responses import success_response

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="cohors_session",
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
        max_age=settings.session_max_age_seconds,
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key="cohors_session",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


@router.post(
    "/register",
    summary="用户注册",
    description="邮箱注册新账号，成功后自动登录（写入 session cookie）。",
    status_code=201,
    responses={409: {"description": "邮箱已注册"}},
)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user, token = await service.register_user(
        db, email=body.email, password=body.password, nickname=body.nickname
    )
    _set_session_cookie(response, token)
    return success_response(request, {"user": UserOut.from_user(user).model_dump(by_alias=True)})


@router.post(
    "/login",
    summary="用户登录",
    description="邮箱密码登录，成功后写入 session cookie。",
    responses={401: {"description": "邮箱或密码不正确"}},
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user, token = await service.login_user(db, email=body.email, password=body.password)
    _set_session_cookie(response, token)
    return success_response(request, {"user": UserOut.from_user(user).model_dump(by_alias=True)})


@router.post(
    "/logout",
    summary="用户登出",
    description="清除 session cookie，服务端删除 session 记录。",
    responses={401: {"description": "未登录"}},
)
async def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cohors_session: str | None = Cookie(default=None),
) -> dict[str, Any]:
    if cohors_session:
        await service.logout_user(db, user=current_user, token=cohors_session)
    _clear_session_cookie(response)
    return success_response(request, None)
