from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.core.utils import utcnow
from app.models import DEFAULT_COLUMNS, Board, ColumnModel, User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserPublic, UserUpdate

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id),
        user=UserPublic.model_validate(user),
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация пользователя",
)
async def register(payload: RegisterRequest, db: DbSession) -> TokenResponse:
    existing = (
        await db.execute(select(User.id).where(User.email == payload.email))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Этот email уже используется"
        )

    now = utcnow()
    user = User(
        name=payload.name,
        email=payload.email,
        password=hash_password(payload.password),
        created_at=now,
    )
    db.add(user)
    try:
        await db.flush()
        board = Board(user_id=user.id, name="Мой поиск работы", created_at=now)
        db.add(board)
        await db.flush()
        for column_name, position in DEFAULT_COLUMNS:
            db.add(ColumnModel(board_id=board.id, name=column_name, position=position))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Этот email уже используется"
        ) from exc

    return _token_response(user)


@router.post("/login", response_model=TokenResponse, summary="Вход в систему")
@limiter.limit(settings.login_rate_limit)
async def login(request: Request, payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Не удалось войти. Проверьте email и пароль.",
        )
    return _token_response(user)


@router.get("/me", response_model=UserPublic, summary="Текущий пользователь")
async def get_me(current_user: CurrentUser) -> UserPublic:
    return UserPublic.model_validate(current_user)


@router.patch("/me", response_model=UserPublic, summary="Изменение имени пользователя")
async def update_me(payload: UserUpdate, current_user: CurrentUser, db: DbSession) -> UserPublic:
    current_user.name = payload.name
    await db.commit()
    await db.refresh(current_user)
    return UserPublic.model_validate(current_user)
