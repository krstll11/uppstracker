"""Создаёт демонстрационный аккаунт JobFlow с данными, похожими на макеты из ЧТЗ.

Запуск из папки back:
    .venv\\Scripts\\python.exe -m app.scripts.seed_demo

Данные создаются относительно текущего времени, чтобы в интерфейсе были
«Сегодня», «Просрочено на 1 день» и т. п. Повторный запуск пересоздаёт
демо-аккаунт.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, insert

from app.core.security import hash_password
from app.core.utils import utcnow
from app.db.seed import seed_reference_data
from app.db.session import SessionLocal
from app.models import (
    DEFAULT_COLUMNS,
    TASK_STATUS_ACTIVE_ID,
    Board,
    Card,
    ColumnModel,
    Contact,
    Note,
    Task,
    TaskStatus,
    User,
    card_contacts,
)
from app.services.notifications import reconcile_user_notifications

DEMO_EMAIL = "demo@jobflow.ru"
DEMO_PASSWORD = "demo12345"
DEMO_NAME = "Игорь Сечин"
DEMO_BOARD = "Product design"


def _local_dt(base_local: datetime, days_offset: int, hour: int = 18, minute: int = 0) -> datetime:
    target = (base_local + timedelta(days=days_offset)).replace(
        hour=hour, minute=minute, second=0, microsecond=0
    )
    return target.astimezone(UTC)


async def seed_demo() -> None:
    async with SessionLocal() as init_session:
        await seed_reference_data(init_session)
    now = utcnow()
    local_now = datetime.now().astimezone()

    due_soon = (local_now + timedelta(minutes=45)).astimezone(UTC)
    due_overdue = (local_now - timedelta(days=1)).astimezone(UTC)
    due_interview = _local_dt(local_now, 2, 12, 0)
    due_hr = _local_dt(local_now, 3, 15, 0)
    due_portfolio = _local_dt(local_now, 4, 18, 0)

    async with SessionLocal() as db:
        # Пересоздаём демо-пользователя (каскады БД удаляют его данные)
        await db.execute(delete(User).where(User.email == DEMO_EMAIL))
        await db.commit()

        user = User(
            name=DEMO_NAME,
            email=DEMO_EMAIL,
            password=hash_password(DEMO_PASSWORD),
            created_at=now - timedelta(days=45),
        )
        db.add(user)
        await db.flush()

        board = Board(
            user_id=user.id,
            name=DEMO_BOARD,
            created_at=now - timedelta(days=45),
        )
        db.add(board)
        await db.flush()

        columns: dict[str, ColumnModel] = {}
        for name, position in DEFAULT_COLUMNS:
            column = ColumnModel(board_id=board.id, name=name, position=position)
            db.add(column)
            columns[name] = column
        await db.flush()

        column_by_position = {column.position: column for column in columns.values()}
        position_in_column: dict[int, int] = {}

        contacts_to_link: list[tuple[Card, Contact]] = []

        async def add_card(
            *,
            company: str,
            title: str,
            column_position: int,
            salary: int,
            work_format: str,
            created_days_ago: int,
            applied_days_ago: int | None = None,
            due_at: datetime | None = None,
            contact_name: str,
            contact_type: str,
            contact_value: str,
            contact_position: str = "HR",
            description: str | None = None,
            url: str | None = None,
            archived_days_ago: int | None = None,
        ) -> Card:
            column = column_by_position[column_position]
            index = position_in_column.get(column.id, 0)
            position_in_column[column.id] = index + 1
            created_at = now - timedelta(days=created_days_ago, hours=2)
            card = Card(
                column_id=column.id,
                title=title,
                company_name=company,
                url=url
                or f"https://hh.ru/vacancy/{abs(hash((company, title))) % 9000000 + 1000000}",
                salary=Decimal(salary),
                description=description,
                position=index,
                due_at=due_at,
                created_at=created_at,
                updated_at=now - timedelta(hours=5),
                applied_at=(
                    now - timedelta(days=applied_days_ago, hours=1)
                    if applied_days_ago is not None
                    else None
                ),
                is_archived=archived_days_ago is not None,
                work_format=work_format,
                archived_at=(
                    now - timedelta(days=archived_days_ago)
                    if archived_days_ago is not None
                    else None
                ),
            )
            db.add(card)
            await db.flush()

            contact = Contact(
                user_id=user.id,
                name=contact_name,
                company=company,
                position=contact_position,
                contact_type=contact_type,
                contact_value=contact_value,
                created_at=created_at,
                updated_at=created_at,
            )
            db.add(contact)
            await db.flush()
            contacts_to_link.append((card, contact))
            return card

        # 1. Запланирован отклик
        await add_card(
            company="Авито",
            title="Product designer",
            column_position=0,
            salary=220_000,
            work_format="hybrid",
            created_days_ago=6,
            contact_name="Екатерина Соколова",
            contact_type="telegram",
            contact_value="@kate_avito",
            description=(
                "Проектировать сценарии поиска и проверять гипотезы вместе с продуктовой командой."
            ),
        )
        await add_card(
            company="Т-Банк",
            title="UX/UI designer",
            column_position=0,
            salary=210_000,
            work_format="hybrid",
            created_days_ago=5,
            contact_name="Ольга Кузнецова",
            contact_type="telegram",
            contact_value="@olga_design",
            description="Развивать дизайн-систему и интерфейсы мобильного банка.",
        )
        await add_card(
            company="МТС",
            title="UX researcher",
            column_position=0,
            salary=185_000,
            work_format="office",
            created_days_ago=4,
            contact_name="Мария Лебедева",
            contact_type="email",
            contact_value="design@mts.ru",
            contact_position="Recruiter",
            description="Проводить глубинные интервью и готовить рекомендации для команд.",
        )

        # 2. Отклик отправлен
        await add_card(
            company="Ozon",
            title="Product designer",
            column_position=1,
            salary=200_000,
            work_format="remote",
            created_days_ago=12,
            applied_days_ago=3,
            contact_name="Мария",
            contact_type="telegram",
            contact_value="@masha_ozon",
            description="Проектировать поиск и рекомендательные сервисы для маркетплейса.",
        )
        await add_card(
            company="VK",
            title="UI/UX designer",
            column_position=1,
            salary=200_000,
            work_format="office",
            created_days_ago=10,
            applied_days_ago=4,
            contact_name="Елена Морозова",
            contact_type="telegram",
            contact_value="@lena_vk",
            description="Улучшать пользовательские сценарии в экосистеме сервисов VK.",
        )

        # 3. Ожидание ответа
        await add_card(
            company="Тинькофф",
            title="Product designer",
            column_position=2,
            salary=220_000,
            work_format="remote",
            created_days_ago=8,
            applied_days_ago=6,
            contact_name="Дмитрий Орлов",
            contact_type="telegram",
            contact_value="@tinkoff_hr",
            contact_position="Recruiter",
            description="Дизайн личного кабинета и инвестиционных продуктов.",
        )

        # 4. Собеседование
        kontur_card = await add_card(
            company="Контур",
            title="Product designer",
            column_position=3,
            salary=210_000,
            work_format="remote",
            created_days_ago=7,
            applied_days_ago=5,
            due_at=due_interview,
            contact_name="Ирина Волкова",
            contact_type="telegram",
            contact_value="@kontur_hr",
            description="Интервью с лидом и разбор продуктовых кейсов.",
        )
        x5_card = await add_card(
            company="X5 Tech",
            title="UX researcher",
            column_position=3,
            salary=195_000,
            work_format="hybrid",
            created_days_ago=6,
            applied_days_ago=4,
            due_at=due_hr,
            contact_name="Павел Смирнов",
            contact_type="telegram",
            contact_value="@x5_people",
            contact_position="Recruiter",
            description="Исследования пользователей розничных сервисов.",
        )
        await add_card(
            company="Ламода",
            title="UI/UX designer",
            column_position=3,
            salary=185_000,
            work_format="remote",
            created_days_ago=9,
            applied_days_ago=5,
            contact_name="Алина Ким",
            contact_type="telegram",
            contact_value="@lamoda_hr",
            description="Участие в продуктовых интервью и обсуждение оффера.",
        )

        # 5. Тестовое задание
        yandex_card = await add_card(
            company="Яндекс",
            title="Product designer",
            column_position=4,
            salary=205_000,
            work_format="remote",
            created_days_ago=11,
            applied_days_ago=6,
            due_at=due_soon,
            contact_name="Анна Смирнова",
            contact_type="telegram",
            contact_value="@anna_hr",
            description=(
                "Проектировать сценарии поиска, проверять гипотезы и работать вместе с продуктовой "
                "командой.\nКопия сохранена 5 ноября."
            ),
        )
        samokat_card = await add_card(
            company="Самокат",
            title="UX/UI designer",
            column_position=4,
            salary=195_000,
            work_format="remote",
            created_days_ago=10,
            applied_days_ago=5,
            due_at=due_overdue,
            contact_name="Ирина Белова",
            contact_type="telegram",
            contact_value="@ira_samokat",
            description="Редизайн сценария оформления заказа и тестовое задание.",
        )
        await add_card(
            company="Dodo Brands",
            title="Product designer",
            column_position=4,
            salary=210_000,
            work_format="hybrid",
            created_days_ago=8,
            applied_days_ago=2,
            contact_name="Олег Петров",
            contact_type="telegram",
            contact_value="@dodo_people",
            contact_position="Recruiter",
            description="Тестовое задание отправлено на проверку.",
        )

        # 6. Предложение о работе
        await add_card(
            company="Альфа-Банк",
            title="Product designer",
            column_position=5,
            salary=250_000,
            work_format="hybrid",
            created_days_ago=18,
            applied_days_ago=12,
            contact_name="Светлана Егорова",
            contact_type="telegram",
            contact_value="@alfa_team",
            contact_position="Lead recruiter",
            description="Обсудить оффер и дату выхода.",
        )

        # 7. Отказ
        await add_card(
            company="Kaspersky",
            title="UX/UI designer",
            column_position=6,
            salary=200_000,
            work_format="office",
            created_days_ago=16,
            applied_days_ago=10,
            contact_name="Ксения Павлова",
            contact_type="telegram",
            contact_value="@ks_people",
            contact_position="Recruiter",
            description="Отказ работодателя после технического интервью.",
        )

        # Архив
        await add_card(
            company="Мегамаркет",
            title="Product designer",
            column_position=2,
            salary=195_000,
            work_format="remote",
            created_days_ago=40,
            applied_days_ago=30,
            archived_days_ago=3,
            contact_name="Марина Титова",
            contact_type="telegram",
            contact_value="@mm_people",
            description="Вакансия убрана с доски: приоритет изменился.",
        )

        for card, contact in contacts_to_link:
            await db.execute(insert(card_contacts).values(card_id=card.id, contact_id=contact.id))

        # Контакты без привязки к вакансии (как на макете страницы «Контакты»)
        db.add_all(
            [
                Contact(
                    user_id=user.id,
                    name="Карьерный консультант",
                    company="Консультации по поиску работы",
                    position="Карьерный консультант",
                    contact_type="email",
                    contact_value="career@example.com",
                    created_at=now - timedelta(days=9),
                    updated_at=now - timedelta(days=9),
                ),
                Contact(
                    user_id=user.id,
                    name="Алексей Никитин",
                    company="Школа портфолио",
                    position="Ментор",
                    contact_type="telegram",
                    contact_value="@alex_mentor",
                    created_at=now - timedelta(days=7),
                    updated_at=now - timedelta(days=7),
                ),
            ]
        )

        # Заметки
        db.add_all(
            [
                Note(
                    user_id=user.id,
                    card_id=yandex_card.id,
                    title="Переписка с Анной",
                    description=(
                        "12 ноября — Анна прислала ТЗ. После проверки — разговор с лидом.\n"
                        "Уточнить состав команды и процесс исследований на интервью."
                    ),
                    created_at=now - timedelta(days=2),
                    updated_at=now - timedelta(days=1),
                ),
                Note(
                    user_id=user.id,
                    card_id=None,
                    title="Подготовка к интервью",
                    description=(
                        "Подготовить рассказ о двух проектах: задача, моя роль, решение и "
                        "результат.\nПовторить вопросы про команду, процессы и ожидания."
                    ),
                    created_at=now - timedelta(days=3),
                    updated_at=now - timedelta(days=3),
                ),
                Note(
                    user_id=user.id,
                    card_id=None,
                    title="Вопросы карьерному консультанту",
                    description=(
                        "Обсудить структуру портфолио и позиционирование.\n"
                        "Составить план поиска на следующую неделю."
                    ),
                    created_at=now - timedelta(days=5),
                    updated_at=now - timedelta(days=5),
                ),
            ]
        )

        # Задачи
        active_status = await db.get(TaskStatus, TASK_STATUS_ACTIVE_ID)
        db.add_all(
            [
                Task(
                    user_id=user.id,
                    card_id=samokat_card.id,
                    name="Тестовое задание",
                    description="Подготовить прототип и описание логики.",
                    status_id=TASK_STATUS_ACTIVE_ID,
                    status=active_status,
                    due_at=due_overdue,
                    created_at=now - timedelta(days=40),
                    updated_at=now - timedelta(days=2),
                ),
                Task(
                    user_id=user.id,
                    card_id=yandex_card.id,
                    name="Редизайн сценария поиска",
                    description="Редизайн сценария поиска.\nМатериалы: docs.google.com/…",
                    status_id=TASK_STATUS_ACTIVE_ID,
                    status=active_status,
                    due_at=due_soon,
                    created_at=now - timedelta(days=5),
                    updated_at=now - timedelta(days=1),
                ),
                Task(
                    user_id=user.id,
                    card_id=kontur_card.id,
                    name="Интервью с лидом",
                    description="Подготовить вопросы о команде и процессах.",
                    status_id=TASK_STATUS_ACTIVE_ID,
                    status=active_status,
                    due_at=due_interview,
                    created_at=now - timedelta(days=4),
                    updated_at=now - timedelta(days=2),
                ),
                Task(
                    user_id=user.id,
                    card_id=x5_card.id,
                    name="HR-интервью",
                    description="Обсудить ожидания и сроки выхода.",
                    status_id=TASK_STATUS_ACTIVE_ID,
                    status=active_status,
                    due_at=due_hr,
                    created_at=now - timedelta(days=3),
                    updated_at=now - timedelta(days=2),
                ),
                Task(
                    user_id=user.id,
                    card_id=None,
                    name="Обновить портфолио",
                    description="Добавить последние проекты и обновить описание роли.",
                    status_id=TASK_STATUS_ACTIVE_ID,
                    status=active_status,
                    due_at=due_portfolio,
                    created_at=now - timedelta(days=1),
                    updated_at=now - timedelta(days=1),
                ),
            ]
        )

        await db.flush()
        await reconcile_user_notifications(db, user.id, now)
        await db.commit()

        print("Демо-аккаунт JobFlow создан:")
        print(f"  Email:    {DEMO_EMAIL}")
        print(f"  Пароль:   {DEMO_PASSWORD}")
        print(f"  Доска:    {DEMO_BOARD} (15 вакансий, 1 в архиве)")
        print("  Задачи:   5 активных (1 просрочена)")


async def _main() -> None:
    await seed_demo()


if __name__ == "__main__":
    asyncio.run(_main())
