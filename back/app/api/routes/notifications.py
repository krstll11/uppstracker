from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas import (
    NotificationPublic,
    NotificationsResponse,
    UnreadCountResponse,
)
from app.services import notifications as notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])

NotificationStatus = Literal["all", "unread", "read"]


@router.get("", response_model=NotificationsResponse, summary="Уведомления пользователя")
async def list_notifications(
    current_user: CurrentUser,
    db: DbSession,
    status_filter: NotificationStatus = Query(default="all", alias="status"),
) -> NotificationsResponse:
    return await notification_service.list_notifications(db, current_user.id, status_filter)


@router.get(
    "/unread-count", response_model=UnreadCountResponse, summary="Число непрочитанных уведомлений"
)
async def unread_count(current_user: CurrentUser, db: DbSession) -> UnreadCountResponse:
    count = await notification_service.get_unread_count(db, current_user.id)
    return UnreadCountResponse(count=count)


@router.post("/read-all", summary="Отметить все уведомления прочитанными")
async def mark_all_read(current_user: CurrentUser, db: DbSession) -> dict:
    updated = await notification_service.mark_all_read(db, current_user.id)
    return {"message": "Все уведомления отмечены как прочитанные", "updated": updated}


@router.post(
    "/{notification_id}/read",
    response_model=NotificationPublic,
    summary="Отметить уведомление прочитанным",
)
async def mark_read(
    notification_id: int, current_user: CurrentUser, db: DbSession
) -> NotificationPublic:
    return await notification_service.mark_notification_read(db, current_user.id, notification_id)
