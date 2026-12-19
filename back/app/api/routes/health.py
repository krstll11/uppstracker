from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", summary="Проверка работоспособности API и БД")
async def health(db: DbSession) -> dict:
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}
