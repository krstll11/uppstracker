from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas import DashboardResponse
from app.services import dashboard as dashboard_service
from app.services.dashboard import DashboardPeriod

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardResponse, summary="Сводные показатели дашборда")
async def get_dashboard(
    current_user: CurrentUser,
    db: DbSession,
    period: DashboardPeriod = Query(default="all", description="week | month | all"),
) -> DashboardResponse:
    return await dashboard_service.get_dashboard(db, current_user.id, period)
