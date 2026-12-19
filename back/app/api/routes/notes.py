from typing import Literal

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas import NoteCreate, NotePublic, NoteUpdate
from app.services import notes as note_service

router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("", response_model=list[NotePublic], summary="Список заметок")
async def list_notes(
    current_user: CurrentUser,
    db: DbSession,
    search: str | None = Query(default=None, max_length=200),
    linked: Literal["all", "linked", "unlinked"] = Query(default="all"),
) -> list[NotePublic]:
    return await note_service.list_notes(db, current_user.id, search=search, linked=linked)


@router.post(
    "", response_model=NotePublic, status_code=status.HTTP_201_CREATED, summary="Создать заметку"
)
async def create_note(payload: NoteCreate, current_user: CurrentUser, db: DbSession) -> NotePublic:
    return await note_service.create_note(db, current_user.id, payload)


@router.patch("/{note_id}", response_model=NotePublic, summary="Изменить заметку")
async def update_note(
    note_id: int, payload: NoteUpdate, current_user: CurrentUser, db: DbSession
) -> NotePublic:
    return await note_service.update_note(db, current_user.id, note_id, payload)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить заметку")
async def delete_note(note_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    await note_service.delete_note(db, current_user.id, note_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
