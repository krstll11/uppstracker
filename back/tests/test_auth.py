from sqlalchemy import select

from app.main import app
from app.models import DEFAULT_COLUMNS, User
from tests.helpers import auth, get_board, register_user


async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_register_creates_board_with_default_columns(client):
    token, user = await register_user(client, name="Игорь Сечин", email="Igor@Example.com")
    assert user["name"] == "Игорь Сечин"
    assert user["email"] == "igor@example.com"
    assert "password" not in user

    board = await get_board(client, token)
    assert board["name"] == "Мой поиск работы"
    assert [column["name"] for column in board["columns"]] == [name for name, _ in DEFAULT_COLUMNS]
    assert [column["position"] for column in board["columns"]] == list(range(7))

    me = await client.get("/auth/me", headers=auth(token))
    assert me.status_code == 200
    assert me.json()["email"] == "igor@example.com"


async def test_register_validation_and_duplicate_email(client):
    await register_user(client, email="taken@example.com")

    duplicate = await client.post(
        "/auth/register",
        json={"name": "Другой", "email": "TAKEN@example.com", "password": "password123"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Этот email уже используется"

    short_password = await client.post(
        "/auth/register",
        json={"name": "Иван", "email": "new@example.com", "password": "short"},
    )
    assert short_password.status_code == 422
    assert short_password.json()["detail"] == "Слишком короткое значение"

    bad_email = await client.post(
        "/auth/register",
        json={"name": "Иван", "email": "not-an-email", "password": "password123"},
    )
    assert bad_email.status_code == 422

    empty_name = await client.post(
        "/auth/register",
        json={"name": "   ", "email": "new2@example.com", "password": "password123"},
    )
    assert empty_name.status_code == 422


async def test_login_profile_and_password_is_hashed(client, db_session):
    token, user = await register_user(client, email="login@example.com", password="supersecret1")

    wrong = await client.post(
        "/auth/login", json={"email": "login@example.com", "password": "wrongpass1"}
    )
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "Не удалось войти. Проверьте email и пароль."

    unknown = await client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "supersecret1"}
    )
    assert unknown.status_code == 401

    ok = await client.post(
        "/auth/login", json={"email": "LOGIN@example.com", "password": "supersecret1"}
    )
    assert ok.status_code == 200
    login_token = ok.json()["access_token"]
    assert login_token

    stored = (
        await db_session.execute(select(User).where(User.email == "login@example.com"))
    ).scalar_one()
    assert stored.password != "supersecret1"
    assert stored.password.startswith("$2")

    updated = await client.patch("/auth/me", json={"name": "Новое Имя"}, headers=auth(token))
    assert updated.status_code == 200
    assert updated.json()["name"] == "Новое Имя"
    assert updated.json()["email"] == "login@example.com"

    invalid = await client.patch("/auth/me", json={"name": " "}, headers=auth(token))
    assert invalid.status_code == 422

    me = await client.get("/auth/me", headers=auth(login_token))
    assert me.json()["name"] == "Новое Имя"


async def test_protected_routes_require_valid_token(client):
    no_token = await client.get("/auth/me")
    assert no_token.status_code == 401

    bad_token = await client.get("/auth/me", headers=auth("not-a-jwt"))
    assert bad_token.status_code == 401
    assert bad_token.json()["detail"] == "Недействительный или истёкший токен"

    for method, path in [
        ("get", "/board"),
        ("get", "/cards"),
        ("get", "/contacts"),
        ("get", "/notes"),
        ("get", "/tasks"),
        ("get", "/notifications"),
        ("get", "/dashboard"),
    ]:
        response = await getattr(client, method)(path)
        assert response.status_code == 401, path


async def test_login_rate_limit(client):
    await register_user(client, email="rate@example.com", password="password123")
    storage = app.state.limiter._limiter.storage
    storage.reset()

    payload = {"email": "rate@example.com", "password": "wrong-password"}
    for _ in range(5):
        response = await client.post("/auth/login", json=payload)
        assert response.status_code == 401

    blocked = await client.post("/auth/login", json=payload)
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "Слишком много попыток. Попробуйте ещё раз через минуту."
    storage.reset()
