# JobFlow Backend

FastAPI + SQLAlchemy 2 (async) + PostgreSQL + Alembic. Полное описание проекта, переменных окружения, API и бизнес-правил — в [корневом README](../README.md).

## Быстрый запуск

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env   # укажите DATABASE_URL, TEST_DATABASE_URL и SECRET_KEY
alembic upgrade head
python -m app.scripts.seed_demo
uvicorn app.main:app --host 127.0.0.1 --port 8010
```

- Swagger UI: http://127.0.0.1:8010/docs
- ReDoc: http://127.0.0.1:8010/redoc
- Health: http://127.0.0.1:8010/api/v1/health
- Демо-аккаунт: `demo@jobflow.ru` / `demo12345`

## Тесты и линтер

```powershell
$env:PYTHONUTF8='1'
.\.venv\Scripts\pytest.exe -q
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\ruff.exe format --check app tests
```

Тесты используют базу из `TEST_DATABASE_URL` (по умолчанию `jobflow_test`) и перед каждым тестом пересоздают схему. Убедитесь, что база создана и в `.env` указан корректный пароль.

## Миграции

```powershell
alembic upgrade head
alembic downgrade -1
alembic revision --autogenerate -m "description"
```

Начальная миграция `alembic/versions/0001_initial_schema.py` создаёт 11 таблиц, индексы, ограничения и заполняет справочники `task_statuses` и `notification_type`.

## Структура

- `app/api` — роутеры и зависимости (JWT);
- `app/core` — конфигурация, безопасность, rate limit, обработчики ошибок;
- `app/db` — engine, фабрика сессий, справочники;
- `app/models` — ORM-модели;
- `app/schemas` — Pydantic-схемы;
- `app/services` — бизнес-логика: доступ, вакансии, контакты, заметки, задачи, уведомления, дашборд;
- `app/scripts/seed_demo.py` — демонстрационные данные;
- `tests/` — интеграционные тесты API на PostgreSQL.
