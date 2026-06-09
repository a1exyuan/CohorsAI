from typing import Any

from fastapi import APIRouter, Request

from app.core.responses import success_response

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    summary="健康检查",
    description="返回服务运行状态，用于 CI / 负载均衡探针。",
)
async def health_check(request: Request) -> dict[str, Any]:
    return success_response(request, {"status": "ok"})
