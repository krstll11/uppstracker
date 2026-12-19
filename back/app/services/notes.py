from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.utils import utcnow
from app.models import Note
from app.schemas import NoteCreate, NotePublic, NoteUpdate
from app.services.access import (
    fetch_note_public,
    get_owned_card,
    get_owned_note,
)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def list_notes(
    db: AsyncSession,
    user_id: int,
    search: str | None = None,
    linked: Literal["all", "linked", "unlinked"] = "all",
) -> list[NotePublic]:
    stmt = (
        select(Note)
        .where(Note.user_id == user_id)
        .options(selectinload(Note.card))
        .order_by(Note.updated_at.desc(), Note.id.desc())
    )
    if search and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Note.title.ilike(pattern, escape="\\"),
                Note.description.ilike(pattern, escape="\\"),
            )
        )
    if linked == "linked":
        stmt = stmt.where(Note.card_id.is_not(None))
    elif linked == "unlinked":
        stmt = stmt.where(Note.card_id.is_(None))
    elif linked != "all":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Некорректный фильтр")

    rows = (await db.execute(stmt)).scalars().all()
    return [NotePublic.model_validate(note) for note in rows]


async def create_note(db: AsyncSession, user_id: int, payload: NoteCreate) -> NotePublic:
    if payload.card_id is not None:
        await get_owned_card(db, user_id, payload.card_id)
    now = utcnow()
    note = Note(
        user_id=user_id,
        card_id=payload.card_id,
        title=payload.title,
        description=payload.description,
        created_at=now,
        updated_at=now,
    )
    db.add(note)
    await db.commit()
    return await fetch_note_public(db, user_id, note.id)


async def update_note(
    db: AsyncSession, user_id: int, note_id: int, payload: NoteUpdate
) -> NotePublic:
    note = await get_owned_note(db, user_id, note_id)
    fields = payload.model_fields_set

    for required_field in ("title", "description"):
        if required_field in fields and getattr(payload, required_field) is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Обязательное поле не может быть пустым",
            )

    if "title" in fields and payload.title is not None:
        note.title = payload.title
    if "description" in fields and payload.description is not None:
        note.description = payload.description
    if "card_id" in fields:
        if payload.card_id is not None:
            await get_owned_card(db, user_id, payload.card_id)
        note.card_id = payload.card_id
    note.updated_at = utcnow()
    await db.commit()
    return await fetch_note_public(db, user_id, note.id)


async def delete_note(db: AsyncSession, user_id: int, note_id: int) -> None:
    await get_owned_note(db, user_id, note_id)
    await db.execute(delete(Note).where(Note.id == note_id, Note.user_id == user_id))
    await db.commit()
