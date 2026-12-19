from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.utils import utcnow
from app.models import (
    TASK_STATUS_ACTIVE_ID,
    Card,
    ColumnModel,
    Task,
)
from app.schemas import DashboardResponse, StatusCount, TaskPublic
from app.services.access import get_user_board

DashboardPeriod = Literal["week", "month", "all"]

PERIOD_DAYS: dict[str, int | None] = {"week": 7, "month": 30, "all": None}


def period_start(period: DashboardPeriod, now: datetime) -> datetime | None:
    days = PERIOD_DAYS[period]
    if days is None:
        return None
    return now - timedelta(days=days)


async def get_dashboard(
    db: AsyncSession, user_id: int, period: DashboardPeriod
) -> DashboardResponse:
    now = utcnow()
    start = period_start(period, now)
    board = await get_user_board(db, user_id)
    column_ids = [column.id for column in board.columns]

    card_period_conditions = [Card.created_at >= start] if start is not None else []

    card_stats_stmt = select(
        func.count(Card.id),
        func.count(Card.id).filter(Card.is_archived.is_(True)),
    ).where(Card.column_id.in_(column_ids), *card_period_conditions)
    card_stats = (await db.execute(card_stats_stmt)).one()
    total_cards = int(card_stats[0] or 0)
    archived_count = int(card_stats[1] or 0)

    applied_stmt = select(func.count(Card.id)).where(
        Card.column_id.in_(column_ids), Card.applied_at.is_not(None)
    )
    if start is not None:
        applied_stmt = applied_stmt.where(Card.applied_at >= start)
    applied_count = int((await db.execute(applied_stmt)).scalar_one() or 0)

    distribution_stmt = (
        select(
            ColumnModel.id,
            ColumnModel.name,
            ColumnModel.position,
            func.count(Card.id),
        )
        .outerjoin(
            Card,
            and_(
                Card.column_id == ColumnModel.id,
                Card.is_archived.is_(False),
                *card_period_conditions,
            ),
        )
        .where(ColumnModel.board_id == board.id)
        .group_by(ColumnModel.id, ColumnModel.name, ColumnModel.position)
        .order_by(ColumnModel.position.asc())
    )
    distribution_rows = (await db.execute(distribution_stmt)).all()
    status_distribution = [
        StatusCount(
            column_id=int(column_id),
            name=name,
            position=int(position),
            count=int(count or 0),
            is_archive=False,
        )
        for column_id, name, position, count in distribution_rows
    ]
    archive_position = max((item.position for item in status_distribution), default=-1) + 1
    status_distribution.append(
        StatusCount(
            column_id=None,
            name="Архив",
            position=archive_position,
            count=archived_count,
            is_archive=True,
        )
    )

    task_period_conditions = [Task.created_at >= start] if start is not None else []
    active_condition = Task.status_id == TASK_STATUS_ACTIVE_ID
    task_stats_stmt = select(
        func.count(Task.id),
        func.count(Task.id).filter(active_condition),
        func.count(Task.id).filter(active_condition, Task.due_at.is_not(None), Task.due_at < now),
        func.count(Task.id).filter(Task.card_id.is_not(None)),
        func.count(Task.id).filter(Task.card_id.is_(None)),
    ).where(Task.user_id == user_id, *task_period_conditions)
    task_stats = (await db.execute(task_stats_stmt)).one()
    total_tasks = int(task_stats[0] or 0)
    active_tasks = int(task_stats[1] or 0)
    overdue_tasks = int(task_stats[2] or 0)
    tasks_with_card = int(task_stats[3] or 0)
    tasks_without_card = int(task_stats[4] or 0)

    tasks_stmt = (
        select(Task)
        .where(Task.user_id == user_id, *task_period_conditions)
        .options(selectinload(Task.card))
        .order_by(
            case((active_condition, 0), else_=1),
            Task.due_at.asc().nulls_last(),
            Task.id.desc(),
        )
        .limit(100)
    )
    task_rows = (await db.execute(tasks_stmt)).scalars().all()
    tasks = [TaskPublic.model_validate(task) for task in task_rows]

    return DashboardResponse(
        period=period,
        period_start=start,
        generated_at=now,
        total_cards=total_cards,
        archived_count=archived_count,
        applied_count=applied_count,
        total_tasks=total_tasks,
        active_tasks=active_tasks,
        overdue_tasks=overdue_tasks,
        tasks_with_card=tasks_with_card,
        tasks_without_card=tasks_without_card,
        status_distribution=status_distribution,
        archive_count=archived_count,
        tasks=tasks,
    )
