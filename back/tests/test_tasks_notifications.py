from datetime import UTC, datetime, timedelta

from tests.helpers import auth, create_card, create_task, register_user


def iso(delta: timedelta) -> str:
    return (datetime.now(UTC) + delta).isoformat()


def parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def test_tasks_crud_filters_complete_and_reopen(client):
    token, _ = await register_user(client)
    card = await create_card(client, token, title="Product designer", company_name="Яндекс")

    overdue = await create_task(
        client,
        token,
        name="Тестовое задание",
        description="Сделать макет",
        due_at=iso(timedelta(hours=-2)),
        card_id=card["id"],
    )
    assert overdue["status_id"] == 1
    assert overdue["status_name"] == "Активная"
    assert overdue["is_overdue"] is True
    assert overdue["is_completed"] is False
    assert overdue["card"]["id"] == card["id"]

    active = await create_task(
        client, token, name="Редизайн поиска", due_at=iso(timedelta(hours=5)), card_id=card["id"]
    )
    assert active["is_overdue"] is False

    standalone = await create_task(client, token, name="Обновить портфолио")
    assert standalone["card_id"] is None
    assert standalone["due_at"] is None
    assert standalone["is_overdue"] is False

    listing = await client.get("/tasks", headers=auth(token))
    assert listing.status_code == 200
    data = listing.json()
    assert data["counts"] == {"all": 3, "active": 3, "overdue": 1, "completed": 0}
    # Активные задачи идут по сроку: просроченная, ближайшая, затем без срока
    assert [item["id"] for item in data["items"]] == [
        overdue["id"],
        active["id"],
        standalone["id"],
    ]

    overdue_only = await client.get("/tasks", params={"status": "overdue"}, headers=auth(token))
    assert [item["id"] for item in overdue_only.json()["items"]] == [overdue["id"]]
    assert overdue_only.json()["counts"]["all"] == 3

    search = await client.get("/tasks", params={"search": "портфолио"}, headers=auth(token))
    assert [item["id"] for item in search.json()["items"]] == [standalone["id"]]
    assert search.json()["counts"] == {"all": 1, "active": 1, "overdue": 0, "completed": 0}

    linked = await client.get("/tasks", params={"linked": "linked"}, headers=auth(token))
    assert {item["id"] for item in linked.json()["items"]} == {overdue["id"], active["id"]}
    unlinked = await client.get("/tasks", params={"linked": "unlinked"}, headers=auth(token))
    assert [item["id"] for item in unlinked.json()["items"]] == [standalone["id"]]

    by_card = await client.get("/tasks", params={"card_id": card["id"]}, headers=auth(token))
    assert {item["id"] for item in by_card.json()["items"]} == {overdue["id"], active["id"]}

    # Редактирование
    updated = await client.patch(
        f"/tasks/{standalone['id']}",
        json={
            "name": "Собрать портфолио",
            "description": "Добавить два проекта",
            "due_at": iso(timedelta(days=2)),
            "card_id": card["id"],
        },
        headers=auth(token),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Собрать портфолио"
    assert updated.json()["description"] == "Добавить два проекта"
    assert updated.json()["due_at"] is not None
    assert updated.json()["card"]["id"] == card["id"]

    cleared = await client.patch(
        f"/tasks/{standalone['id']}",
        json={"due_at": None, "card_id": None, "description": None},
        headers=auth(token),
    )
    assert cleared.status_code == 200
    assert cleared.json()["due_at"] is None
    assert cleared.json()["card_id"] is None
    assert cleared.json()["card"] is None
    assert cleared.json()["description"] is None

    # Завершение и возврат в работу
    completed = await client.post(f"/tasks/{active['id']}/complete", headers=auth(token))
    assert completed.status_code == 200
    assert completed.json()["status_id"] == 2
    assert completed.json()["status_name"] == "Завершённая"
    assert completed.json()["is_completed"] is True
    assert completed.json()["is_overdue"] is False

    after_complete = (await client.get("/tasks", headers=auth(token))).json()
    assert after_complete["counts"] == {"all": 3, "active": 2, "overdue": 1, "completed": 1}
    assert after_complete["items"][-1]["id"] == active["id"]

    completed_only = await client.get("/tasks", params={"status": "completed"}, headers=auth(token))
    assert [item["id"] for item in completed_only.json()["items"]] == [active["id"]]
    active_only = await client.get("/tasks", params={"status": "active"}, headers=auth(token))
    assert {item["id"] for item in active_only.json()["items"]} == {
        overdue["id"],
        standalone["id"],
    }

    reopened = await client.post(f"/tasks/{active['id']}/reopen", headers=auth(token))
    assert reopened.status_code == 200
    assert reopened.json()["status_id"] == 1
    assert reopened.json()["is_completed"] is False

    # Идемпотентность
    assert (
        await client.post(f"/tasks/{active['id']}/reopen", headers=auth(token))
    ).status_code == 200
    assert (
        await client.post(f"/tasks/{active['id']}/complete", headers=auth(token))
    ).status_code == 200
    assert (
        await client.post(f"/tasks/{active['id']}/complete", headers=auth(token))
    ).status_code == 200

    # Валидация
    for payload in [
        {"name": " "},
        {"name": None},
        {"due_at": "bad-date"},
    ]:
        response = await client.patch(
            f"/tasks/{standalone['id']}", json=payload, headers=auth(token)
        )
        assert response.status_code == 422, payload

    missing_card = await client.patch(
        f"/tasks/{standalone['id']}", json={"card_id": 999999}, headers=auth(token)
    )
    assert missing_card.status_code == 404

    # Спецсимволы поиска не ломают запрос
    wildcard = await client.get("/tasks", params={"search": "%"}, headers=auth(token))
    assert wildcard.status_code == 200
    assert wildcard.json()["items"] == []

    deleted = await client.delete(f"/tasks/{overdue['id']}", headers=auth(token))
    assert deleted.status_code == 204
    assert (await client.get(f"/tasks/{overdue['id']}", headers=auth(token))).status_code == 404


async def test_tasks_isolated_between_users(client):
    token_a, _ = await register_user(client, email="ta@example.com")
    token_b, _ = await register_user(client, email="tb@example.com")
    card_a = await create_card(client, token_a)
    task_a = await create_task(client, token_a, name="Секретная задача", card_id=card_a["id"])

    assert (await client.get("/tasks", headers=auth(token_b))).json()["items"] == []
    for method, path, payload in [
        ("get", f"/tasks/{task_a['id']}", None),
        ("patch", f"/tasks/{task_a['id']}", {"name": "Взлом"}),
        ("post", f"/tasks/{task_a['id']}/complete", None),
        ("post", f"/tasks/{task_a['id']}/reopen", None),
        ("delete", f"/tasks/{task_a['id']}", None),
    ]:
        kwargs = {"headers": auth(token_b)}
        if payload is not None:
            kwargs["json"] = payload
        response = await getattr(client, method)(path, **kwargs)
        assert response.status_code == 404, (path, response.text)

    cannot_link_foreign = await client.patch(
        f"/tasks/{task_a['id']}", json={"card_id": card_a["id"]}, headers=auth(token_b)
    )
    assert cannot_link_foreign.status_code == 404

    cannot_create_with_foreign_card = await client.post(
        "/tasks", json={"name": "Задача", "card_id": card_a["id"]}, headers=auth(token_b)
    )
    assert cannot_create_with_foreign_card.status_code == 404

    still = await client.get(f"/tasks/{task_a['id']}", headers=auth(token_a))
    assert still.json()["name"] == "Секретная задача"


async def test_notifications_for_tasks_lifecycle(client):
    token, _ = await register_user(client)
    card = await create_card(client, token, title="Product designer", company_name="Яндекс")

    # Срок через 30 часов: уведомлений ещё нет
    far_task = await create_task(
        client, token, name="Далёкая задача", due_at=iso(timedelta(hours=30))
    )
    empty = (await client.get("/notifications", headers=auth(token))).json()
    assert empty["items"] == []
    assert empty["counts"] == {"unread": 0, "read": 0}

    # Срок через 12 часов: появляется одно напоминание за 24 часа
    task = await create_task(
        client, token, name="Тестовое задание", due_at=iso(timedelta(hours=12)), card_id=card["id"]
    )
    listing = (await client.get("/notifications", headers=auth(token))).json()
    task_items = [item for item in listing["items"] if item["kind"] == "task"]
    assert len(task_items) == 1
    item = task_items[0]
    assert item["task_id"] == task["id"]
    assert item["target_id"] == task["id"]
    assert item["card_id"] is None
    assert item["type_name"] == "Для задачи"
    assert item["title"] == "Тестовое задание"
    assert item["context"] == "Яндекс · Product designer"
    assert item["stage"] == "reminder_24h"
    assert item["message"] == "Срок задачи через 24 часа"
    assert item["is_read"] is False

    # Повторные запросы не создают дублей
    listing_again = (await client.get("/notifications", headers=auth(token))).json()
    task_items_again = [it for it in listing_again["items"] if it["kind"] == "task"]
    assert len(task_items_again) == 1
    assert task_items_again[0]["id"] == item["id"]

    # Отметка прочитанным
    read = await client.post(f"/notifications/{item['id']}/read", headers=auth(token))
    assert read.status_code == 200
    assert read.json()["is_read"] is True

    unread_list = (
        await client.get("/notifications", params={"status": "unread"}, headers=auth(token))
    ).json()
    assert [it["id"] for it in unread_list["items"] if it["kind"] == "task"] == []
    read_list = (
        await client.get("/notifications", params={"status": "read"}, headers=auth(token))
    ).json()
    assert [it["id"] for it in read_list["items"] if it["kind"] == "task"] == [item["id"]]
    assert read_list["counts"]["read"] >= 1
    assert (await client.get("/notifications/unread-count", headers=auth(token))).json() == {
        "count": 0
    }

    # Прочитанное уведомление сохраняется при синхронизации
    await client.get("/notifications/unread-count", headers=auth(token))
    read_list_again = (
        await client.get("/notifications", params={"status": "read"}, headers=auth(token))
    ).json()
    assert len([it for it in read_list_again["items"] if it["kind"] == "task"]) == 1

    # Перенос срока на 20 часов: старое уведомление заменяется новым с новым remind_at
    old_remind = parse_dt(item["remind_at"])
    shifted = await client.patch(
        f"/tasks/{task['id']}", json={"due_at": iso(timedelta(hours=20))}, headers=auth(token)
    )
    assert shifted.status_code == 200
    after_shift = (await client.get("/notifications", headers=auth(token))).json()
    shifted_items = [it for it in after_shift["items"] if it["kind"] == "task"]
    assert len(shifted_items) == 1
    assert shifted_items[0]["stage"] == "reminder_24h"
    assert shifted_items[0]["is_read"] is False
    assert parse_dt(shifted_items[0]["remind_at"]) > old_remind
    assert after_shift["counts"]["read"] == 0

    # Перенос срока на 30 часов вперёд удаляет уведомления
    await client.patch(
        f"/tasks/{task['id']}", json={"due_at": iso(timedelta(hours=30))}, headers=auth(token)
    )
    after_far = (await client.get("/notifications", headers=auth(token))).json()
    assert [it for it in after_far["items"] if it["kind"] == "task"] == []

    # Просроченная активная задача: два уведомления (за 24 часа и в момент срока)
    await client.patch(
        f"/tasks/{task['id']}", json={"due_at": iso(timedelta(hours=-3))}, headers=auth(token)
    )
    overdue_items = [
        it
        for it in (await client.get("/notifications", headers=auth(token))).json()["items"]
        if it["kind"] == "task"
    ]
    assert len(overdue_items) == 2
    assert {it["stage"] for it in overdue_items} == {"reminder_24h", "due"}
    assert any(it["message"] == "Срок задачи наступил" for it in overdue_items)
    assert all(it["task_id"] == task["id"] for it in overdue_items)

    # Завершение задачи удаляет все её уведомления
    await client.post(f"/tasks/{task['id']}/complete", headers=auth(token))
    after_complete = (await client.get("/notifications", headers=auth(token))).json()
    assert [it for it in after_complete["items"] if it["kind"] == "task"] == []

    # Возврат в работу возвращает уведомления (срок всё ещё в прошлом)
    await client.post(f"/tasks/{task['id']}/reopen", headers=auth(token))
    after_reopen = (await client.get("/notifications", headers=auth(token))).json()
    assert len([it for it in after_reopen["items"] if it["kind"] == "task"]) == 2

    # Удаление задачи удаляет уведомления
    await client.delete(f"/tasks/{task['id']}", headers=auth(token))
    after_delete = (await client.get("/notifications", headers=auth(token))).json()
    assert [it for it in after_delete["items"] if it["kind"] == "task"] == []
    assert far_task["id"] != task["id"]


async def test_notifications_for_cards_archive_restore_and_read_all(client):
    token, _ = await register_user(client)

    card = await create_card(
        client,
        token,
        title="Product designer",
        company_name="Самокат",
        due_at=iso(timedelta(hours=-2)),
    )
    listing = (await client.get("/notifications", headers=auth(token))).json()
    card_items = [it for it in listing["items"] if it["kind"] == "card"]
    assert len(card_items) == 2
    assert {it["stage"] for it in card_items} == {"reminder_24h", "due"}
    assert all(it["card_id"] == card["id"] for it in card_items)
    assert all(it["type_name"] == "Для карточки вакансии" for it in card_items)
    assert all(it["title"] == "Product designer" for it in card_items)
    assert all(it["context"] == "Самокат" for it in card_items)
    assert {it["message"] for it in card_items} == {
        "Событие по вакансии через 24 часа",
        "Событие по вакансии наступило",
    }

    # Отметить все прочитанными
    unread_before = (await client.get("/notifications/unread-count", headers=auth(token))).json()
    assert unread_before["count"] == 2
    read_all = await client.post("/notifications/read-all", headers=auth(token))
    assert read_all.status_code == 200
    assert read_all.json()["updated"] == 2
    assert (await client.get("/notifications/unread-count", headers=auth(token))).json() == {
        "count": 0
    }

    # Архивирование удаляет уведомления карточки
    await client.post(f"/cards/{card['id']}/archive", headers=auth(token))
    after_archive = (await client.get("/notifications", headers=auth(token))).json()
    assert [it for it in after_archive["items"] if it["kind"] == "card"] == []

    # Восстановление возвращает уведомления (срок события остался в прошлом)
    await client.post(f"/cards/{card['id']}/restore", headers=auth(token))
    after_restore = (await client.get("/notifications", headers=auth(token))).json()
    restored_items = [it for it in after_restore["items"] if it["kind"] == "card"]
    assert len(restored_items) == 2
    assert all(it["is_read"] is False for it in restored_items)

    # Изменение даты события обновляет напоминания
    await client.patch(
        f"/cards/{card['id']}", json={"due_at": iso(timedelta(hours=10))}, headers=auth(token)
    )
    after_patch = (await client.get("/notifications", headers=auth(token))).json()
    patched_items = [it for it in after_patch["items"] if it["kind"] == "card"]
    assert len(patched_items) == 1
    assert patched_items[0]["stage"] == "reminder_24h"

    # Уведомления изолированы между пользователями
    other_token, _ = await register_user(client, email="other-notify@example.com")
    other_list = (await client.get("/notifications", headers=auth(other_token))).json()
    assert other_list["items"] == []
    assert other_list["counts"] == {"unread": 0, "read": 0}

    my_notification_id = patched_items[0]["id"]
    foreign_read = await client.post(
        f"/notifications/{my_notification_id}/read", headers=auth(other_token)
    )
    assert foreign_read.status_code == 404

    # Чтение чужого уведомления не изменило его
    still_unread = (await client.get("/notifications", headers=auth(token))).json()
    assert still_unread["items"][0]["is_read"] is False
