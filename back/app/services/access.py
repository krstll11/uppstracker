from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    Board,
    Card,
    ColumnModel,
    Contact,
    Note,
    Task,
)
from app.schemas import CardDetail, ContactPublic, NotePublic, TaskPublic


async def get_user_board(db: AsyncSession, user_id: int) -> Board:
    stmt = select(Board).where(Board.user_id == user_id).options(selectinload(Board.columns))
    board = (await db.execute(stmt)).scalar_one_or_none()
    if board is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Рабочая область не найдена")
    return board


async def get_board_column(db: AsyncSession, user_id: int, column_id: int) -> ColumnModel:
    stmt = (
        select(ColumnModel)
        .join(Board, ColumnModel.board_id == Board.id)
        .where(ColumnModel.id == column_id, Board.user_id == user_id)
    )
    column = (await db.execute(stmt)).scalar_one_or_none()
    if column is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Колонка не найдена")
    return column


async def get_owned_card(db: AsyncSession, user_id: int, card_id: int) -> Card:
    stmt = (
        select(Card)
        .join(ColumnModel, Card.column_id == ColumnModel.id)
        .join(Board, ColumnModel.board_id == Board.id)
        .where(Card.id == card_id, Board.user_id == user_id)
    )
    card = (await db.execute(stmt)).scalar_one_or_none()
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    return card


async def fetch_card_detail(db: AsyncSession, user_id: int, card_id: int) -> CardDetail:
    stmt = (
        select(Card)
        .join(ColumnModel, Card.column_id == ColumnModel.id)
        .join(Board, ColumnModel.board_id == Board.id)
        .where(Card.id == card_id, Board.user_id == user_id)
        .options(
            selectinload(Card.contacts),
            selectinload(Card.tasks).selectinload(Task.card),
            selectinload(Card.notes).selectinload(Note.card),
        )
    )
    card = (await db.execute(stmt)).scalar_one_or_none()
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    detail = CardDetail.model_validate(card)
    detail.contacts.sort(key=lambda item: (item.name.lower(), item.id))
    detail.tasks.sort(
        key=lambda item: (item.is_completed, item.due_at is None, item.due_at, item.id)
    )
    detail.notes.sort(key=lambda item: (item.updated_at, item.id), reverse=True)
    return detail


async def get_owned_contact(db: AsyncSession, user_id: int, contact_id: int) -> Contact:
    stmt = select(Contact).where(Contact.id == contact_id, Contact.user_id == user_id)
    contact = (await db.execute(stmt)).scalar_one_or_none()
    if contact is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Контакт не найден")
    return contact


async def fetch_contact_public(db: AsyncSession, user_id: int, contact_id: int) -> ContactPublic:
    stmt = (
        select(Contact)
        .where(Contact.id == contact_id, Contact.user_id == user_id)
        .options(selectinload(Contact.cards))
    )
    contact = (await db.execute(stmt)).scalar_one_or_none()
    if contact is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Контакт не найден")
    result = ContactPublic.model_validate(contact)
    result.cards.sort(key=lambda item: item.id)
    return result


async def get_owned_note(db: AsyncSession, user_id: int, note_id: int) -> Note:
    stmt = select(Note).where(Note.id == note_id, Note.user_id == user_id)
    note = (await db.execute(stmt)).scalar_one_or_none()
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Заметка не найдена")
    return note


async def fetch_note_public(db: AsyncSession, user_id: int, note_id: int) -> NotePublic:
    stmt = (
        select(Note)
        .where(Note.id == note_id, Note.user_id == user_id)
        .options(selectinload(Note.card))
    )
    note = (await db.execute(stmt)).scalar_one_or_none()
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Заметка не найдена")
    return NotePublic.model_validate(note)


async def get_owned_task(db: AsyncSession, user_id: int, task_id: int) -> Task:
    stmt = select(Task).where(Task.id == task_id, Task.user_id == user_id)
    task = (await db.execute(stmt)).scalar_one_or_none()
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Задача не найдена")
    return task


async def fetch_task_public(db: AsyncSession, user_id: int, task_id: int) -> TaskPublic:
    stmt = (
        select(Task)
        .where(Task.id == task_id, Task.user_id == user_id)
        .options(selectinload(Task.card))
    )
    task = (await db.execute(stmt)).scalar_one_or_none()
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Задача не найдена")
    return TaskPublic.model_validate(task)
