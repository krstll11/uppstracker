from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.models import Card, Task
from tests.helpers import auth, create_card, create_task, get_board, register_user

DAY = timedelta(days=1)


def iso(delta: timedelta) -> str:
    return (datetime.now(UTC) + delta).isoformat()


async def test_dashboard_metrics_distribution_periods_and_isolation(client, db_session):
    token, _ = await register_user(client, email="dash@example.com")
    columns = (await get_board(client, token))["columns"]
    now = datetime.now(UTC)

    card1 = await create_card(
        client, token, title="C1", company_name="A", column_id=columns[0]["id"]
    )
    card2 = await create_card(
        client, token, title="C2", company_name="B", column_id=columns[1]["id"]
    )
    card3 = await create_card(
        client, token, title="C3", company_name="C", column_id=columns[2]["id"]
    )
    card4 = await create_card(
        client, token, title="C4", company_name="D", column_id=columns[3]["id"]
    )

    task1 = await create_task(
        client, token, name="T1", card_id=card2["id"], due_at=iso(timedelta(hours=-2))
    )
    task2 = await create_task(client, token, name="T2", due_at=iso(timedelta(hours=5)))
    task3 = await create_task(
        client, token, name="T3", card_id=card1["id"], due_at=iso(timedelta(days=3))
    )
    task4 = await create_task(client, token, name="T4", due_at=iso(timedelta(days=-10)))
    await client.post(f"/tasks/{task4['id']}/complete", headers=auth(token))

    # Настраиваем даты создания/отклика/архивации, чтобы проверить периоды «Неделя» и «Месяц»
    await db_session.execute(
        update(Card)
        .where(Card.id == card1["id"])
        .values(created_at=now - 40 * DAY, applied_at=None)
    )
    await db_session.execute(
        update(Card)
        .where(Card.id == card2["id"])
        .values(created_at=now - 10 * DAY, applied_at=now - 10 * DAY)
    )
    await db_session.execute(
        update(Card).where(Card.id == card3["id"]).values(created_at=now, applied_at=now - 3 * DAY)
    )
    await db_session.execute(
        update(Card)
        .where(Card.id == card4["id"])
        .values(
            created_at=now - 40 * DAY,
            applied_at=None,
            is_archived=True,
            archived_at=now - 5 * DAY,
        )
    )
    await db_session.execute(
        update(Task).where(Task.id == task1["id"]).values(created_at=now - 40 * DAY)
    )
    await db_session.execute(
        update(Task).where(Task.id == task2["id"]).values(created_at=now - 10 * DAY)
    )
    await db_session.execute(
        update(Task).where(Task.id == task3["id"]).values(created_at=now - timedelta(hours=1))
    )
    await db_session.execute(
        update(Task).where(Task.id == task4["id"]).values(created_at=now - timedelta(hours=1))
    )
    await db_session.commit()

    # --- Всё время ---
    all_time = await client.get("/dashboard", headers=auth(token))
    assert all_time.status_code == 200, all_time.text
    data = all_time.json()
    assert data["period"] == "all"
    assert data["period_start"] is None
    assert data["total_cards"] == 4
    assert data["archived_count"] == 1
    assert data["archive_count"] == 1
    assert data["applied_count"] == 2
    assert data["total_tasks"] == 4
    assert data["active_tasks"] == 3
    assert data["overdue_tasks"] == 1
    assert data["tasks_with_card"] == 2
    assert data["tasks_without_card"] == 2

    distribution = data["status_distribution"]
    assert [item["name"] for item in distribution] == [column["name"] for column in columns] + [
        "Архив"
    ]
    assert [item["count"] for item in distribution] == [1, 1, 1, 0, 0, 0, 0, 1]
    assert distribution[-1]["is_archive"] is True
    assert sum(item["count"] for item in distribution) == data["total_cards"]
    assert [item["id"] for item in data["tasks"]] == [
        task1["id"],
        task2["id"],
        task3["id"],
        task4["id"],
    ]

    # --- Месяц (последние 30 дней) ---
    month = (await client.get("/dashboard", params={"period": "month"}, headers=auth(token))).json()
    assert month["period"] == "month"
    assert month["period_start"] is not None
    assert month["total_cards"] == 2
    assert month["archived_count"] == 0
    assert month["applied_count"] == 2
    assert month["total_tasks"] == 3
    assert month["active_tasks"] == 2
    assert month["overdue_tasks"] == 0
    assert month["tasks_with_card"] == 1
    assert month["tasks_without_card"] == 2
    assert [item["count"] for item in month["status_distribution"]] == [0, 1, 1, 0, 0, 0, 0, 0]
    assert [item["id"] for item in month["tasks"]] == [task2["id"], task3["id"], task4["id"]]

    # --- Неделя (последние 7 дней) ---
    week = (await client.get("/dashboard", params={"period": "week"}, headers=auth(token))).json()
    assert week["period"] == "week"
    assert week["total_cards"] == 1
    assert week["archived_count"] == 0
    assert week["applied_count"] == 1
    assert week["total_tasks"] == 2
    assert week["active_tasks"] == 1
    assert week["overdue_tasks"] == 0
    assert week["tasks_with_card"] == 1
    assert week["tasks_without_card"] == 1
    assert [item["count"] for item in week["status_distribution"]] == [0, 0, 1, 0, 0, 0, 0, 0]
    assert [item["id"] for item in week["tasks"]] == [task3["id"], task4["id"]]

    # --- Пустой аккаунт ---
    empty_token, _ = await register_user(client, email="empty-dash@example.com")
    empty = (await client.get("/dashboard", headers=auth(empty_token))).json()
    assert empty["total_cards"] == 0
    assert empty["applied_count"] == 0
    assert empty["active_tasks"] == 0
    assert empty["overdue_tasks"] == 0
    assert empty["tasks"] == []
    assert [item["count"] for item in empty["status_distribution"]] == [0, 0, 0, 0, 0, 0, 0, 0]

    # --- Данные второго пользователя не влияют на дашборд первого ---
    await create_card(client, empty_token, title="Чужая", company_name="Чужая")
    await create_task(client, empty_token, name="Чужая задача", due_at=iso(timedelta(hours=-1)))
    empty_after = (await client.get("/dashboard", headers=auth(empty_token))).json()
    assert empty_after["total_cards"] == 1
    assert empty_after["overdue_tasks"] == 1
    owner_after = (await client.get("/dashboard", headers=auth(token))).json()
    assert owner_after["total_cards"] == 4
    assert owner_after["overdue_tasks"] == 1
    assert owner_after["total_tasks"] == 4

    # --- Некорректный период ---
    invalid = await client.get("/dashboard", params={"period": "year"}, headers=auth(token))
    assert invalid.status_code == 422
