from typing import Literal

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas import (
    CardContactLink,
    CardCreate,
    CardDetail,
    CardList,
    CardMoveRequest,
    CardUpdate,
)
from app.services import cards as card_service

router = APIRouter(prefix="/cards", tags=["cards"])


@router.get("", response_model=list[CardList], summary="Список вакансий")
async def list_cards(
    current_user: CurrentUser,
    db: DbSession,
    archived: bool = Query(default=False, description="Показать архивные карточки"),
    search: str | None = Query(
        default=None, max_length=200, description="Поиск по должности или компании"
    ),
    work_format: Literal["office", "remote", "hybrid"] | None = Query(default=None),
    urgent: bool = Query(
        default=False, description="Только карточки с ближайшим дедлайном (≤ 24 ч)"
    ),
    column_id: int | None = Query(default=None),
) -> list[CardList]:
    return await card_service.list_cards(
        db,
        current_user.id,
        archived=archived,
        search=search,
        work_format=work_format,
        urgent=urgent,
        column_id=column_id,
    )


@router.post(
    "", response_model=CardDetail, status_code=status.HTTP_201_CREATED, summary="Создать вакансию"
)
async def create_card(payload: CardCreate, current_user: CurrentUser, db: DbSession) -> CardDetail:
    return await card_service.create_card(db, current_user.id, payload)


@router.get("/{card_id}", response_model=CardDetail, summary="Карточка вакансии")
async def get_card(card_id: int, current_user: CurrentUser, db: DbSession) -> CardDetail:
    return await card_service.get_card(db, current_user.id, card_id)


@router.patch("/{card_id}", response_model=CardDetail, summary="Изменить вакансию")
async def update_card(
    card_id: int, payload: CardUpdate, current_user: CurrentUser, db: DbSession
) -> CardDetail:
    return await card_service.update_card(db, current_user.id, card_id, payload)


@router.delete("/{card_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить вакансию")
async def delete_card(card_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    await card_service.delete_card(db, current_user.id, card_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{card_id}/move", response_model=CardDetail, summary="Переместить вакансию")
async def move_card(
    card_id: int, payload: CardMoveRequest, current_user: CurrentUser, db: DbSession
) -> CardDetail:
    return await card_service.move_card(db, current_user.id, card_id, payload)


@router.post("/{card_id}/archive", response_model=CardDetail, summary="Архивировать вакансию")
async def archive_card(card_id: int, current_user: CurrentUser, db: DbSession) -> CardDetail:
    return await card_service.archive_card(db, current_user.id, card_id)


@router.post(
    "/{card_id}/restore", response_model=CardDetail, summary="Восстановить вакансию из архива"
)
async def restore_card(card_id: int, current_user: CurrentUser, db: DbSession) -> CardDetail:
    return await card_service.restore_card(db, current_user.id, card_id)


@router.post(
    "/{card_id}/contacts", response_model=CardDetail, summary="Привязать контакт к вакансии"
)
async def add_contact_to_card(
    card_id: int, payload: CardContactLink, current_user: CurrentUser, db: DbSession
) -> CardDetail:
    return await card_service.add_contact_to_card(db, current_user.id, card_id, payload.contact_id)


@router.delete(
    "/{card_id}/contacts/{contact_id}",
    response_model=CardDetail,
    summary="Отвязать контакт от вакансии",
)
async def remove_contact_from_card(
    card_id: int, contact_id: int, current_user: CurrentUser, db: DbSession
) -> CardDetail:
    return await card_service.remove_contact_from_card(db, current_user.id, card_id, contact_id)
