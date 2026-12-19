from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.utils import REMINDER_OFFSET, ensure_utc, utcnow
from app.db.session import SessionLocal
from app.models import (
    NOTIFICATION_TYPE_CARD_ID,
    NOTIFICATION_TYPE_TASK_ID,
    TASK_STATUS_ACTIVE_ID,
    Board,
    Card,
    ColumnModel,
    Notification,
    Task,
    User,
)
from app.schemas import (
    NotificationCounts,
    NotificationPublic,
    NotificationsResponse,
)

logger = logging.getLogger(__name__)

NotificationStatusFilter = Literal["all", "unread", "read"]


def _notification_key(
    kind: Literal["task", "card"], target_id: int, type_id: int, remind_at: datetime
) -> tuple[str, int, int, datetime]:
    return (kind, target_id, type_id, ensure_utc(remind_at))


async def clear_task_notifications(db: AsyncSession, task_id: int) -> None:
    await db.execute(delete(Notification).where(Notification.task_id == task_id))


async def clear_card_notifications(db: AsyncSession, card_id: int) -> None:
    await db.execute(delete(Notification).where(Notification.card_id == card_id))


async def reconcile_user_notifications(
    db: AsyncSession, user_id: int, now: datetime | None = None
) -> None:
    """Приводит уведомления пользователя к актуальному состоянию.

    Создаёт напоминания за 24 часа и в момент срока для активных задач и
    неархивных карточек, удаляет устаревшие. Существующие записи (включая
    прочитанные) сохраняются, если момент напоминания не изменился.
    """
    current = ensure_utc(now) or utcnow()
    horizon = current + REMINDER_OFFSET

    desired: dict[tuple[str, int, int, datetime], dict] = {}

    task_rows = (
        await db.execute(
            select(Task.id, Task.due_at).where(
                Task.user_id == user_id,
                Task.status_id == TASK_STATUS_ACTIVE_ID,
                Task.due_at.is_not(None),
                Task.due_at <= horizon,
            )
        )
    ).all()
    for task_id, due_at in task_rows:
        due = ensure_utc(due_at)
        assert due is not None
        if due - REMINDER_OFFSET <= current:
            key = _notification_key(
                "task", task_id, NOTIFICATION_TYPE_TASK_ID, due - REMINDER_OFFSET
            )
            desired[key] = {
                "task_id": task_id,
                "card_id": None,
                "type_id": NOTIFICATION_TYPE_TASK_ID,
                "remind_at": due - REMINDER_OFFSET,
            }
        if due <= current:
            key = _notification_key("task", task_id, NOTIFICATION_TYPE_TASK_ID, due)
            desired[key] = {
                "task_id": task_id,
                "card_id": None,
                "type_id": NOTIFICATION_TYPE_TASK_ID,
                "remind_at": due,
            }

    card_rows = (
        await db.execute(
            select(Card.id, Card.due_at)
            .join(ColumnModel, Card.column_id == ColumnModel.id)
            .join(Board, ColumnModel.board_id == Board.id)
            .where(
                Board.user_id == user_id,
                Card.is_archived.is_(False),
                Card.due_at.is_not(None),
                Card.due_at <= horizon,
            )
        )
    ).all()
    for card_id, due_at in card_rows:
        due = ensure_utc(due_at)
        assert due is not None
        if due - REMINDER_OFFSET <= current:
            key = _notification_key(
                "card", card_id, NOTIFICATION_TYPE_CARD_ID, due - REMINDER_OFFSET
            )
            desired[key] = {
                "task_id": None,
                "card_id": card_id,
                "type_id": NOTIFICATION_TYPE_CARD_ID,
                "remind_at": due - REMINDER_OFFSET,
            }
        if due <= current:
            key = _notification_key("card", card_id, NOTIFICATION_TYPE_CARD_ID, due)
            desired[key] = {
                "task_id": None,
                "card_id": card_id,
                "type_id": NOTIFICATION_TYPE_CARD_ID,
                "remind_at": due,
            }

    existing = (
        (await db.execute(select(Notification).where(Notification.user_id == user_id)))
        .scalars()
        .all()
    )
    existing_by_key: dict[tuple[str, int, int, datetime], Notification] = {}
    for notification in existing:
        kind: Literal["task", "card"] = "task" if notification.task_id is not None else "card"
        target_id = (
            notification.task_id if notification.task_id is not None else notification.card_id
        )
        if target_id is None:
            await db.delete(notification)
            continue
        key = _notification_key(kind, target_id, notification.type_id, notification.remind_at)
        if key in existing_by_key:
            await db.delete(notification)
        else:
            existing_by_key[key] = notification

    for key, notification in existing_by_key.items():
        if key not in desired:
            await db.delete(notification)

    for key, payload in desired.items():
        if key not in existing_by_key:
            db.add(Notification(user_id=user_id, is_read=False, **payload))

    await db.flush()


def _notification_to_public(notification: Notification) -> NotificationPublic | None:
    remind_at = ensure_utc(notification.remind_at)
    assert remind_at is not None
    type_name = notification.notification_type.name if notification.notification_type else ""

    if notification.task_id is not None:
        task = notification.task
        if task is None:
            return None
        due_at = ensure_utc(task.due_at)
        is_reminder = due_at is not None and (due_at - remind_at) > timedelta(hours=1)
        stage: Literal["reminder_24h", "due"] = "reminder_24h" if is_reminder else "due"
        if task.card is not None:
            context = f"{task.card.company_name} · {task.card.title}"
        else:
            context = "Без привязки к вакансии"
        return NotificationPublic(
            id=notification.id,
            kind="task",
            type_id=notification.type_id,
            type_name=type_name,
            task_id=task.id,
            card_id=None,
            target_id=task.id,
            title=task.name,
            context=context,
            due_at=due_at,
            remind_at=remind_at,
            is_read=notification.is_read,
            stage=stage,
            message="Срок задачи через 24 часа"
            if stage == "reminder_24h"
            else "Срок задачи наступил",
        )

    if notification.card_id is not None:
        card = notification.card
        if card is None:
            return None
        due_at = ensure_utc(card.due_at)
        is_reminder = due_at is not None and (due_at - remind_at) > timedelta(hours=1)
        stage = "reminder_24h" if is_reminder else "due"
        return NotificationPublic(
            id=notification.id,
            kind="card",
            type_id=notification.type_id,
            type_name=type_name,
            task_id=None,
            card_id=card.id,
            target_id=card.id,
            title=card.title,
            context=card.company_name,
            due_at=due_at,
            remind_at=remind_at,
            is_read=notification.is_read,
            stage=stage,
            message=(
                "Событие по вакансии через 24 часа"
                if stage == "reminder_24h"
                else "Событие по вакансии наступило"
            ),
        )
    return None


def _notification_options():
    return (
        selectinload(Notification.task).selectinload(Task.card),
        selectinload(Notification.card),
    )


async def list_notifications(
    db: AsyncSession, user_id: int, status_filter: NotificationStatusFilter
) -> NotificationsResponse:
    now = utcnow()
    await reconcile_user_notifications(db, user_id, now)
    await db.commit()

    count_rows = (
        await db.execute(
            select(Notification.is_read, func.count(Notification.id))
            .where(Notification.user_id == user_id)
            .group_by(Notification.is_read)
        )
    ).all()
    counts_map = {bool(is_read): int(count) for is_read, count in count_rows}
    counts = NotificationCounts(unread=counts_map.get(False, 0), read=counts_map.get(True, 0))

    stmt = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .options(*_notification_options())
        .order_by(Notification.remind_at.desc(), Notification.id.desc())
    )
    if status_filter == "unread":
        stmt = stmt.where(Notification.is_read.is_(False))
    elif status_filter == "read":
        stmt = stmt.where(Notification.is_read.is_(True))

    rows = (await db.execute(stmt)).scalars().all()
    items: list[NotificationPublic] = []
    for notification in rows:
        public = _notification_to_public(notification)
        if public is not None:
            items.append(public)
    return NotificationsResponse(items=items, counts=counts)


async def get_unread_count(db: AsyncSession, user_id: int) -> int:
    await reconcile_user_notifications(db, user_id, utcnow())
    await db.commit()
    result = await db.execute(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id, Notification.is_read.is_(False)
        )
    )
    return int(result.scalar_one())


async def mark_notification_read(
    db: AsyncSession, user_id: int, notification_id: int
) -> NotificationPublic:
    stmt = (
        select(Notification)
        .where(Notification.id == notification_id, Notification.user_id == user_id)
        .options(*_notification_options())
    )
    notification = (await db.execute(stmt)).scalar_one_or_none()
    if notification is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Уведомление не найдено")
    if not notification.is_read:
        notification.is_read = True
        await db.commit()
        # Перезагружаем связи после commit, чтобы вернуть актуальный ответ
        notification = (await db.execute(stmt)).scalar_one()
    public = _notification_to_public(notification)
    if public is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Связанный объект не найден")
    return public


async def mark_all_read(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    await db.commit()
    return int(result.rowcount or 0)


async def sync_all_notifications_job() -> None:
    """Фоновая синхронизация уведомлений для всех пользователей.

    Ошибка по одному пользователю не прерывает обработку остальных; при
    следующем запуске данные будут обработаны повторно.
    """
    async with SessionLocal() as session:
        try:
            user_ids = list((await session.execute(select(User.id))).scalars().all())
            await session.commit()
        except Exception:
            await session.rollback()
            logger.exception("Не удалось получить список пользователей для синхронизации")
            return

        for user_id in user_ids:
            try:
                await reconcile_user_notifications(session, user_id, utcnow())
                await session.commit()
            except Exception:
                await session.rollback()
                logger.exception("Ошибка синхронизации уведомлений пользователя %s", user_id)
                continue
