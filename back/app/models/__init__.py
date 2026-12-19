from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.utils import utcnow
from app.db.base import Base

TASK_STATUS_ACTIVE_ID = 1
TASK_STATUS_COMPLETED_ID = 2
TASK_STATUSES = (
    (TASK_STATUS_ACTIVE_ID, "Активная"),
    (TASK_STATUS_COMPLETED_ID, "Завершённая"),
)

NOTIFICATION_TYPE_TASK_ID = 1
NOTIFICATION_TYPE_CARD_ID = 2
NOTIFICATION_TYPES = (
    (NOTIFICATION_TYPE_TASK_ID, "Для задачи"),
    (NOTIFICATION_TYPE_CARD_ID, "Для карточки вакансии"),
)

DEFAULT_COLUMNS = (
    ("Запланирован отклик", 0),
    ("Отклик отправлен", 1),
    ("Ожидание ответа", 2),
    ("Собеседование", 3),
    ("Тестовое задание", 4),
    ("Предложение о работе", 5),
    ("Отказ", 6),
)
APPLIED_COLUMN_NAME = "Отклик отправлен"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), default=utcnow
    )

    board: Mapped[Board | None] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Board(Base):
    __tablename__ = "boards"
    __table_args__ = (UniqueConstraint("user_id", name="uq_boards_user_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Мой поиск работы")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), default=utcnow
    )

    user: Mapped[User] = relationship(back_populates="board")
    columns: Mapped[list[ColumnModel]] = relationship(
        back_populates="board",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ColumnModel.position",
    )


class ColumnModel(Base):
    __tablename__ = "columns"
    __table_args__ = (
        UniqueConstraint("board_id", "position", name="uq_columns_board_position"),
        Index("ix_columns_board_id", "board_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    board_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("boards.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    position: Mapped[int] = mapped_column(BigInteger, nullable=False)
    wip_limit: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    board: Mapped[Board] = relationship(back_populates="columns")
    cards: Mapped[list[Card]] = relationship(back_populates="column", passive_deletes=True)


class Card(Base):
    __tablename__ = "cards"
    __table_args__ = (
        Index("ix_cards_column_archived", "column_id", "is_archived"),
        Index("ix_cards_due_at", "due_at"),
        Index("ix_cards_created_at", "created_at"),
        Index("ix_cards_applied_at", "applied_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    column_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("columns.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    salary: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        default=utcnow,
        onupdate=utcnow,
    )
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_archived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    work_format: Mapped[str | None] = mapped_column(String(20), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    column: Mapped[ColumnModel] = relationship(back_populates="cards")
    contacts: Mapped[list[Contact]] = relationship(
        secondary="card_contacts", back_populates="cards"
    )
    tasks: Mapped[list[Task]] = relationship(back_populates="card", passive_deletes=True)
    notes: Mapped[list[Note]] = relationship(back_populates="card", passive_deletes=True)
    notifications: Mapped[list[Notification]] = relationship(
        back_populates="card", passive_deletes=True
    )


class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (Index("ix_contacts_user_id", "user_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    position: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_type: Mapped[str] = mapped_column(String(30), nullable=False, default="telegram")
    contact_value: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        default=utcnow,
        onupdate=utcnow,
    )

    cards: Mapped[list[Card]] = relationship(secondary="card_contacts", back_populates="contacts")


# Ассоциативная таблица many-to-many (relationship secondary="card_contacts")
card_contacts = Table(
    "card_contacts",
    Base.metadata,
    Column("card_id", BigInteger, ForeignKey("cards.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "contact_id", BigInteger, ForeignKey("contacts.id", ondelete="CASCADE"), primary_key=True
    ),
)


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        Index("ix_notes_user_id", "user_id"),
        Index("ix_notes_card_id", "card_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    card_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("cards.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        default=utcnow,
        onupdate=utcnow,
    )

    card: Mapped[Card | None] = relationship(back_populates="notes")


class TaskStatus(Base):
    __tablename__ = "task_statuses"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_user_status_due", "user_id", "status_id", "due_at"),
        Index("ix_tasks_card_id", "card_id"),
        Index("ix_tasks_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    card_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("cards.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("task_statuses.id", ondelete="RESTRICT"), nullable=False
    )
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        default=utcnow,
        onupdate=utcnow,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    card: Mapped[Card | None] = relationship(back_populates="tasks")
    status: Mapped[TaskStatus] = relationship(lazy="joined")
    notifications: Mapped[list[Notification]] = relationship(
        back_populates="task", passive_deletes=True
    )

    @property
    def status_name(self) -> str:
        return self.status.name if self.status is not None else ""

    @property
    def is_completed(self) -> bool:
        return self.status_id == TASK_STATUS_COMPLETED_ID

    @property
    def is_overdue(self) -> bool:
        return (
            self.status_id == TASK_STATUS_ACTIVE_ID
            and self.due_at is not None
            and self.due_at < utcnow()
        )


class NotificationType(Base):
    __tablename__ = "notification_type"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(card_id, task_id) = 1", name="ck_notifications_single_target"
        ),
        Index(
            "uq_notifications_task_moment",
            "task_id",
            "type_id",
            "remind_at",
            unique=True,
            postgresql_where=text("task_id IS NOT NULL"),
        ),
        Index(
            "uq_notifications_card_moment",
            "card_id",
            "type_id",
            "remind_at",
            unique=True,
            postgresql_where=text("card_id IS NOT NULL"),
        ),
        Index("ix_notifications_user_read", "user_id", "is_read"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    card_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("cards.id", ondelete="CASCADE"), nullable=True
    )
    task_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=True
    )
    type_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("notification_type.id", ondelete="RESTRICT"), nullable=False
    )
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    task: Mapped[Task | None] = relationship(back_populates="notifications")
    card: Mapped[Card | None] = relationship(back_populates="notifications")
    notification_type: Mapped[NotificationType] = relationship(lazy="joined")


__all__ = [
    "APPLIED_COLUMN_NAME",
    "Base",
    "Board",
    "Card",
    "ColumnModel",
    "Contact",
    "DEFAULT_COLUMNS",
    "Note",
    "Notification",
    "NotificationType",
    "NOTIFICATION_TYPES",
    "NOTIFICATION_TYPE_CARD_ID",
    "NOTIFICATION_TYPE_TASK_ID",
    "TASK_STATUSES",
    "TASK_STATUS_ACTIVE_ID",
    "TASK_STATUS_COMPLETED_ID",
    "Task",
    "TaskStatus",
    "User",
    "card_contacts",
]
