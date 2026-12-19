from typing import Literal

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas import ContactCreate, ContactPublic, ContactUpdate
from app.services import contacts as contact_service

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("", response_model=list[ContactPublic], summary="Список контактов")
async def list_contacts(
    current_user: CurrentUser,
    db: DbSession,
    search: str | None = Query(default=None, max_length=200),
    linked: Literal["all", "linked", "unlinked"] = Query(default="all"),
) -> list[ContactPublic]:
    return await contact_service.list_contacts(db, current_user.id, search=search, linked=linked)


@router.post(
    "", response_model=ContactPublic, status_code=status.HTTP_201_CREATED, summary="Создать контакт"
)
async def create_contact(
    payload: ContactCreate, current_user: CurrentUser, db: DbSession
) -> ContactPublic:
    return await contact_service.create_contact(db, current_user.id, payload)


@router.patch("/{contact_id}", response_model=ContactPublic, summary="Изменить контакт")
async def update_contact(
    contact_id: int, payload: ContactUpdate, current_user: CurrentUser, db: DbSession
) -> ContactPublic:
    return await contact_service.update_contact(db, current_user.id, contact_id, payload)


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить контакт")
async def delete_contact(contact_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    await contact_service.delete_contact(db, current_user.id, contact_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
