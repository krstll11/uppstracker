# JobFlow Frontend

Vue 3 (Composition API) + Vite + Pinia + Vue Router + Axios. Интерфейс сделан по макетам из ЧТЗ. Полное описание проекта — в [корневом README](../README.md).

## Запуск

```powershell
npm install
npm run dev
```

Frontend откроется на http://127.0.0.1:5180. Запросы `/api` проксируются на `http://127.0.0.1:8010` (backend). Адрес прокси можно переопределить переменной `VITE_API_PROXY_TARGET` или в `vite.config.js`. Базовый URL API для сборки — `VITE_API_BASE_URL` (по умолчанию `/api/v1`).

Демо-аккаунт (после `python -m app.scripts.seed_demo` в папке `back`): `demo@jobflow.ru` / `demo12345`.

## Скрипты

```powershell
npm run dev        # dev-сервер Vite (порт 5180)
npm run build      # production-сборка в dist/
npm run preview    # предпросмотр сборки (порт 4173)
npm run lint       # ESLint
node e2e\smoke.mjs # E2E smoke через Chrome/Edge (нужны запущенные backend и frontend)
node e2e\screenshots.mjs C:\temp\jobflow-shots # скриншоты экранов 1440×900 на демо-данных
node e2e\pmi.mjs pmi-shots # прохождение тестов 1–15 по ПиМИ и скриншоты для документа
```

E2E-скрипты используют `playwright-core` и установленный Chrome или Edge. Путь к браузеру можно задать переменной `CHROME_PATH`, адреса — `E2E_BASE_URL` (по умолчанию `http://127.0.0.1:5180`) и `E2E_API_URL` (по умолчанию `http://127.0.0.1:8010/api/v1`).

## Структура

- `src/api` — Axios-клиенты по ресурсам API;
- `src/stores` — Pinia-хранилища (`auth`, `workspace`, `notifications`, `ui`);
- `src/router` — маршруты и guard авторизации;
- `src/layouts/AppLayout.vue` — сайдбар, верхняя панель, уведомления, помощь;
- `src/components/ui` — `BaseModal`, `ConfirmDialog`, `ToastHost`;
- `src/components/kanban` — `VacancyCard`, `VacancyDrawer`;
- `src/components/forms` — модальные формы вакансии, задачи, контакта, заметки;
- `src/views` — страницы: вход/регистрация, вакансии, аналитика, задачи, контакты, заметки, архив, профиль;
- `src/styles/main.css` — дизайн-токены, общие компоненты и адаптивность;
- `src/utils` — работа с датами (dayjs, ru), форматирование, константы, блокировка прокрутки;
- `public/favicon.svg`, `nginx.conf`, `Dockerfile` — статика и production-раздача через nginx.

## Дизайн

Палитра и типографика подобраны по макетам ЧТЗ: светлый фон, тёплый серый сайдбар `#f7f6f3`, тёмные кнопки `#272727`, синие ссылки `#2f66c9`, мягкие цветные бейджи этапов, шрифт Inter с кириллицей. Компоненты собственные (без Element Plus), потому что макеты требуют специфичного визуального стиля; ЧТЗ допускает аналог UI-библиотеки.
