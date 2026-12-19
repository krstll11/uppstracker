from datetime import UTC, datetime, timedelta


def utcnow() -> datetime:
    """Текущее время в UTC (timezone-aware)."""
    return datetime.now(UTC)


def ensure_utc(value: datetime | None) -> datetime | None:
    """Приводит дату к UTC. Наивные даты считаются UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


REMINDER_OFFSET = timedelta(hours=24)
