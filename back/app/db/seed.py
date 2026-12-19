from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    NOTIFICATION_TYPES,
    TASK_STATUSES,
    NotificationType,
    TaskStatus,
)


async def seed_reference_data(session: AsyncSession) -> None:
    """Идемпотентно заполняет справочники статусов задач и типов уведомлений."""
    await session.execute(
        insert(TaskStatus)
        .values([{"id": item_id, "name": name} for item_id, name in TASK_STATUSES])
        .on_conflict_do_nothing(index_elements=["id"])
    )
    await session.execute(
        insert(NotificationType)
        .values([{"id": item_id, "name": name} for item_id, name in NOTIFICATION_TYPES])
        .on_conflict_do_nothing(index_elements=["id"])
    )
    await session.commit()
