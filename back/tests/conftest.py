import os

from dotenv import load_dotenv

# Читает back/.env (TEST_DATABASE_URL, пароль PostgreSQL) и не перетирает уже заданные переменные
load_dotenv()
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/jobflow_test"
)
os.environ["SECRET_KEY"] = "test-secret-key-for-jobflow-tests-only"
os.environ["LOGIN_RATE_LIMIT"] = "5/minute"
os.environ["SCHEDULER_ENABLED"] = "false"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["ENVIRONMENT"] = "test"

import httpx  # noqa: E402
import pytest_asyncio  # noqa: E402

import app.models  # noqa: E402, F401
from app.db.base import Base  # noqa: E402
from app.db.seed import seed_reference_data  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def prepare_database():
    """Перед каждым тестом создаёт чистую схему в тестовой БД и справочники."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with SessionLocal() as session:
        await seed_reference_data(session)
    yield


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test/api/v1") as http_client:
        yield http_client


@pytest_asyncio.fixture
async def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        await session.rollback()
        await session.close()
