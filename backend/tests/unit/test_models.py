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
