# JobFlow — информационная система управления процессом поиска работы

Учебный проект (команда 3: Коробкин Н., Палицына Д., Сидоров К.). MVP реализует приватное рабочее пространство для поиска работы: вакансии на Kanban-доске, архив, контакты, заметки, задачи с дедлайнами, уведомления и аналитику.

Документация проекта: `Техническое_задание_Палицына,_Коробкин,_Сидоров (4).docx` и `ЧТЗ_Команда_3_Палицына,_Коробкин,_Сидоров.docx` (в папке `D:\tg downloads`).

## Что реализовано

- **Регистрация, вход, профиль** — JWT, bcrypt, смена имени, ограничение частоты попыток входа, изоляция данных пользователей на сервере.
- **Вакансии** — карточки с должностью, компанией, зарплатой, форматом работы, ссылкой, описанием, датой события и признаком отправки отклика; поиск и фильтры.
- **Kanban-доска** — 7 этапов по ТЗ, drag-and-drop на десктопе и смена этапа из карточки на любом устройстве, сохранение порядка карточек.
- **Архив** — архивирование, восстановление на прежнем этапе, окончательное удаление с подтверждением.
- **Контакты** — CRUD, поиск, фильтр по привязке, связь «многие ко многим» с вакансиями, привязка существующего или создание нового контакта из карточки вакансии.
- **Заметки** — CRUD, поиск, привязка к вакансии, даты создания и изменения.
- **Задачи** — CRUD, завершение и возврат в работу, фильтры «Все / Активные / Просроченные / Завершённые», поиск, фильтр по наличию вакансии, срок в локальном времени пользователя.
- **Уведомления** — за 24 часа и в момент срока задачи или события по вакансии, без дублей, с обновлением при переносе срока и удалением при завершении задачи / архивации / удалении объекта; переход к связанному объекту.
- **Аналитика** — 4 показателя, распределение по статусам (включая архив), блок задач, таблица «Что дальше», периоды «Неделя» (7 дней), «Месяц» (30 дней), «Всё время».
- **Адаптивный интерфейс** — Vue 3 SPA по макетам из ЧТЗ, сайдбар превращается в выдвижное меню, Kanban прокручивается горизонтально, таблицы прокручиваются на узких экранах.
- **Сопутствующее** — Alembic-миграция, тесты backend (pytest), E2E smoke и скриншоты (Playwright), демо-данные, `.env.example`, Dockerfile'ы и `docker-compose.yml`.

## Стек

| Слой | Технологии |
|---|---|
| Backend | Python 3.12, FastAPI 0.115, SQLAlchemy 2 (async), asyncpg, Alembic, Pydantic v2, PyJWT, bcrypt, SlowAPI, APScheduler |
| БД | PostgreSQL 15+ (проверено на PostgreSQL 18) |
| Frontend | Vue 3 (Composition API), Vite 6, Vue Router 4, Pinia 3, Axios, dayjs, lucide-vue-next, Inter (@fontsource-variable/inter) |
| Тесты | pytest, pytest-asyncio, httpx, ruff; ESLint, Playwright (Chrome/Edge) |
| Инфраструктура | Docker Compose (PostgreSQL + backend + nginx/frontend) |

## Структура

```
tracker/
├── back/                     # FastAPI backend
│   ├── app/
│   │   ├── api/              # роутеры и зависимости (JWT)
│   │   ├── core/             # конфиг, безопасность, rate limit, обработка ошибок
│   │   ├── db/               # engine, сессии, справочники
│   │   ├── models/           # 11 таблиц ЧТЗ + служебные timestamps
│   │   ├── schemas/          # Pydantic-схемы
│   │   ├── services/         # бизнес-логика (вакансии, задачи, уведомления, дашборд)
│   │   ├── scripts/seed_demo.py
│   │   └── main.py           # FastAPI, CORS, lifespan, планировщик
│   ├── alembic/              # миграция 0001 (схема + справочники)
│   ├── tests/                # pytest (19 тестов)
│   ├── Dockerfile, requirements*.txt, pyproject.toml
├── front/                    # Vue 3 SPA
│   ├── src/
│   │   ├── api/              # Axios-клиенты
│   │   ├── stores/           # Pinia: auth, workspace, notifications, ui
│   │   ├── router/
│   │   ├── layouts/AppLayout.vue
│   │   ├── components/       # ui, kanban, forms, NotificationsPopover
│   │   ├── views/            # Auth, Vacancies, Analytics, Tasks, Contacts, Notes, Archive, Profile
│   │   ├── utils/            # даты, форматирование, константы, scroll lock
│   │   └── styles/main.css   # дизайн-токены и общие компоненты
│   ├── e2e/                  # smoke.mjs, screenshots.mjs (Playwright)
│   ├── Dockerfile, nginx.conf, vite.config.js
├── docker-compose.yml
└── README.md
```

## Документация испытаний

- `front/e2e/pmi.mjs` — автоматизированное прохождение тестов 1–15 через интерфейс с проверкой ожидаемых результатов и сохранением скриншотов для документа.
- Итоговый документ ПиМИ (`docs/…docx`), исходные материалы и локальный скрипт сборки (`docs_tools/`) в репозиторий не входят: они лежат в локальных папках `docs/` и `docs_tools/` и исключены в `.gitignore`.

## Быстрый старт (локально)

Требования: Python 3.11+, Node.js 20+, PostgreSQL 15+.

> В этом окружении порты `8000` и `5173` были заняты другими сервисами, поэтому backend запускается на `8010`, а frontend — на `5180`. Порты меняются в `front/vite.config.js` и команде запуска uvicorn.

### 1. Базы данных PostgreSQL

Создайте две базы: `jobflow` (рабочая) и `jobflow_test` (для тестов):

```sql
CREATE DATABASE jobflow;
CREATE DATABASE jobflow_test;
```

Пример через `psql`:

```powershell
$env:PGPASSWORD='postgres'
& 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -U postgres -h localhost -d postgres -c "CREATE DATABASE jobflow;"
& 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -U postgres -h localhost -d postgres -c "CREATE DATABASE jobflow_test;"
```

### 2. Backend

```powershell
cd back
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
# отредактируйте .env: DATABASE_URL, TEST_DATABASE_URL, SECRET_KEY
alembic upgrade head
python -m app.scripts.seed_demo
uvicorn app.main:app --host 127.0.0.1 --port 8010
```

- Swagger UI: http://127.0.0.1:8010/docs
- ReDoc: http://127.0.0.1:8010/redoc
- Health-check: http://127.0.0.1:8010/api/v1/health

Демо-аккаунт после `seed_demo`:

| Email | Пароль |
|---|---|
| `demo@jobflow.ru` | `demo12345` |

Демо-данные: доска «Product design», 14 активных вакансий, 1 в архиве, 17 контактов, 3 заметки, 5 активных задач (1 просрочена), 6 уведомлений. Даты создаются относительно текущего времени. Повторный запуск `seed_demo` пересоздаёт демо-аккаунт.

### 3. Frontend

```powershell
cd front
npm install
npm run dev
```

Откройте http://127.0.0.1:5180. Vite проксирует `/api` на `http://127.0.0.1:8010` (меняется через `VITE_API_PROXY_TARGET` или в `vite.config.js`).

Production-сборка:

```powershell
npm run build
npm run preview
```

## Запуск через Docker Compose

В корне проекта (`tracker/`) лежит `docker-compose.yml` с сервисами `db` (PostgreSQL 16), `backend` (FastAPI + миграции при старте) и `frontend` (nginx + SPA + прокси `/api`).

```bash
docker compose up --build -d
docker compose exec backend python -m app.scripts.seed_demo
```

- Frontend: http://localhost:8080
- Swagger: http://localhost:8010/docs
- PostgreSQL с хоста: `localhost:5433` (чтобы не конфликтовать с локальным PostgreSQL на 5432)

Для продакшена задайте переменные `POSTGRES_PASSWORD` и `SECRET_KEY` (или создайте `.env` рядом с `docker-compose.yml`). Docker-конфигурация подготовлена, но в среде разработки не запускалась, так как Docker там не установлен.

## Переменные окружения backend (`back/.env`)

| Переменная | Назначение | По умолчанию |
|---|---|---|
| `DATABASE_URL` | Строка подключения SQLAlchemy async | `postgresql+asyncpg://postgres:postgres@localhost:5432/jobflow` |
| `TEST_DATABASE_URL` | Тестовая БД (используется `tests/conftest.py`) | `.../jobflow_test` |
| `SECRET_KEY` | Секрет подписи JWT | заменить на длинную случайную строку |
| `JWT_ALGORITHM` | Алгоритм JWT | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Срок жизни access-токена | `1440` (24 часа) |
| `CORS_ORIGINS` | Разрешённые origin через запятую | `http://localhost:5180,http://127.0.0.1:5180` |
| `SCHEDULER_ENABLED` | Запускать фоновый планировщик уведомлений | `true` |
| `NOTIFICATION_INTERVAL_SECONDS` | Интервал синхронизации уведомлений | `60` |
| `LOGIN_RATE_LIMIT` | Лимит попыток входа (SlowAPI) | `10/minute` |
| `RATE_LIMIT_ENABLED` | Флаг для rate limit (в тестах лимит задаётся высоким) | `true` |

## API (кратко)

Все защищённые маршруты требуют `Authorization: Bearer <access_token>` и работают только с данными текущего пользователя. Базовый префикс — `/api/v1`.

| Метод и путь | Описание |
|---|---|
| `POST /auth/register` | Регистрация; создаёт пользователя, доску и 7 колонок, возвращает JWT |
| `POST /auth/login` | Вход (rate limit) |
| `GET /auth/me`, `PATCH /auth/me` | Профиль и смена имени |
| `GET /board` | Доска с колонками |
| `GET /cards?archived=&search=&work_format=&urgent=&column_id=` | Список вакансий |
| `POST /cards`, `GET/PATCH/DELETE /cards/{id}` | CRUD вакансии |
| `POST /cards/{id}/move` | Перемещение в колонку и позицию |
| `POST /cards/{id}/archive`, `/restore` | Архив и восстановление |
| `POST /cards/{id}/contacts`, `DELETE /cards/{id}/contacts/{contact_id}` | Привязка/отвязка контакта |
| `GET/POST /contacts`, `PATCH/DELETE /contacts/{id}` | Контакты |
| `GET/POST /notes`, `PATCH/DELETE /notes/{id}` | Заметки |
| `GET /tasks?status=&search=&linked=&card_id=`, `POST /tasks` | Задачи и счётчики вкладок |
| `GET/PATCH/DELETE /tasks/{id}`, `POST /tasks/{id}/complete`, `/reopen` | Задача, завершение, возврат |
| `GET /notifications?status=`, `GET /notifications/unread-count` | Уведомления и счётчик |
| `POST /notifications/{id}/read`, `POST /notifications/read-all` | Отметка прочитанными |
| `GET /dashboard?period=week\|month\|all` | Показатели, распределение, задачи |
| `GET /health` | Проверка API и БД |

## Ключевые бизнес-правила и принятые решения

- **Схема БД** соответствует 11 таблицам ЧТЗ. Дополнительно добавлены служебные поля для отображения дат в интерфейсе: `cards.archived_at`, `cards.updated_at`, `contacts.created_at/updated_at`, `notes.created_at/updated_at`, `tasks.updated_at`, `users.created_at`.
- **Колонки** создаются при регистрации: «Запланирован отклик», «Отклик отправлен», «Ожидание ответа», «Собеседование», «Тестовое задание», «Предложение о работе», «Отказ» (7 этапов по ТЗ; в макетах ЧТЗ отсутствовала «Ожидание ответа»).
- **Отклик**: факт отправки определяется полем `applied_at`. При перемещении в колонку «Отклик отправлен» с пустым `applied_at` дата ставится автоматически; при дальнейшей смене этапа она не очищается. Дату можно изменить или снять в форме вакансии / отметить кнопкой в карточке.
- **Зарплата** — `numeric(12,2)`, одно значение в рублях (в форме и карточке выводится «180 000 ₽»).
- **Уведомления**: для активных задач и неархивных вакансий создаются напоминания за 24 часа и в момент срока (`remind_at`). Ключ дедупликации — объект + тип + момент; уникальные частичные индексы PostgreSQL защищают от дублей. При изменении срока уведомления объекта пересоздаются; при завершении задачи, архивации или удалении объекта — удаляются. Синхронизация выполняется планировщиком APScheduler (раз в 60 секунд) и при обращении к эндпоинтам уведомлений. Ошибка по одному пользователю не прерывает обработку остальных.
- **Дашборд**: «Неделя» — последние 7 дней, «Месяц» — последние 30 дней, «Всё время» — без ограничения; учитываются даты создания карточек/задач (отклики — по `applied_at`). В `status_distribution` последней строкой возвращается «Архив» (`is_archive: true`), также есть отдельное поле `archive_count`.
- **Каскады**: удаление контакта удаляет `card_contacts`; удаление вакансии или задачи удаляет их уведомления; `notes.card_id` и `tasks.card_id` при удалении вакансии становятся `NULL` — заметки, задачи и контакты сохраняются. Удаление пользователя каскадно удаляет его данные.
- **Безопасность**: пароли хранятся только как bcrypt-хеши; JWT проверяется по подписи и сроку; принадлежность объекта проверяется в каждом запросе (чужие ID → `404`); SQL-инъекции исключены за счёт ORM/параметризации; ошибки валидации возвращаются на русском без технических деталей; логин ограничен по частоте (SlowAPI). Для продакшена HTTPS должен обеспечиваться reverse-proxy (nginx и т. п.).
- **Время**: в БД хранится в UTC (`timestamptz`), интерфейс отображает и вводит даты в локальном часовом поясе браузера.

## Тесты и проверки

### Backend

```powershell
cd back
$env:PYTHONUTF8='1'
.\.venv\Scripts\pytest.exe -q
.\.venv\Scripts\ruff.exe check app tests
```

Тесты используют отдельную базу `jobflow_test` (переменная `TEST_DATABASE_URL`), перед каждым тестом пересоздают схему и проверяют: регистрацию/вход/валидацию/rate limit, изоляцию пользователей, CRUD вакансий, перемещение и порядок, архивацию/восстановление, связи контактов many-to-many, заметки, каскады, задачи, уведомления (24 часа, момент срока, дубли, перенос, завершение, архивация, восстановление), дашборд за все периоды.

### Frontend

```powershell
cd front
npm run lint
npm run build
```

E2E smoke (нужны запущенные backend на `8010` и frontend на `5180`; создаёт собственного пользователя и проходит все основные сценарии через интерфейс):

```powershell
node e2e\smoke.mjs
```

Скриншоты основных экранов в разрешении 1440×900 (использует демо-аккаунт):

```powershell
node e2e\screenshots.mjs C:\temp\jobflow-shots
```

Скрипты используют установленный Chrome или Edge (`CHROME_PATH` позволяет указать свой путь).

## Резервное копирование БД

```powershell
# Создать резервную копию
& 'C:\Program Files\PostgreSQL\18\bin\pg_dump.exe' -U postgres -h localhost -F c -f jobflow.dump jobflow

# Восстановить в чистую базу
& 'C:\Program Files\PostgreSQL\18\bin\createdb.exe' -U postgres -h localhost jobflow_restore
& 'C:\Program Files\PostgreSQL\18\bin\pg_restore.exe' -U postgres -h localhost -d jobflow_restore jobflow.dump
```

Перед запуском команд задайте `PGPASSWORD` или используйте `.pgpass`.

## Ограничения MVP

- Нет агрегации вакансий с внешних площадок, автоматической отправки откликов, интеграций с календарями и совместной работы нескольких пользователей над одной доской.
- Планировщик уведомлений работает внутри процесса backend (APScheduler). При запуске нескольких воркеров каждый запускает свою синхронизацию, однако уникальные индексы предотвращают дубли; для больших нагрузок стоит вынести планировщик в отдельный процесс/сервис.
- Периоды дашборда трактуются как последние 7 и 30 дней (а не календарная неделя/месяц).
- Форма контакта оперирует одной привязкой к вакансии; на уровне API и БД поддерживается many-to-many (привязка дополнительных контактов из карточки вакансии).
- SMTP/email- и push-уведомления не отправляются: уведомления отображаются внутри веб-сервиса, как и предусмотрено ТЗ.
