from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas import BoardPublic
from app.services.access import get_user_board

router = APIRouter(prefix="/board", tags=["board"])


@router.get("", response_model=BoardPublic, summary="Kanban-доска текущего пользователя")
async def get_board(current_user: CurrentUser, db: DbSession) -> BoardPublic:
    board = await get_user_board(db, current_user.id)
    return BoardPublic.model_validate(board)
