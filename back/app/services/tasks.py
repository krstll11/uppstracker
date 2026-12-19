from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.utils import ensure_utc, utcnow
from app.models import (
    TASK_STATUS_ACTIVE_ID,
    TASK_STATUS_COMPLETED_ID,
    Task,
    TaskStatus,
)
from app.schemas import (
    TaskCounts,
    TaskCreate,
    TaskListResponse,
    TaskPublic,
    TaskUpdate,
)
from app.services.access import (
    fetch_task_public,
    get_owned_card,
    get_owned_task,
)
from app.services.notifications import (
    clear_task_notifications,
    reconcile_user_notifications,
)

TaskStatusFilter = Literal["all", "active", "overdue", "completed"]
LinkedFilter = Literal["all", "linked", "unlinked"]


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def list_tasks(
    db: AsyncSession,
    user_id: int,
    status_filter: TaskStatusFilter = "all",
    search: str | None = None,
    linked: LinkedFilter = "all",
    card_id: int | None = None,
) -> TaskListResponse:
    now = utcnow()
    conditions = [Task.user_id == user_id]

    if search and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        conditions.append(
            or_(
                Task.name.ilike(pattern, escape="\\"),
                Task.description.ilike(pattern, escape="\\"),
            )
        )
    if linked == "linked":
        conditions.append(Task.card_id.is_not(None))
    elif linked == "unlinked":
        conditions.append(Task.card_id.is_(None))
    if card_id is not None:
        conditions.append(Task.card_id == card_id)

    active_condition = Task.status_id == TASK_STATUS_ACTIVE_ID
    overdue_condition = active_condition & Task.due_at.is_not(None) & (Task.due_at < now)
    completed_condition = Task.status_id == TASK_STATUS_COMPLETED_ID

    counts_stmt = select(
        func.count(Task.id),
        func.count(Task.id).filter(active_condition),
        func.count(Task.id).filter(overdue_condition),
        func.count(Task.id).filter(completed_condition),
    ).where(*conditions)
    counts_row = (await db.execute(counts_stmt)).one()
    counts = TaskCounts(
        all=int(counts_row[0] or 0),
        active=int(counts_row[1] or 0),
        overdue=int(counts_row[2] or 0),
        completed=int(counts_row[3] or 0),
    )

    item_conditions = list(conditions)
    if status_filter == "active":
        item_conditions.append(active_condition)
    elif status_filter == "overdue":
        item_conditions.append(overdue_condition)
    elif status_filter == "completed":
        item_conditions.append(completed_condition)

    items_stmt = (
        select(Task)
        .where(*item_conditions)
        .options(selectinload(Task.card))
        .order_by(
            case((active_condition, 0), else_=1),
            Task.due_at.asc().nulls_last(),
            Task.id.desc(),
        )
    )
    rows = (await db.execute(items_stmt)).scalars().all()
    items = [TaskPublic.model_validate(task) for task in rows]
    return TaskListResponse(items=items, counts=counts)


async def get_task_public(db: AsyncSession, user_id: int, task_id: int) -> TaskPublic:
    await get_owned_task(db, user_id, task_id)
    return await fetch_task_public(db, user_id, task_id)


async def create_task(db: AsyncSession, user_id: int, payload: TaskCreate) -> TaskPublic:
    card = None
    if payload.card_id is not None:
        card = await get_owned_card(db, user_id, payload.card_id)

    now = utcnow()
    active_status = await db.get(TaskStatus, TASK_STATUS_ACTIVE_ID)
    if active_status is None:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Справочник статусов не заполнен"
        )

    task = Task(
        user_id=user_id,
        card_id=payload.card_id,
        name=payload.name,
        description=payload.description,
        due_at=payload.due_at,
        status_id=TASK_STATUS_ACTIVE_ID,
        status=active_status,
        card=card,
        created_at=now,
        updated_at=now,
    )
    db.add(task)
    await db.flush()
    await reconcile_user_notifications(db, user_id, now)
    await db.commit()
    return await fetch_task_public(db, user_id, task.id)


async def update_task(
    db: AsyncSession, user_id: int, task_id: int, payload: TaskUpdate
) -> TaskPublic:
    task = await get_owned_task(db, user_id, task_id)
    fields = payload.model_fields_set
    now = utcnow()

    if "name" in fields and payload.name is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Обязательное поле не может быть пустым"
        )

    if "due_at" in fields:
        new_due = ensure_utc(payload.due_at)
        if new_due != ensure_utc(task.due_at):
            await clear_task_notifications(db, task.id)
        task.due_at = new_due

    if "name" in fields and payload.name is not None:
        task.name = payload.name
    if "description" in fields:
        task.description = payload.description
    if "card_id" in fields:
        card = None
        if payload.card_id is not None:
            card = await get_owned_card(db, user_id, payload.card_id)
        task.card_id = payload.card_id
        task.card = card
    task.updated_at = now

    await db.flush()
    await reconcile_user_notifications(db, user_id, now)
    await db.commit()
    return await fetch_task_public(db, user_id, task.id)


async def complete_task(db: AsyncSession, user_id: int, task_id: int) -> TaskPublic:
    task = await get_owned_task(db, user_id, task_id)
    if task.status_id != TASK_STATUS_COMPLETED_ID:
        now = utcnow()
        completed_status = await db.get(TaskStatus, TASK_STATUS_COMPLETED_ID)
        task.status_id = TASK_STATUS_COMPLETED_ID
        task.status = completed_status
        task.updated_at = now
        await clear_task_notifications(db, task.id)
        await db.flush()
        await db.commit()
    return await fetch_task_public(db, user_id, task.id)


async def reopen_task(db: AsyncSession, user_id: int, task_id: int) -> TaskPublic:
    task = await get_owned_task(db, user_id, task_id)
    if task.status_id != TASK_STATUS_ACTIVE_ID:
        now = utcnow()
        active_status = await db.get(TaskStatus, TASK_STATUS_ACTIVE_ID)
        task.status_id = TASK_STATUS_ACTIVE_ID
        task.status = active_status
        task.updated_at = now
        await db.flush()
        await reconcile_user_notifications(db, user_id, now)
        await db.commit()
    return await fetch_task_public(db, user_id, task.id)


async def delete_task(db: AsyncSession, user_id: int, task_id: int) -> None:
    await get_owned_task(db, user_id, task_id)
    await db.execute(delete(Task).where(Task.id == task_id, Task.user_id == user_id))
    await db.commit()
