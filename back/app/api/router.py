from fastapi import APIRouter

from app.api.routes import (
    auth,
    board,
    cards,
    contacts,
    dashboard,
    health,
    notes,
    notifications,
    tasks,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(board.router)
api_router.include_router(cards.router)
api_router.include_router(contacts.router)
api_router.include_router(notes.router)
api_router.include_router(tasks.router)
api_router.include_router(notifications.router)
api_router.include_router(dashboard.router)
