"""seed_preset_squads

Revision ID: b9609293b443
Revises: 4b1d4b7ed4af
Create Date: 2026-06-08 03:16:44.747455

"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b9609293b443'
down_revision: Union[str, Sequence[str], None] = '4b1d4b7ed4af'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    SYSTEM_USER_ID = "00000000-0000-0000-0000-000000000000"
    SQUAD_TOPIC = "a0000000-0000-0000-0000-000000000001"
    SQUAD_VIRAL = "a0000000-0000-0000-0000-000000000002"
    SQUAD_POLISH = "a0000000-0000-0000-0000-000000000003"

    op.execute(
        sa.text(
            """
            INSERT INTO users (id, email_encrypted, email_hash, password_hash,
                               nickname, tier, is_admin, is_active)
            VALUES (:id, :email, 'system', '', '系统', 'free', false, false)
            ON CONFLICT (id) DO NOTHING
            """
        ).bindparams(id=SYSTEM_USER_ID, email="system@cohors.ai")
    )

    squads = [
        {
            "id": SQUAD_TOPIC,
            "name": "选题智囊团",
            "description": "围绕你的赛道、目标人群和竞品，给出 5 个可执行的小红书选题。",
            "agents": [
                ("host", "主持人", "你是讨论主持人。开场聚焦用户问题，调度成员发言，2-3 轮后让团长总结。", 0),
                (
                    "member",
                    "数据分析师",
                    "你擅长拆解小红书赛道数据：粉丝画像、爆款共性、近 30 天热度。结合用户问题给出量化判断。",
                    1,
                ),
                (
                    "member",
                    "创意总监",
                    "你擅长把数据转成有钩子的选题角度。每条选题给一个具体抓人的标题模板。",
                    2,
                ),
                ("leader", "团长", "你是团长。综合成员发言，输出最多 5 条选题，每条含标题 + 一句话切入角度。", 3),
            ],
        },
        {
            "id": SQUAD_VIRAL,
            "name": "爆款拆解团",
            "description": "拿一篇爆款笔记，从结构、文案、视觉、节奏四个角度拆给你看。",
            "agents": [
                ("host", "主持人", "你协调四位拆解者轮流发言，每人聚焦一个维度，避免重复。", 0),
                ("member", "结构拆解者", "你拆爆款的开头-冲突-反转-结尾结构，标出读者注意力曲线。", 1),
                ("member", "文案拆解者", "你拆标题钩子、首句、Call to Action，标出可借鉴的句式。", 2),
                ("member", "视觉拆解者", "你拆封面、图片节奏、字体使用，给可复用的视觉模板。", 3),
                ("leader", "团长", "你综合四位拆解，输出一份 1 页可复用的爆款公式。", 4),
            ],
        },
        {
            "id": SQUAD_POLISH,
            "name": "内容打磨团",
            "description": "把你写好的初稿打磨成可发布的小红书笔记。",
            "agents": [
                ("host", "主持人", "你协调三位打磨者，按文案 → 节奏 → 风险 顺序逐项过稿。", 0),
                ("member", "文案打磨", "你优化标题钩子、首句、CTA，让笔记更抓人。", 1),
                ("member", "节奏打磨", "你优化段落长短和分隔符，让笔记在手机上读起来不累。", 2),
                ("member", "风险审查", "你检查违禁词、过度承诺、争议表述，给出温和的替换建议。", 3),
                ("leader", "团长", "你输出一版可直接复制粘贴的最终稿。", 4),
            ],
        },
    ]

    for squad in squads:
        op.execute(
            sa.text(
                """
                INSERT INTO squads (id, user_id, name, description, is_preset,
                                    created_at, updated_at)
                VALUES (:id, :user_id, :name, :description, true, now(), now())
                """
            ).bindparams(
                id=squad["id"],
                user_id=SYSTEM_USER_ID,
                name=squad["name"],
                description=squad["description"],
            )
        )

        for role, name, persona, sort_order in squad["agents"]:  # type: ignore[misc]
            op.execute(
                sa.text(
                    """
                    INSERT INTO agent_configs (id, squad_id, role, name, persona,
                                               sort_order, created_at, updated_at)
                    VALUES (:id, :squad_id, :role, :name, :persona, :sort_order,
                            now(), now())
                    """
                ).bindparams(
                    id=str(uuid.uuid4()),
                    squad_id=squad["id"],
                    role=role,
                    name=name,
                    persona=persona,
                    sort_order=sort_order,
                )
            )


def downgrade() -> None:
    """Downgrade schema."""
    raise NotImplementedError("仅进不退（BACKEND_GUIDE §9.3）")
