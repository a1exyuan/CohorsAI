from dataclasses import dataclass, field
from typing import Any


@dataclass
class CohorsException(Exception):
    code: str
    message: str
    http_status: int = 400
    details: dict[str, Any] = field(default_factory=dict)


class AuthError(CohorsException):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code=code, message=message, http_status=401)


class PermissionDenied(CohorsException):
    def __init__(self, message: str = "无访问权限") -> None:
        super().__init__(code="PERMISSION_DENIED", message=message, http_status=403)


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
