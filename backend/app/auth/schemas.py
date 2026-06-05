from pydantic import BaseModel, ConfigDict, EmailStr, Field
from pydantic.alias_generators import to_camel


class BaseSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )


class RegisterRequest(BaseSchema):
    email: EmailStr = Field(..., description="用户邮箱", examples=["user@example.com"])
    password: str = Field(..., min_length=8, max_length=128, description="密码，最少 8 位")
    nickname: str = Field(..., min_length=1, max_length=20, description="昵称")


class LoginRequest(BaseSchema):
    email: EmailStr = Field(..., description="用户邮箱")
    password: str = Field(..., description="密码")


class UserOut(BaseSchema):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )

    id: str
    nickname: str
    avatar_url: str | None = None
    tier: str
    created_at: str

    @classmethod
    def from_user(cls, user: object) -> "UserOut":
        from app.auth.models import User

        assert isinstance(user, User)
        return cls(
            id=user.id,
            nickname=user.nickname,
            avatar_url=user.avatar_url,
            tier=user.tier,
            created_at=user.created_at.isoformat() if user.created_at else "",
        )
