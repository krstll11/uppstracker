from tests.helpers import (
    auth,
    create_card,
    create_contact,
    create_note,
    register_user,
)


async def test_contacts_crud_links_and_many_to_many(client):
    token, _ = await register_user(client)
    first_card = await create_card(client, token, title="Product designer", company_name="Яндекс")
    second_card = await create_card(client, token, title="UX researcher", company_name="МТС")

    created = await create_contact(
        client,
        token,
        name="Анна Смирнова",
        company="Яндекс",
        position="HR",
        contact_type="telegram",
        contact_value="@anna_hr",
    )
    assert created["cards"] == []

    updated = await client.patch(
        f"/contacts/{created['id']}",
        json={
            "position": "Lead HR",
            "contact_type": "email",
            "contact_value": "anna@example.com",
            "card_id": first_card["id"],
        },
        headers=auth(token),
    )
    assert updated.status_code == 200, updated.text
    data = updated.json()
    assert data["position"] == "Lead HR"
    assert data["contact_type"] == "email"
    assert data["contact_value"] == "anna@example.com"
    assert [item["id"] for item in data["cards"]] == [first_card["id"]]

    # Контакт виден в карточке вакансии
    card_detail = await client.get(f"/cards/{first_card['id']}", headers=auth(token))
    assert [item["id"] for item in card_detail.json()["contacts"]] == [created["id"]]

    # Привязка существующего контакта ко второй вакансии (many-to-many)
    linked = await client.post(
        f"/cards/{second_card['id']}/contacts",
        json={"contact_id": created["id"]},
        headers=auth(token),
    )
    assert linked.status_code == 200
    assert {item["id"] for item in linked.json()["contacts"]} == {created["id"]}

    contacts = (await client.get("/contacts", headers=auth(token))).json()
    assert {item["id"] for item in contacts[0]["cards"]} == {
        first_card["id"],
        second_card["id"],
    }

    # Повторная привязка идемпотентна
    again = await client.post(
        f"/cards/{second_card['id']}/contacts",
        json={"contact_id": created["id"]},
        headers=auth(token),
    )
    assert again.status_code == 200

    # Поиск и фильтры
    found = await client.get("/contacts", params={"search": "lead"}, headers=auth(token))
    assert [item["id"] for item in found.json()] == [created["id"]]
    linked_only = await client.get("/contacts", params={"linked": "linked"}, headers=auth(token))
    assert len(linked_only.json()) == 1
    unlinked_only = await client.get(
        "/contacts", params={"linked": "unlinked"}, headers=auth(token)
    )
    assert unlinked_only.json() == []

    # Отвязка от второй вакансии
    unlinked = await client.delete(
        f"/cards/{second_card['id']}/contacts/{created['id']}", headers=auth(token)
    )
    assert unlinked.status_code == 200
    assert unlinked.json()["contacts"] == []
    contact_after = (await client.get("/contacts", headers=auth(token))).json()[0]
    assert [item["id"] for item in contact_after["cards"]] == [first_card["id"]]

    # PATCH с card_id=null отвязывает от всех вакансий
    cleared = await client.patch(
        f"/contacts/{created['id']}", json={"card_id": None}, headers=auth(token)
    )
    assert cleared.status_code == 200
    assert cleared.json()["cards"] == []

    # Удаление контакта из карточки удаляет сам контакт, но не вакансию
    recreated = await create_contact(
        client,
        token,
        name="Мария",
        company="Ozon",
        contact_value="@masha_ozon",
        card_id=second_card["id"],
    )
    await client.delete(f"/contacts/{recreated['id']}", headers=auth(token))
    card_after = await client.get(f"/cards/{second_card['id']}", headers=auth(token))
    assert card_after.status_code == 200
    assert card_after.json()["contacts"] == []

    errors = [
        {"name": " "},
        {"contact_value": "  "},
        {"contact_type": "pigeon"},
    ]
    for payload in errors:
        response = await client.patch(
            f"/contacts/{created['id']}", json=payload, headers=auth(token)
        )
        assert response.status_code == 422, payload

    missing_card = await client.patch(
        f"/contacts/{created['id']}", json={"card_id": 999999}, headers=auth(token)
    )
    assert missing_card.status_code == 404

    not_found = await client.post(
        "/contacts",
        json={
            "name": "Иван",
            "contact_type": "phone",
            "contact_value": "+79990000000",
            "card_id": 999999,
        },
        headers=auth(token),
    )
    assert not_found.status_code == 404


async def test_contacts_isolated_between_users(client):
    token_a, _ = await register_user(client, email="ca@example.com")
    token_b, _ = await register_user(client, email="cb@example.com")
    card_a = await create_card(client, token_a)
    contact_a = await create_contact(client, token_a, card_id=card_a["id"])
    card_b = await create_card(client, token_b, title="B", company_name="B")

    assert (await client.get("/contacts", headers=auth(token_b))).json() == []
    for method, path, payload in [
        ("patch", f"/contacts/{contact_a['id']}", {"name": "Взлом"}),
        ("delete", f"/contacts/{contact_a['id']}", None),
        ("post", f"/cards/{card_b['id']}/contacts", {"contact_id": contact_a["id"]}),
        ("delete", f"/cards/{card_b['id']}/contacts/{contact_a['id']}", None),
    ]:
        kwargs = {"headers": auth(token_b)}
        if payload is not None:
            kwargs["json"] = payload
        response = await getattr(client, method)(path, **kwargs)
        if (
            path.endswith(f"/contacts/{contact_a['id']}")
            and method == "delete"
            and "/cards/" in path
        ):
            # Чужая карточка/контакт не раскрываются: 404
            assert response.status_code == 404, (path, response.text)
        else:
            assert response.status_code == 404, (path, response.text)

    cannot_link_foreign_card = await client.post(
        "/contacts",
        json={
            "name": "Чужой",
            "contact_type": "email",
            "contact_value": "x@example.com",
            "card_id": card_a["id"],
        },
        headers=auth(token_b),
    )
    assert cannot_link_foreign_card.status_code == 404

    # Владелец не пострадал
    still = (await client.get("/contacts", headers=auth(token_a))).json()
    assert still[0]["name"] == "Анна Смирнова"


async def test_notes_crud_filters_and_links(client):
    token, _ = await register_user(client)
    card = await create_card(client, token, title="Product designer", company_name="Яндекс")
    second_card = await create_card(client, token, title="UX researcher", company_name="МТС")

    standalone = await create_note(client, token)
    assert standalone["card_id"] is None
    assert standalone["card"] is None

    linked = await create_note(
        client,
        token,
        title="Переписка с Анной",
        description="Анна прислала тестовое задание. Разговор с лидом после проверки.",
        card_id=card["id"],
    )
    assert linked["card_id"] == card["id"]
    assert linked["card"]["id"] == card["id"]
    assert linked["card"]["title"] == "Product designer"

    # Заметка видна в карточке вакансии
    card_detail = await client.get(f"/cards/{card['id']}", headers=auth(token))
    assert [item["id"] for item in card_detail.json()["notes"]] == [linked["id"]]

    all_notes = (await client.get("/notes", headers=auth(token))).json()
    assert {item["id"] for item in all_notes} == {standalone["id"], linked["id"]}

    search = await client.get("/notes", params={"search": "тестовое"}, headers=auth(token))
    assert [item["id"] for item in search.json()] == [linked["id"]]
    linked_only = await client.get("/notes", params={"linked": "linked"}, headers=auth(token))
    assert [item["id"] for item in linked_only.json()] == [linked["id"]]
    unlinked_only = await client.get("/notes", params={"linked": "unlinked"}, headers=auth(token))
    assert [item["id"] for item in unlinked_only.json()] == [standalone["id"]]

    updated = await client.patch(
        f"/notes/{standalone['id']}",
        json={
            "title": "Вопросы консультанту",
            "description": "Обсудить портфолио.",
            "card_id": second_card["id"],
        },
        headers=auth(token),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["card_id"] == second_card["id"]
    assert updated.json()["card"]["company_name"] == "МТС"

    unlinked = await client.patch(
        f"/notes/{standalone['id']}", json={"card_id": None}, headers=auth(token)
    )
    assert unlinked.status_code == 200
    assert unlinked.json()["card_id"] is None
    assert unlinked.json()["card"] is None

    invalid_payloads = [{"title": ""}, {"description": " "}, {"title": None}]
    for payload in invalid_payloads:
        response = await client.patch(f"/notes/{linked['id']}", json=payload, headers=auth(token))
        assert response.status_code == 422, payload

    missing_card = await client.patch(
        f"/notes/{linked['id']}", json={"card_id": 999999}, headers=auth(token)
    )
    assert missing_card.status_code == 404

    deleted = await client.delete(f"/notes/{linked['id']}", headers=auth(token))
    assert deleted.status_code == 204
    remaining = (await client.get("/notes", headers=auth(token))).json()
    assert [item["id"] for item in remaining] == [standalone["id"]]
    # Карточка осталась без заметки
    card_after = await client.get(f"/cards/{card['id']}", headers=auth(token))
    assert card_after.json()["notes"] == []


async def test_notes_isolated_between_users(client):
    token_a, _ = await register_user(client, email="na@example.com")
    token_b, _ = await register_user(client, email="nb@example.com")
    card_a = await create_card(client, token_a)
    note_a = await create_note(client, token_a, card_id=card_a["id"])
    card_b = await create_card(client, token_b, title="B", company_name="B")

    assert (await client.get("/notes", headers=auth(token_b))).json() == []
    for method, path, payload in [
        ("patch", f"/notes/{note_a['id']}", {"title": "Взлом"}),
        ("delete", f"/notes/{note_a['id']}", None),
    ]:
        kwargs = {"headers": auth(token_b)}
        if payload is not None:
            kwargs["json"] = payload
        response = await getattr(client, method)(path, **kwargs)
        assert response.status_code == 404

    cannot_link_foreign_card = await client.post(
        "/notes",
        json={
            "title": "Чужая заметка",
            "description": "Текст",
            "card_id": card_a["id"],
        },
        headers=auth(token_b),
    )
    assert cannot_link_foreign_card.status_code == 404

    cannot_relink_to_foreign = await client.patch(
        f"/notes/{note_a['id']}", json={"card_id": card_b["id"]}, headers=auth(token_b)
    )
    assert cannot_relink_to_foreign.status_code == 404
