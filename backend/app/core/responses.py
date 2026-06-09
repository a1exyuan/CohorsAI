"""统一成功响应包装（API_CONTRACT §3.1 / §3.3）。

错误响应在 app/core/handlers.py 已统一处理，本 helper 只覆盖成功响应。
"""

from typing import Any

from fastapi import Request


def success_response(request: Request, data: Any, **extra_meta: Any) -> dict[str, Any]:
    """包装成 {data, meta} 格式，自动注入 meta.requestId。

    extra_meta 用于在列表接口附加 total 等字段（API_CONTRACT §3.3）。
    """
    request_id = getattr(request.state, "request_id", "")
    meta: dict[str, Any] = {"requestId": request_id}
    meta.update(extra_meta)
    return {"data": data, "meta": meta}
