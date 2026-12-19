from datetime import UTC, datetime, timedelta
from decimal import Decimal

from tests.helpers import (
    auth,
    create_card,
    create_contact,
    create_note,
    create_task,
    get_board,
    register_user,
)


def iso(delta: timedelta) -> str:
    return (datetime.now(UTC) + delta).isoformat()


async def test_card_create_detail_filters_and_update(client):
    token, _ = await register_user(client)
    board = await get_board(client, token)
    columns = board["columns"]

    contact_payload = {
        "name": "Анна Смирнова",
        "contact_type": "telegram",
        "contact_value": "@anna_hr",
    }
    card = await create_card(
        client,
        token,
        title="Product designer",
        company_name="Яндекс",
        column_id=columns[3]["id"],
        url="https://hh.ru/vacancy/123",
        salary=180000,
        description="Проектировать сценарии поиска.",
        due_at=iso(timedelta(hours=5)),
        work_format="remote",
        contact=contact_payload,
    )
    assert card["column_id"] == columns[3]["id"]
    assert card["salary"] is not None and Decimal(str(card["salary"])) == Decimal("180000")
    assert card["is_archived"] is False
    assert card["applied_at"] is None
    assert card["contacts"][0]["name"] == "Анна Смирнова"
    assert card["contacts"][0]["company"] == "Яндекс"
    assert card["contacts"][0]["contact_value"] == "@anna_hr"

    second = await create_card(
        client,
        token,
        title="UX researcher",
        company_name="МТС",
        work_format="office",
        due_at=iso(timedelta(days=5)),
    )
    assert second["column_id"] == columns[0]["id"]

    all_cards = await client.get("/cards", headers=auth(token))
    assert all_cards.status_code == 200
    assert [item["id"] for item in all_cards.json()] == [second["id"], card["id"]]

    by_search = await client.get("/cards", params={"search": "ЯНД"}, headers=auth(token))
    assert [item["id"] for item in by_search.json()] == [card["id"]]

    by_company = await client.get("/cards", params={"search": "мтс"}, headers=auth(token))
    assert [item["id"] for item in by_company.json()] == [second["id"]]

    by_format = await client.get("/cards", params={"work_format": "remote"}, headers=auth(token))
    assert [item["id"] for item in by_format.json()] == [card["id"]]

    urgent = await client.get("/cards", params={"urgent": "true"}, headers=auth(token))
    assert [item["id"] for item in urgent.json()] == [card["id"]]

    by_column = await client.get(
        "/cards", params={"column_id": columns[0]["id"]}, headers=auth(token)
    )
    assert [item["id"] for item in by_column.json()] == [second["id"]]

    detail = await client.get(f"/cards/{card['id']}", headers=auth(token))
    assert detail.status_code == 200
    assert detail.json()["title"] == "Product designer"
    assert detail.json()["tasks"] == []
    assert detail.json()["notes"] == []

    updated = await client.patch(
        f"/cards/{card['id']}",
        json={
            "title": "Senior Product designer",
            "company_name": "Яндекс Практикум",
            "salary": None,
            "url": None,
            "due_at": None,
            "description": "Новое описание",
            "work_format": "hybrid",
        },
        headers=auth(token),
    )
    assert updated.status_code == 200, updated.text
    data = updated.json()
    assert data["title"] == "Senior Product designer"
    assert data["company_name"] == "Яндекс Практикум"
    assert data["salary"] is None
    assert data["url"] is None
    assert data["due_at"] is None
    assert data["description"] == "Новое описание"
    assert data["work_format"] == "hybrid"

    invalid_cases = [
        {"title": "   "},
        {"company_name": None},
        {"url": "hh.ru/vacancy/1"},
        {"salary": -10},
        {"salary": "99999999999999"},
        {"work_format": "unknown"},
        {"due_at": "not-a-date"},
    ]
    for payload in invalid_cases:
        response = await client.patch(f"/cards/{card['id']}", json=payload, headers=auth(token))
        assert response.status_code == 422, payload

    invalid_create = await client.post(
        "/cards", json={"title": "Без компании"}, headers=auth(token)
    )
    assert invalid_create.status_code == 422

    missing_column = await client.post(
        "/cards",
        json={"title": "Тест", "company_name": "Тест", "column_id": 999999},
        headers=auth(token),
    )
    assert missing_column.status_code == 404


async def test_move_auto_applied_archive_and_restore(client):
    token, _ = await register_user(client)
    columns = (await get_board(client, token))["columns"]
    planned_id = columns[0]["id"]
    applied_id = columns[1]["id"]
    interview_id = columns[3]["id"]

    card = await create_card(client, token, title="A", company_name="A")
    assert card["applied_at"] is None

    moved = await client.post(
        f"/cards/{card['id']}/move",
        json={"column_id": applied_id},
        headers=auth(token),
    )
    assert moved.status_code == 200, moved.text
    moved_data = moved.json()
    assert moved_data["column_id"] == applied_id
    applied_at = moved_data["applied_at"]
    assert applied_at is not None

    moved_later = await client.post(
        f"/cards/{card['id']}/move",
        json={"column_id": interview_id},
        headers=auth(token),
    )
    assert moved_later.status_code == 200
    assert moved_later.json()["column_id"] == interview_id
    assert moved_later.json()["applied_at"] == applied_at

    # Перемещение в «Отклик отправлен» не перезаписывает уже зафиксированную дату
    moved_again = await client.post(
        f"/cards/{card['id']}/move",
        json={"column_id": applied_id},
        headers=auth(token),
    )
    assert moved_again.json()["applied_at"] == applied_at

    # Создание сразу в колонке «Отклик отправлен» фиксирует отклик
    direct = await create_card(client, token, title="B", company_name="B", column_id=applied_id)
    assert direct["applied_at"] is not None

    # Порядок карточек при перемещении с позицией
    third = await create_card(client, token, title="C", company_name="C")
    await client.post(
        f"/cards/{third['id']}/move",
        json={"column_id": interview_id, "position": 0},
        headers=auth(token),
    )
    in_column = await client.get("/cards", params={"column_id": interview_id}, headers=auth(token))
    assert [item["id"] for item in in_column.json()] == [third["id"]]

    # Перемещение в ту же колонку меняет порядок
    await client.post(
        f"/cards/{card['id']}/move",
        json={"column_id": interview_id, "position": 0},
        headers=auth(token),
    )
    in_column = await client.get("/cards", params={"column_id": interview_id}, headers=auth(token))
    assert [item["id"] for item in in_column.json()] == [card["id"], third["id"]]

    archived = await client.post(f"/cards/{card['id']}/archive", headers=auth(token))
    assert archived.status_code == 200
    assert archived.json()["is_archived"] is True
    assert archived.json()["archived_at"] is not None
    assert archived.json()["column_id"] == interview_id

    active_ids = [item["id"] for item in (await client.get("/cards", headers=auth(token))).json()]
    assert card["id"] not in active_ids
    archive_list = await client.get("/cards", params={"archived": "true"}, headers=auth(token))
    assert [item["id"] for item in archive_list.json()] == [card["id"]]

    cannot_move = await client.post(
        f"/cards/{card['id']}/move",
        json={"column_id": planned_id},
        headers=auth(token),
    )
    assert cannot_move.status_code == 400
    cannot_change_stage = await client.patch(
        f"/cards/{card['id']}", json={"column_id": planned_id}, headers=auth(token)
    )
    assert cannot_change_stage.status_code == 400

    restored = await client.post(f"/cards/{card['id']}/restore", headers=auth(token))
    assert restored.status_code == 200
    restored_data = restored.json()
    assert restored_data["is_archived"] is False
    assert restored_data["archived_at"] is None
    assert restored_data["column_id"] == interview_id
    active_ids = [item["id"] for item in (await client.get("/cards", headers=auth(token))).json()]
    assert card["id"] in active_ids

    # Идемпотентность архивации/восстановления
    assert (
        await client.post(f"/cards/{card['id']}/restore", headers=auth(token))
    ).status_code == 200
    assert (
        await client.post(f"/cards/{card['id']}/archive", headers=auth(token))
    ).status_code == 200
    assert (
        await client.post(f"/cards/{card['id']}/archive", headers=auth(token))
    ).status_code == 200


async def test_cards_isolated_between_users(client):
    token_a, _ = await register_user(client, email="a@example.com")
    token_b, _ = await register_user(client, email="b@example.com")
    columns_a = (await get_board(client, token_a))["columns"]
    columns_b = (await get_board(client, token_b))["columns"]

    card_a = await create_card(
        client, token_a, title="Секретная вакансия", company_name="Компания A"
    )
    contact_a = await create_contact(client, token_a)
    card_b = await create_card(client, token_b, title="Вакансия B", company_name="Компания B")

    assert (await client.get("/cards", headers=auth(token_b))).json()[0]["id"] == card_b["id"]
    assert len((await client.get("/cards", headers=auth(token_b))).json()) == 1

    forbidden_requests = [
        ("get", f"/cards/{card_a['id']}", None),
        ("patch", f"/cards/{card_a['id']}", {"title": "Взлом"}),
        ("delete", f"/cards/{card_a['id']}", None),
        ("post", f"/cards/{card_a['id']}/move", {"column_id": columns_b[0]["id"]}),
        ("post", f"/cards/{card_a['id']}/archive", None),
        ("post", f"/cards/{card_a['id']}/restore", None),
        ("post", f"/cards/{card_a['id']}/contacts", {"contact_id": contact_a["id"]}),
        ("delete", f"/cards/{card_a['id']}/contacts/{contact_a['id']}", None),
    ]
    for method, path, payload in forbidden_requests:
        kwargs = {"headers": auth(token_b)}
        if payload is not None:
            kwargs["json"] = payload
        response = await getattr(client, method)(path, **kwargs)
        assert response.status_code == 404, (method, path, response.text)

    # Нельзя создать карточку в чужой колонке или привязать чужой контакт
    in_foreign_column = await client.post(
        "/cards",
        json={"title": "X", "company_name": "Y", "column_id": columns_a[0]["id"]},
        headers=auth(token_b),
    )
    assert in_foreign_column.status_code == 404

    link_foreign_contact = await client.post(
        f"/cards/{card_b['id']}/contacts",
        json={"contact_id": contact_a["id"]},
        headers=auth(token_b),
    )
    assert link_foreign_contact.status_code == 404

    # Данные владельца не изменились
    still_there = await client.get(f"/cards/{card_a['id']}", headers=auth(token_a))
    assert still_there.status_code == 200
    assert still_there.json()["title"] == "Секретная вакансия"
    assert columns_a[0]["id"] != columns_b[0]["id"]


async def test_delete_card_keeps_contacts_notes_tasks_and_cleans_links(client):
    token, _ = await register_user(client)
    card = await create_card(
        client,
        token,
        title="Исчезнувшая",
        company_name="Компания",
        due_at=iso(timedelta(hours=5)),
    )
    second_card = await create_card(client, token, title="Вторая", company_name="Компания")

    contact = await create_contact(client, token, card_id=card["id"])
    assert [item["id"] for item in contact["cards"]] == [card["id"]]
    link_second = await client.post(
        f"/cards/{second_card['id']}/contacts",
        json={"contact_id": contact["id"]},
        headers=auth(token),
    )
    assert link_second.status_code == 200
    assert {item["id"] for item in link_second.json()["contacts"]} == {contact["id"]}

    task = await create_task(
        client,
        token,
        name="Позвонить рекрутеру",
        card_id=card["id"],
        due_at=iso(timedelta(hours=5)),
    )
    note = await create_note(
        client, token, title="Заметка о вакансии", description="Текст", card_id=card["id"]
    )

    # У карточки есть уведомление о событии, у задачи — уведомления о сроке
    notifications = (await client.get("/notifications", headers=auth(token))).json()["items"]
    assert any(item["kind"] == "card" and item["card_id"] == card["id"] for item in notifications)
    task_notifications = [
        item for item in notifications if item["kind"] == "task" and item["task_id"] == task["id"]
    ]
    assert task_notifications

    deleted = await client.delete(f"/cards/{card['id']}", headers=auth(token))
    assert deleted.status_code == 204
    assert (await client.get(f"/cards/{card['id']}", headers=auth(token))).status_code == 404

    # Контакт остаётся, связь с удалённой карточкой исчезает, связь со второй карточкой сохраняется
    contact_after = await client.get("/contacts", params={"search": "Анна"}, headers=auth(token))
    assert contact_after.status_code == 200
    assert [item["id"] for item in contact_after.json()[0]["cards"]] == [second_card["id"]]

    # Задача и заметка остаются, card_id становится NULL
    task_after = await client.get(f"/tasks/{task['id']}", headers=auth(token))
    assert task_after.status_code == 200
    assert task_after.json()["card_id"] is None
    assert task_after.json()["card"] is None

    notes_after = (await client.get("/notes", headers=auth(token))).json()
    kept_note = next(item for item in notes_after if item["id"] == note["id"])
    assert kept_note["card_id"] is None
    assert kept_note["card"] is None

    # Уведомления удалённой карточки удалены, уведомления задачи остались
    notifications_after = (await client.get("/notifications", headers=auth(token))).json()["items"]
    assert not any(
        item["kind"] == "card" and item["card_id"] == card["id"] for item in notifications_after
    )
    assert any(
        item["kind"] == "task" and item["task_id"] == task["id"] for item in notifications_after
    )

    # Удаление контакта не удаляет карточку
    removed_contact = await client.delete(f"/contacts/{contact['id']}", headers=auth(token))
    assert removed_contact.status_code == 204
    second_after = await client.get(f"/cards/{second_card['id']}", headers=auth(token))
    assert second_after.status_code == 200
    assert second_after.json()["contacts"] == []
