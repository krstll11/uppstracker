from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import delete, exists, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.utils import utcnow
from app.models import Contact, card_contacts
from app.schemas import ContactCreate, ContactPublic, ContactUpdate
from app.services.access import (
    fetch_contact_public,
    get_owned_card,
    get_owned_contact,
)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def list_contacts(
    db: AsyncSession,
    user_id: int,
    search: str | None = None,
    linked: Literal["all", "linked", "unlinked"] = "all",
) -> list[ContactPublic]:
    stmt = (
        select(Contact)
        .where(Contact.user_id == user_id)
        .options(selectinload(Contact.cards))
        .order_by(Contact.name.asc(), Contact.id.asc())
    )
    if search and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Contact.name.ilike(pattern, escape="\\"),
                Contact.company.ilike(pattern, escape="\\"),
                Contact.position.ilike(pattern, escape="\\"),
                Contact.contact_value.ilike(pattern, escape="\\"),
            )
        )
    link_exists = exists(
        select(1).select_from(card_contacts).where(card_contacts.c.contact_id == Contact.id)
    )
    if linked == "linked":
        stmt = stmt.where(link_exists)
    elif linked == "unlinked":
        stmt = stmt.where(~link_exists)

    rows = (await db.execute(stmt)).scalars().all()
    result: list[ContactPublic] = []
    for contact in rows:
        public = ContactPublic.model_validate(contact)
        public.cards.sort(key=lambda item: item.id)
        result.append(public)
    return result


async def create_contact(db: AsyncSession, user_id: int, payload: ContactCreate) -> ContactPublic:
    card = None
    if payload.card_id is not None:
        card = await get_owned_card(db, user_id, payload.card_id)

    now = utcnow()
    contact = Contact(
        user_id=user_id,
        name=payload.name,
        company=payload.company,
        position=payload.position,
        contact_type=payload.contact_type,
        contact_value=payload.contact_value,
        created_at=now,
        updated_at=now,
    )
    db.add(contact)
    await db.flush()
    if card is not None:
        await db.execute(insert(card_contacts).values(card_id=card.id, contact_id=contact.id))
    await db.commit()
    return await fetch_contact_public(db, user_id, contact.id)


async def update_contact(
    db: AsyncSession, user_id: int, contact_id: int, payload: ContactUpdate
) -> ContactPublic:
    contact = await get_owned_contact(db, user_id, contact_id)
    fields = payload.model_fields_set

    for required_field in ("name", "contact_type", "contact_value"):
        if required_field in fields and getattr(payload, required_field) is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Обязательное поле не может быть пустым",
            )

    if "name" in fields and payload.name is not None:
        contact.name = payload.name
    if "company" in fields:
        contact.company = payload.company
    if "position" in fields:
        contact.position = payload.position
    if "contact_type" in fields and payload.contact_type is not None:
        contact.contact_type = payload.contact_type
    if "contact_value" in fields and payload.contact_value is not None:
        contact.contact_value = payload.contact_value

    if "card_id" in fields:
        card = None
        if payload.card_id is not None:
            card = await get_owned_card(db, user_id, payload.card_id)
        await db.execute(delete(card_contacts).where(card_contacts.c.contact_id == contact.id))
        if card is not None:
            await db.execute(insert(card_contacts).values(card_id=card.id, contact_id=contact.id))

    contact.updated_at = utcnow()
    await db.commit()
    return await fetch_contact_public(db, user_id, contact.id)


async def delete_contact(db: AsyncSession, user_id: int, contact_id: int) -> None:
    await get_owned_contact(db, user_id, contact_id)
    await db.execute(delete(Contact).where(Contact.id == contact_id, Contact.user_id == user_id))
    await db.commit()
