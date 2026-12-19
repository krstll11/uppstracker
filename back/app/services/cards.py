from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.utils import REMINDER_OFFSET, ensure_utc, utcnow
from app.models import (
    APPLIED_COLUMN_NAME,
    Board,
    Card,
    ColumnModel,
    Contact,
    card_contacts,
)
from app.schemas import (
    CardCreate,
    CardDetail,
    CardList,
    CardMoveRequest,
    CardUpdate,
)
from app.services.access import (
    fetch_card_detail,
    get_board_column,
    get_owned_card,
    get_owned_contact,
    get_user_board,
)
from app.services.notifications import (
    clear_card_notifications,
    reconcile_user_notifications,
)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _resolve_column(board: Board, column_id: int | None) -> ColumnModel:
    columns = sorted(board.columns, key=lambda item: item.position)
    if not columns:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "У рабочей области нет колонок")
    if column_id is None:
        return columns[0]
    for column in columns:
        if column.id == column_id:
            return column
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Колонка не найдена")


async def _active_column_cards(
    db: AsyncSession, column_id: int, exclude_card_id: int | None = None
) -> list[Card]:
    stmt = (
        select(Card)
        .where(Card.column_id == column_id, Card.is_archived.is_(False))
        .order_by(Card.position.asc(), Card.id.asc())
    )
    if exclude_card_id is not None:
        stmt = stmt.where(Card.id != exclude_card_id)
    return list((await db.execute(stmt)).scalars().all())


async def _next_position(db: AsyncSession, column_id: int) -> int:
    result = await db.execute(
        select(func.coalesce(func.max(Card.position), -1)).where(Card.column_id == column_id)
    )
    return int(result.scalar_one()) + 1


async def list_cards(
    db: AsyncSession,
    user_id: int,
    archived: bool = False,
    search: str | None = None,
    work_format: Literal["office", "remote", "hybrid"] | None = None,
    urgent: bool = False,
    column_id: int | None = None,
) -> list[CardList]:
    stmt = (
        select(Card)
        .join(ColumnModel, Card.column_id == ColumnModel.id)
        .join(Board, ColumnModel.board_id == Board.id)
        .where(Board.user_id == user_id, Card.is_archived.is_(archived))
        .options(selectinload(Card.contacts))
        .order_by(ColumnModel.position.asc(), Card.position.asc(), Card.id.asc())
    )
    if search and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Card.title.ilike(pattern, escape="\\"),
                Card.company_name.ilike(pattern, escape="\\"),
            )
        )
    if work_format is not None:
        stmt = stmt.where(Card.work_format == work_format)
    if urgent:
        stmt = stmt.where(Card.due_at.is_not(None), Card.due_at <= utcnow() + REMINDER_OFFSET)
    if column_id is not None:
        stmt = stmt.where(Card.column_id == column_id)

    rows = (await db.execute(stmt)).scalars().all()
    result: list[CardList] = []
    for card in rows:
        public = CardList.model_validate(card)
        public.contacts.sort(key=lambda item: (item.name.lower(), item.id))
        result.append(public)
    return result


async def get_card(db: AsyncSession, user_id: int, card_id: int) -> CardDetail:
    return await fetch_card_detail(db, user_id, card_id)


async def create_card(db: AsyncSession, user_id: int, payload: CardCreate) -> CardDetail:
    board = await get_user_board(db, user_id)
    target_column = _resolve_column(board, payload.column_id)
    now = utcnow()

    applied_at = ensure_utc(payload.applied_at)
    if target_column.name == APPLIED_COLUMN_NAME and applied_at is None:
        applied_at = now

    position = await _next_position(db, target_column.id)
    card = Card(
        column_id=target_column.id,
        title=payload.title,
        company_name=payload.company_name,
        url=payload.url,
        salary=payload.salary,
        description=payload.description,
        position=position,
        due_at=ensure_utc(payload.due_at),
        created_at=now,
        updated_at=now,
        applied_at=applied_at,
        is_archived=False,
        work_format=payload.work_format,
    )
    db.add(card)
    await db.flush()

    if payload.contact is not None:
        contact = Contact(
            user_id=user_id,
            name=payload.contact.name,
            company=payload.contact.company or card.company_name,
            position=payload.contact.position,
            contact_type=payload.contact.contact_type,
            contact_value=payload.contact.contact_value,
            created_at=now,
            updated_at=now,
        )
        db.add(contact)
        await db.flush()
        await db.execute(insert(card_contacts).values(card_id=card.id, contact_id=contact.id))

    await reconcile_user_notifications(db, user_id, now)
    await db.commit()
    return await fetch_card_detail(db, user_id, card.id)


async def _move_card_to_column(
    db: AsyncSession,
    card: Card,
    target_column: ColumnModel,
    position: int | None,
    now,
) -> None:
    source_column_id = card.column_id

    if target_column.id == source_column_id:
        siblings = await _active_column_cards(db, source_column_id, exclude_card_id=card.id)
        insert_at = len(siblings) if position is None else max(0, min(position, len(siblings)))
        ordered = [*siblings[:insert_at], card, *siblings[insert_at:]]
        for index, item in enumerate(ordered):
            item.position = index
        card.column_id = target_column.id
        return

    old_siblings = await _active_column_cards(db, source_column_id, exclude_card_id=card.id)
    for index, item in enumerate(old_siblings):
        item.position = index

    new_siblings = await _active_column_cards(db, target_column.id, exclude_card_id=card.id)
    insert_at = len(new_siblings) if position is None else max(0, min(position, len(new_siblings)))
    ordered_new = [*new_siblings[:insert_at], card, *new_siblings[insert_at:]]
    for index, item in enumerate(ordered_new):
        item.position = index

    card.column_id = target_column.id
    if target_column.name == APPLIED_COLUMN_NAME and card.applied_at is None:
        card.applied_at = now


async def update_card(
    db: AsyncSession, user_id: int, card_id: int, payload: CardUpdate
) -> CardDetail:
    card = await get_owned_card(db, user_id, card_id)
    fields = payload.model_fields_set
    now = utcnow()

    for required_field in ("title", "company_name"):
        if required_field in fields and getattr(payload, required_field) is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "Обязательное поле не может быть пустым"
            )

    if "due_at" in fields:
        new_due = ensure_utc(payload.due_at)
        if new_due != ensure_utc(card.due_at):
            await clear_card_notifications(db, card.id)
        card.due_at = new_due

    if "title" in fields and payload.title is not None:
        card.title = payload.title
    if "company_name" in fields and payload.company_name is not None:
        card.company_name = payload.company_name
    if "url" in fields:
        card.url = payload.url
    if "salary" in fields:
        card.salary = payload.salary
    if "description" in fields:
        card.description = payload.description
    if "work_format" in fields:
        card.work_format = payload.work_format
    if "applied_at" in fields:
        card.applied_at = ensure_utc(payload.applied_at)

    if "column_id" in fields:
        if payload.column_id is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Не указана целевая колонка")
        if payload.column_id != card.column_id:
            if card.is_archived:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    "Нельзя изменить этап архивной вакансии. Сначала восстановите её.",
                )
            target_column = await get_board_column(db, user_id, payload.column_id)
            await _move_card_to_column(db, card, target_column, None, now)

    card.updated_at = now
    await db.flush()
    await reconcile_user_notifications(db, user_id, now)
    await db.commit()
    return await fetch_card_detail(db, user_id, card.id)


async def move_card(
    db: AsyncSession, user_id: int, card_id: int, payload: CardMoveRequest
) -> CardDetail:
    card = await get_owned_card(db, user_id, card_id)
    if card.is_archived:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Архивную вакансию нельзя переместить. Сначала восстановите её.",
        )
    target_column = await get_board_column(db, user_id, payload.column_id)
    if target_column.id == card.column_id and payload.position is None:
        return await fetch_card_detail(db, user_id, card.id)

    now = utcnow()
    await _move_card_to_column(db, card, target_column, payload.position, now)
    card.updated_at = now
    await db.flush()
    await reconcile_user_notifications(db, user_id, now)
    await db.commit()
    return await fetch_card_detail(db, user_id, card.id)


async def archive_card(db: AsyncSession, user_id: int, card_id: int) -> CardDetail:
    card = await get_owned_card(db, user_id, card_id)
    if card.is_archived:
        return await fetch_card_detail(db, user_id, card.id)

    now = utcnow()
    card.is_archived = True
    card.archived_at = now
    card.updated_at = now
    await clear_card_notifications(db, card.id)

    siblings = await _active_column_cards(db, card.column_id, exclude_card_id=card.id)
    for index, item in enumerate(siblings):
        item.position = index

    await db.flush()
    await db.commit()
    return await fetch_card_detail(db, user_id, card.id)


async def restore_card(db: AsyncSession, user_id: int, card_id: int) -> CardDetail:
    card = await get_owned_card(db, user_id, card_id)
    if not card.is_archived:
        return await fetch_card_detail(db, user_id, card.id)

    now = utcnow()
    siblings = await _active_column_cards(db, card.column_id)
    max_position = max((item.position for item in siblings), default=-1)
    card.is_archived = False
    card.archived_at = None
    card.position = max_position + 1
    card.updated_at = now

    await db.flush()
    await reconcile_user_notifications(db, user_id, now)
    await db.commit()
    return await fetch_card_detail(db, user_id, card.id)


async def delete_card(db: AsyncSession, user_id: int, card_id: int) -> None:
    await get_owned_card(db, user_id, card_id)
    await db.execute(delete(Card).where(Card.id == card_id))
    await db.commit()


async def add_contact_to_card(
    db: AsyncSession, user_id: int, card_id: int, contact_id: int
) -> CardDetail:
    card = await get_owned_card(db, user_id, card_id)
    contact = await get_owned_contact(db, user_id, contact_id)
    exists = (
        await db.execute(
            select(card_contacts.c.contact_id).where(
                card_contacts.c.card_id == card.id,
                card_contacts.c.contact_id == contact.id,
            )
        )
    ).first()
    if exists is None:
        await db.execute(insert(card_contacts).values(card_id=card.id, contact_id=contact.id))
        card.updated_at = utcnow()
        await db.commit()
    return await fetch_card_detail(db, user_id, card.id)


async def remove_contact_from_card(
    db: AsyncSession, user_id: int, card_id: int, contact_id: int
) -> CardDetail:
    card = await get_owned_card(db, user_id, card_id)
    contact = await get_owned_contact(db, user_id, contact_id)
    await db.execute(
        delete(card_contacts).where(
            card_contacts.c.card_id == card.id,
            card_contacts.c.contact_id == contact.id,
        )
    )
    card.updated_at = utcnow()
    await db.commit()
    return await fetch_card_detail(db, user_id, card.id)
