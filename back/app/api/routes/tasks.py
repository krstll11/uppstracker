from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas import TaskCreate, TaskListResponse, TaskPublic, TaskUpdate
from app.services import tasks as task_service
from app.services.tasks import LinkedFilter, TaskStatusFilter

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=TaskListResponse, summary="Список задач")
async def list_tasks(
    current_user: CurrentUser,
    db: DbSession,
    status_filter: TaskStatusFilter = Query(default="all", alias="status"),
    search: str | None = Query(default=None, max_length=200),
    linked: LinkedFilter = Query(default="all"),
    card_id: int | None = Query(default=None),
) -> TaskListResponse:
    return await task_service.list_tasks(
        db,
        current_user.id,
        status_filter=status_filter,
        search=search,
        linked=linked,
        card_id=card_id,
    )


@router.post(
    "", response_model=TaskPublic, status_code=status.HTTP_201_CREATED, summary="Создать задачу"
)
async def create_task(payload: TaskCreate, current_user: CurrentUser, db: DbSession) -> TaskPublic:
    return await task_service.create_task(db, current_user.id, payload)


@router.get("/{task_id}", response_model=TaskPublic, summary="Задача")
async def get_task(task_id: int, current_user: CurrentUser, db: DbSession) -> TaskPublic:
    return await task_service.get_task_public(db, current_user.id, task_id)


@router.patch("/{task_id}", response_model=TaskPublic, summary="Изменить задачу")
async def update_task(
    task_id: int, payload: TaskUpdate, current_user: CurrentUser, db: DbSession
) -> TaskPublic:
    return await task_service.update_task(db, current_user.id, task_id, payload)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить задачу")
async def delete_task(task_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    await task_service.delete_task(db, current_user.id, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{task_id}/complete", response_model=TaskPublic, summary="Завершить задачу")
async def complete_task(task_id: int, current_user: CurrentUser, db: DbSession) -> TaskPublic:
    return await task_service.complete_task(db, current_user.id, task_id)


@router.post("/{task_id}/reopen", response_model=TaskPublic, summary="Вернуть задачу в работу")
async def reopen_task(task_id: int, current_user: CurrentUser, db: DbSession) -> TaskPublic:
    return await task_service.reopen_task(db, current_user.id, task_id)
