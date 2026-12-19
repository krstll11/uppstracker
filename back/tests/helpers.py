from typing import Any


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register_user(
    client,
    email: str = "user@example.com",
    name: str = "Иван Пользователь",
    password: str = "password123",
) -> tuple[str, dict[str, Any]]:
    response = await client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert response.status_code == 201, response.text
    data = response.json()
    return data["access_token"], data["user"]


async def get_board(client, token: str) -> dict[str, Any]:
    response = await client.get("/board", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


async def create_card(client, token: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": "Product designer",
        "company_name": "Яндекс",
    }
    payload.update(overrides)
    response = await client.post("/cards", json=payload, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()


async def create_task(client, token: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"name": "Обновить портфолио"}
    payload.update(overrides)
    response = await client.post("/tasks", json=payload, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()


async def create_contact(client, token: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": "Анна Смирнова",
        "company": "Яндекс",
        "position": "HR",
        "contact_type": "telegram",
        "contact_value": "@anna_hr",
    }
    payload.update(overrides)
    response = await client.post("/contacts", json=payload, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()


async def create_note(client, token: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": "Подготовка к интервью",
        "description": "Повторить вопросы о процессах и ожиданиях.",
    }
    payload.update(overrides)
    response = await client.post("/notes", json=payload, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()
