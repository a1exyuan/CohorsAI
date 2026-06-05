import uuid

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    summary="健康检查",
    description="返回服务运行状态，用于 CI / 负载均衡探针。",
)
async def health_check(request: Request) -> JSONResponse:
    request_id = f"req_{uuid.uuid4().hex[:16]}"
    return JSONResponse(
        content={
            "data": {"status": "ok"},
            "meta": {"requestId": request_id},
        }
    )
