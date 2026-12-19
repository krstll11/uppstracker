from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

from app.core.utils import ensure_utc

# ---------------------------------------------------------------------------
# Базовые типы и валидаторы
# ---------------------------------------------------------------------------


def _empty_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _validate_url(value: str | None) -> str | None:
    cleaned = _empty_to_none(value)
    if cleaned is None:
        return None
    if len(cleaned) > 1000:
        raise ValueError("Ссылка слишком длинная")
    if not re.match(r"^https?://", cleaned, flags=re.IGNORECASE):
        raise ValueError("Ссылка должна начинаться с http:// или https://")
    return cleaned


def _validate_password_bytes(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Пароль не должен превышать 72 байта")
    return value


Name100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Name150 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Title200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Company200 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Position200 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Contact300 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
DescriptionText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]
PasswordStr = Annotated[str, Field(min_length=8, max_length=128)]

WorkFormat = Literal["office", "remote", "hybrid"]
ContactChannel = Literal["telegram", "email", "phone", "other"]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


# ---------------------------------------------------------------------------
# Пользователи и авторизация


class UserPublic(ORMModel):
    id: int
    name: str
    email: EmailStr
    created_at: datetime


class RegisterRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Name100
    email: EmailStr
    password: PasswordStr

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def check_password_bytes(cls, value: str) -> str:
        return _validate_password_bytes(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    password: Annotated[str, Field(min_length=1, max_length=128)]

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.lower()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class UserUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Name100


# ---------------------------------------------------------------------------
# Доска и колонки


class ColumnPublic(ORMModel):
    id: int
    name: str
    position: int
    wip_limit: int | None = None


class BoardPublic(ORMModel):
    id: int
    name: str
    created_at: datetime
    columns: list[ColumnPublic]


# ---------------------------------------------------------------------------
# Краткие сущности


class CardBrief(ORMModel):
    id: int
    title: str
    company_name: str
    is_archived: bool = False


# ---------------------------------------------------------------------------
# Контакты


class ContactShort(ORMModel):
    id: int
    name: str
    company: str | None = None
    position: str | None = None
    contact_type: str
    contact_value: str


class ContactPublic(ContactShort):
    created_at: datetime
    updated_at: datetime
    cards: list[CardBrief] = []


class ContactCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Name150
    company: Company200 | None = None
    position: Position200 | None = None
    contact_type: ContactChannel = "telegram"
    contact_value: Contact300
    card_id: int | None = None

    @field_validator("company", "position")
    @classmethod
    def empty_optional(cls, value: str | None) -> str | None:
        return _empty_to_none(value)


class ContactUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Name150 | None = None
    company: Company200 | None = None
    position: Position200 | None = None
    contact_type: ContactChannel | None = None
    contact_value: Contact300 | None = None
    card_id: int | None = None

    @field_validator("company", "position")
    @classmethod
    def empty_optional(cls, value: str | None) -> str | None:
        return _empty_to_none(value)


# ---------------------------------------------------------------------------
# Задачи


class TaskPublic(ORMModel):
    id: int
    card_id: int | None = None
    name: str
    description: str | None = None
    status_id: int
    status_name: str
    due_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    card: CardBrief | None = None
    is_overdue: bool
    is_completed: bool


class TaskCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Title200
    description: DescriptionText | None = None
    due_at: datetime | None = None
    card_id: int | None = None

    @field_validator("description")
    @classmethod
    def empty_description(cls, value: str | None) -> str | None:
        return _empty_to_none(value)

    @field_validator("due_at")
    @classmethod
    def normalize_due(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value)


class TaskUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Title200 | None = None
    description: DescriptionText | None = None
    due_at: datetime | None = None
    card_id: int | None = None

    @field_validator("description")
    @classmethod
    def empty_description(cls, value: str | None) -> str | None:
        return _empty_to_none(value)

    @field_validator("due_at")
    @classmethod
    def normalize_due(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value)


class TaskCounts(BaseModel):
    all: int = 0
    active: int = 0
    overdue: int = 0
    completed: int = 0


class TaskListResponse(BaseModel):
    items: list[TaskPublic]
    counts: TaskCounts


# ---------------------------------------------------------------------------
# Заметки


class NotePublic(ORMModel):
    id: int
    card_id: int | None = None
    title: str
    description: str
    created_at: datetime
    updated_at: datetime
    card: CardBrief | None = None


class NoteCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: Title200
    description: NoteText
    card_id: int | None = None


class NoteUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: Title200 | None = None
    description: NoteText | None = None
    card_id: int | None = None


# ---------------------------------------------------------------------------
# Карточки вакансий


class CardContactInline(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Name150
    company: Company200 | None = None
    position: Position200 | None = None
    contact_type: ContactChannel = "telegram"
    contact_value: Contact300

    @field_validator("company", "position")
    @classmethod
    def empty_optional(cls, value: str | None) -> str | None:
        return _empty_to_none(value)


class CardList(ORMModel):
    id: int
    column_id: int
    title: str
    company_name: str
    url: str | None = None
    salary: Decimal | None = None
    description: str | None = None
    position: int
    due_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    applied_at: datetime | None = None
    is_archived: bool
    work_format: str | None = None
    archived_at: datetime | None = None
    contacts: list[ContactShort] = []


class CardDetail(CardList):
    tasks: list[TaskPublic] = []
    notes: list[NotePublic] = []


class CardCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: Title200
    company_name: Title200
    column_id: int | None = None
    url: str | None = None
    salary: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    description: DescriptionText | None = None
    due_at: datetime | None = None
    applied_at: datetime | None = None
    work_format: WorkFormat | None = None
    contact: CardContactInline | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        return _validate_url(value)

    @field_validator("description")
    @classmethod
    def empty_description(cls, value: str | None) -> str | None:
        return _empty_to_none(value)

    @field_validator("due_at", "applied_at")
    @classmethod
    def normalize_dates(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value)


class CardUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: Title200 | None = None
    company_name: Title200 | None = None
    column_id: int | None = None
    url: str | None = None
    salary: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    description: DescriptionText | None = None
    due_at: datetime | None = None
    applied_at: datetime | None = None
    work_format: WorkFormat | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        return _validate_url(value)

    @field_validator("description")
    @classmethod
    def empty_description(cls, value: str | None) -> str | None:
        return _empty_to_none(value)

    @field_validator("due_at", "applied_at")
    @classmethod
    def normalize_dates(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value)


class CardMoveRequest(BaseModel):
    column_id: int
    position: int | None = Field(default=None, ge=0)


class CardContactLink(BaseModel):
    contact_id: int


# ---------------------------------------------------------------------------
# Уведомления


class NotificationPublic(BaseModel):
    id: int
    kind: Literal["task", "card"]
    type_id: int
    type_name: str
    task_id: int | None = None
    card_id: int | None = None
    target_id: int
    title: str
    context: str
    due_at: datetime | None = None
    remind_at: datetime
    is_read: bool
    stage: Literal["reminder_24h", "due"]
    message: str


class NotificationCounts(BaseModel):
    unread: int = 0
    read: int = 0


class NotificationsResponse(BaseModel):
    items: list[NotificationPublic]
    counts: NotificationCounts


class UnreadCountResponse(BaseModel):
    count: int


# ---------------------------------------------------------------------------
# Дашборд


class StatusCount(BaseModel):
    column_id: int | None = None
    name: str
    position: int
    count: int
    is_archive: bool = False


class DashboardResponse(BaseModel):
    period: Literal["week", "month", "all"]
    period_start: datetime | None = None
    generated_at: datetime
    total_cards: int
    archived_count: int
    applied_count: int
    total_tasks: int
    active_tasks: int
    overdue_tasks: int
    tasks_with_card: int
    tasks_without_card: int
    status_distribution: list[StatusCount]
    archive_count: int
    tasks: list[TaskPublic]
