// Прохождение программы и методики испытаний (ПиМИ) JobFlow — тесты 1–15.
// Скрипт выполняет сценарии через интерфейс, проверяет ожидаемые результаты
// и сохраняет аннотированные скриншоты для документа ПиМИ.
//
// Запуск: node e2e/pmi.mjs [папка_для_скриншотов]
// Требуется: запущенные backend (8010) и frontend (5180), чистые тестовые
// учётные записи ivan.test@example.com и user2@example.com в базе.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'

const BASE_URL = process.env.E2E_BASE_URL || 'http://127.0.0.1:5180'
const API_URL = process.env.E2E_API_URL || 'http://127.0.0.1:8010/api/v1'
const SHOTS_DIR = path.resolve(process.argv[2] || process.env.PMI_SHOTS_DIR || 'pmi-shots')
const executablePath =
  process.env.CHROME_PATH ||
  [
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  ].find((candidate) => fs.existsSync(candidate))

if (!executablePath) {
  console.error('Не найден Chrome/Edge. Укажите CHROME_PATH.')
  process.exit(1)
}
fs.mkdirSync(SHOTS_DIR, { recursive: true })

const ACCOUNTS = {
  first: { name: 'Иван', email: 'ivan.test@example.com', password: 'Testpass123' },
  second: { name: 'Петр', email: 'user2@example.com', password: 'Testpass123' },
}
const UNIQUE = `pmi_${Date.now()}`

const browser = await chromium.launch({ executablePath, headless: true })
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  locale: 'ru-RU',
  timezoneId: 'Asia/Yekaterinburg',
  acceptDownloads: false,
})
const page = await context.newPage()
page.setDefaultTimeout(12000)

const consoleErrors = []
page.on('console', (message) => {
  if (message.type() === 'error') consoleErrors.push(message.text())
})
page.on('pageerror', (error) => consoleErrors.push(String(error)))

const shots = {}
const testResults = []
const pause = (ms = 200) => page.waitForTimeout(ms)

// ---------------------------------------------------------------------------
// Вспомогательные функции UI
// ---------------------------------------------------------------------------

async function go(pathname) {
  await page.goto(`${BASE_URL}${pathname}`, { waitUntil: 'networkidle' })
}

async function rawApi(method, apiPath, { token, body } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  const response = await fetch(`${API_URL}${apiPath}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const text = await response.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = text
  }
  return { status: response.status, data }
}

async function token() {
  return page.evaluate(() => localStorage.getItem('jobflow_token'))
}

async function api(method, apiPath, body) {
  const currentToken = await token()
  const response = await rawApi(method, apiPath, { token: currentToken, body })
  if (response.status >= 400) {
    throw new Error(`API ${method} ${apiPath} -> ${response.status}: ${JSON.stringify(response.data)}`)
  }
  return response.data
}

async function localParts(offsetDays = 0, hour = 12, minute = 0) {
  return page.evaluate(
    ({ offsetDays: days, hour: h, minute: m }) => {
      const pad = (value) => String(value).padStart(2, '0')
      const date = new Date()
      date.setDate(date.getDate() + days)
      date.setHours(h, m, 0, 0)
      return {
        date: `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`,
        time: `${pad(date.getHours())}:${pad(date.getMinutes())}`,
        iso: date.toISOString(),
        display: `${pad(date.getDate())}.${pad(date.getMonth() + 1)}.${date.getFullYear()}`,
      }
    },
    { offsetDays, hour, minute },
  )
}

async function expectToast(text) {
  await page.locator('.toast', { hasText: text }).first().waitFor({ state: 'visible' })
}

async function waitModalClosed() {
  await page.locator('.modal-layer').waitFor({ state: 'hidden' })
}

async function clickConfirm() {
  await page.locator('.modal-panel--sm .confirm-actions button').last().click()
}

async function modalSubmit() {
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
}

async function menu(name) {
  const link =
    name === 'Личный кабинет'
      ? page.locator('.sidebar__user')
      : page.locator('.sidebar__nav').getByRole('link', { name, exact: true })
  await link.click()
  await pause(250)
}

async function loginUi(email, password) {
  await go('/login')
  await page.locator('#auth-email').fill(email)
  await page.locator('#auth-password').fill(password)
  await page.getByRole('button', { name: 'Войти', exact: true }).click()
  await page.waitForURL('**/vacancies')
  await page.locator('.vacancies-page').waitFor({ state: 'visible' })
}

async function logoutUi() {
  await page.locator('.sidebar__logout').click()
  await page.waitForURL('**/login')
  await page.locator('.auth-panel').waitFor({ state: 'visible' })
}

// ---------------------------------------------------------------------------
// Аннотированные скриншоты
// ---------------------------------------------------------------------------

async function annotate(boxes) {
  await page.evaluate((items) => {
    document.querySelectorAll('.pmi-annot').forEach((node) => node.remove())
    const colors = ['#d94f3d', '#2f66c9', '#bf7a14', '#2c7a5b', '#6a54ad', '#b6427d']
    items.forEach((box, index) => {
      const color = colors[index % colors.length]
      const rect = document.createElement('div')
      rect.className = 'pmi-annot'
      Object.assign(rect.style, {
        position: 'fixed',
        left: `${Math.max(0, box.x - 5)}px`,
        top: `${Math.max(0, box.y - 5)}px`,
        width: `${box.width + 10}px`,
        height: `${box.height + 10}px`,
        border: `3px solid ${color}`,
        borderRadius: '9px',
        boxShadow: '0 0 0 2px rgba(255,255,255,0.7)',
        zIndex: '99999',
        pointerEvents: 'none',
        boxSizing: 'border-box',
      })
      const badge = document.createElement('div')
      badge.className = 'pmi-annot'
      badge.textContent = String(index + 1)
      Object.assign(badge.style, {
        position: 'fixed',
        left: `${Math.max(2, box.x - 13)}px`,
        top: `${Math.max(2, box.y - 13)}px`,
        minWidth: '22px',
        height: '22px',
        padding: '0 5px',
        borderRadius: '11px',
        background: color,
        color: '#ffffff',
        font: '700 12px/22px Inter, Arial, sans-serif',
        textAlign: 'center',
        zIndex: '100000',
        pointerEvents: 'none',
        boxSizing: 'border-box',
      })
      document.body.append(rect, badge)
    })
  }, boxes)
}

async function clearAnnotations() {
  await page.evaluate(() => document.querySelectorAll('.pmi-annot').forEach((node) => node.remove()))
}

async function shoot(name, options = {}) {
  const {
    highlights = [],
    container = null,
    padding = 18,
    maxHeight = null,
    viewportHeight = null,
    scrollBody = null,
  } = options
  const originalViewport = page.viewportSize()
  if (viewportHeight && viewportHeight !== originalViewport.height) {
    await page.setViewportSize({ width: originalViewport.width, height: viewportHeight })
    await pause(260)
  }
  await page.evaluate(() => window.scrollTo(0, 0))
  if (scrollBody) {
    await scrollBody.evaluate((element) => {
      element.scrollTop = 0
    })
  }
  await pause(260)
  const boxes = []
  for (const locator of highlights) {
    const target = typeof locator === 'string' ? page.locator(locator).first() : locator.first()
    try {
      const box = await target.boundingBox()
      if (box && box.width > 0 && box.height > 0) boxes.push(box)
    } catch {
      // Цель подсветки может отсутствовать на текущем экране — пропускаем
    }
  }
  let clip
  if (container) {
    const containerLocator = typeof container === 'string' ? page.locator(container).first() : container
    const box = await containerLocator.boundingBox()
    if (!box) throw new Error(`Не найден контейнер для скриншота ${name}`)
    const height = Math.min(box.height + padding * 2, maxHeight || Number.MAX_SAFE_INTEGER)
    clip = {
      x: Math.max(0, Math.floor(box.x - padding)),
      y: Math.max(0, Math.floor(box.y - padding)),
      width: Math.ceil(box.width + padding * 2),
      height: Math.ceil(height),
    }
  } else if (boxes.length) {
    const x1 = Math.min(...boxes.map((box) => box.x))
    const y1 = Math.min(...boxes.map((box) => box.y))
    const x2 = Math.max(...boxes.map((box) => box.x + box.width))
    const y2 = Math.max(...boxes.map((box) => box.y + box.height))
    clip = {
      x: Math.max(0, Math.floor(x1 - padding)),
      y: Math.max(0, Math.floor(y1 - padding)),
      width: Math.ceil(x2 - x1 + padding * 2),
      height: Math.ceil(y2 - y1 + padding * 2),
    }
  } else {
    clip = { x: 0, y: 0, width: originalViewport.width, height: originalViewport.height }
  }
  const currentViewport = page.viewportSize()
  clip.width = Math.min(clip.width, currentViewport.width - clip.x)
  clip.height = Math.min(clip.height, currentViewport.height - clip.y)
  await annotate(boxes)
  const file = path.join(SHOTS_DIR, name)
  await page.screenshot({ path: file, clip })
  await clearAnnotations()
  if (viewportHeight && viewportHeight !== originalViewport.height) {
    await page.setViewportSize(originalViewport)
    await pause(220)
  }
  shots[name] = file
  console.log(`  скриншот: ${name} (${clip.width}×${clip.height})`)
  return file
}

async function runTest(id, name, fn) {
  console.log(`\n=== Тест ${id}. ${name} ===`)
  await fn()
  testResults.push({ id, name, status: 'Пройден' })
  console.log(`--- Тест ${id}: ПРОЙДЕН ---`)
}

// ---------------------------------------------------------------------------
// Предварительная подготовка: вторая учётная запись (подраздел 6.2)
// ---------------------------------------------------------------------------

console.log('Подготовка: регистрация второй учётной записи user2@example.com')
{
  const reg = await rawApi('POST', '/auth/register', {
    body: {
      name: ACCOUNTS.second.name,
      email: ACCOUNTS.second.email,
      password: ACCOUNTS.second.password,
    },
  })
  if (reg.status !== 201) {
    throw new Error(`Не удалось заранее зарегистрировать второго пользователя: ${JSON.stringify(reg.data)}`)
  }
  const secondToken = reg.data.access_token
  const board = (await rawApi('GET', '/board', { token: secondToken })).data
  const owned = await rawApi('POST', '/cards', {
    token: secondToken,
    body: {
      title: 'Личная вакансия второго пользователя',
      company_name: 'ООО Второй',
      column_id: board.columns[0].id,
    },
  })
  assert.equal(owned.status, 201)
}

try {
  // =========================================================================
  await runTest(1, 'Регистрация пользователя', async () => {
    await go('/login')
    await page.locator('.auth-panel').waitFor({ state: 'visible' })
    const registerTab = page.getByRole('tab', { name: 'Регистрация' })
    await registerTab.click()
    await page.locator('.auth-title', { hasText: 'Начните новую главу' }).waitFor({ state: 'visible' })

    // Шаг 1: экран регистрации
    for (const selector of ['#auth-name', '#auth-email', '#auth-password']) {
      assert.ok(await page.locator(selector).isVisible(), `Поле ${selector} должно быть видно`)
    }
    assert.ok(await page.getByRole('button', { name: 'Создать аккаунт' }).isVisible())

    // Шаг 2: пустое имя
    await page.locator('#auth-email').fill(`test1_${UNIQUE}@example.com`)
    await page.locator('#auth-password').fill('Testpass123')
    await page.getByRole('button', { name: 'Создать аккаунт' }).click()
    await page.locator('.field__error', { hasText: 'Укажите имя' }).waitFor({ state: 'visible' })
    await page.locator('.auth-error', { hasText: 'Проверьте форму' }).waitFor({ state: 'visible' })
    assert.ok(page.url().includes('/login'))

    // Шаг 3: некорректный email
    await page.locator('#auth-name').fill('Иван')
    await page.locator('#auth-email').fill('test1example.com')
    await page.locator('#auth-password').fill('Testpass123')
    await page.getByRole('button', { name: 'Создать аккаунт' }).click()
    await page
      .locator('.field__error', { hasText: 'Введите email в формате name@example.com' })
      .waitFor({ state: 'visible' })

    // Шаг 4: короткий пароль
    await page.locator('#auth-email').fill(`test1_${UNIQUE}@example.com`)
    await page.locator('#auth-password').fill('Test12')
    await page.getByRole('button', { name: 'Создать аккаунт' }).click()
    await page
      .locator('.field__error', { hasText: 'Пароль должен содержать не менее 8 символов' })
      .waitFor({ state: 'visible' })

    // Шаг 5: уже зарегистрированный email
    await page.locator('#auth-email').fill(ACCOUNTS.second.email)
    await page.locator('#auth-password').fill('Testpass123')
    await page.getByRole('button', { name: 'Создать аккаунт' }).click()
    await page.locator('.auth-error', { hasText: 'Этот email уже используется' }).waitFor({ state: 'visible' })
    await page
      .locator('.auth-error', { hasText: 'Войдите в аккаунт или укажите другой адрес.' })
      .waitFor({ state: 'visible' })
    assert.ok(page.url().includes('/login'))

    // Шаг 6: успешная регистрация первой учётной записи
    await page.locator('#auth-name').fill(ACCOUNTS.first.name)
    await page.locator('#auth-email').fill(ACCOUNTS.first.email)
    await page.locator('#auth-password').fill(ACCOUNTS.first.password)
    await shoot('01-registration.png', {
      container: '.auth-panel',
      highlights: ['#auth-name', '#auth-email', '#auth-password', '.auth-submit'],
      padding: 16,
    })
    await page.getByRole('button', { name: 'Создать аккаунт' }).click()
    await page.waitForURL('**/vacancies')
    await page.locator('.board-empty', { hasText: 'Всё начинается с одной вакансии' }).waitFor({ state: 'visible' })
    const tokenValue = await token()
    assert.ok(tokenValue, 'После регистрации должен быть сохранён JWT')
    const board = await api('GET', '/board')
    const columnNames = board.columns.map((column) => column.name)
    assert.deepEqual(columnNames, [
      'Запланирован отклик',
      'Отклик отправлен',
      'Ожидание ответа',
      'Собеседование',
      'Тестовое задание',
      'Предложение о работе',
      'Отказ',
    ])
    assert.equal((await api('GET', '/cards')).length, 0)
    await expectToast('Вакансия добавлена').catch(() => {})
  })

  // =========================================================================
  await runTest(2, 'Авторизация пользователя', async () => {
    await logoutUi()
    // Шаг 1: экран авторизации
    assert.ok(await page.locator('#auth-email').isVisible())
    assert.ok(await page.locator('#auth-password').isVisible())
    assert.ok(await page.getByRole('button', { name: 'Войти', exact: true }).isVisible())

    // Шаг 2: успешный вход
    await page.locator('#auth-email').fill(ACCOUNTS.first.email)
    await page.locator('#auth-password').fill(ACCOUNTS.first.password)
    await page.getByRole('button', { name: 'Войти', exact: true }).click()
    await page.waitForURL('**/vacancies')
    await page.locator('.vacancies-page').waitFor({ state: 'visible' })
    assert.ok(await page.locator('.kanban, .board-empty').first().isVisible())

    // Шаг 3: неверный пароль
    await logoutUi()
    await page.locator('#auth-email').fill(ACCOUNTS.first.email)
    await page.locator('#auth-password').fill('Wrongpass123')
    await page.getByRole('button', { name: 'Войти', exact: true }).click()
    await page.locator('.auth-error', { hasText: 'Не удалось войти' }).waitFor({ state: 'visible' })
    await page
      .locator('.auth-error', { hasText: 'Проверьте email и пароль и попробуйте снова.' })
      .waitFor({ state: 'visible' })
    assert.ok(page.url().includes('/login'))
    await shoot('02-login-error.png', {
      container: '.auth-panel',
      highlights: ['#auth-email', '#auth-password', '.auth-submit', '.auth-error'],
      padding: 16,
    })

    // Шаг 4: пустой пароль
    await page.locator('#auth-email').fill(ACCOUNTS.first.email)
    await page.locator('#auth-password').fill('')
    await page.getByRole('button', { name: 'Войти', exact: true }).click()
    await page.locator('.field__error', { hasText: 'Введите пароль' }).waitFor({ state: 'visible' })
    assert.ok(page.url().includes('/login'))

    // Шаг 5: неизвестный email
    await page.locator('#auth-email').fill(`unknown_${UNIQUE}@example.com`)
    await page.locator('#auth-password').fill('Testpass123')
    await page.getByRole('button', { name: 'Войти', exact: true }).click()
    await page.locator('.auth-error', { hasText: 'Не удалось войти' }).waitFor({ state: 'visible' })
    assert.ok(page.url().includes('/login'))
  })

  // =========================================================================
  await runTest(3, 'Просмотр и редактирование профиля пользователя', async () => {
    await loginUi(ACCOUNTS.first.email, ACCOUNTS.first.password)
    // Шаг 1: открыть меню пользователя -> Личный кабинет
    await menu('Личный кабинет')
    await page.waitForURL('**/profile')
    await page.locator('.profile-card').waitFor({ state: 'visible' })
    assert.equal(await page.locator('#profile-name').inputValue(), 'Иван')
    assert.equal(await page.locator('#profile-email').inputValue(), ACCOUNTS.first.email)

    // Шаг 2: поле имени доступно для редактирования и содержит текущее значение
    assert.ok(await page.locator('#profile-name').isEditable())

    // Шаг 3: изменить имя и сохранить
    await page.locator('#profile-name').fill('Иван Петров')
    await page.getByRole('button', { name: 'Сохранить изменения' }).click()
    await expectToast('Изменения сохранены')
    await page.locator('.sidebar__user-name', { hasText: 'Иван Петров' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#profile-name').inputValue(), 'Иван Петров')

    // Шаг 4: обновить страницу
    await page.reload({ waitUntil: 'networkidle' })
    await page.locator('.profile-card').waitFor({ state: 'visible' })
    assert.equal(await page.locator('#profile-name').inputValue(), 'Иван Петров')
    assert.equal(await page.locator('#profile-email').inputValue(), ACCOUNTS.first.email)
    await shoot('03-profile.png', {
      container: '.profile-grid',
      highlights: ['#profile-name', '#profile-email', '.profile-submit'],
      padding: 16,
    })
  })

  // =========================================================================
  let vacancyDue = null
  await runTest(4, 'Создание и редактирование карточки вакансии', async () => {
    await menu('Вакансии')
    await page.waitForURL('**/vacancies')
    await page.locator('.vacancies-page').waitFor({ state: 'visible' })
    await page.locator('.page-title', { hasText: 'Мой поиск работы' }).waitFor({ state: 'visible' })

    // Шаг 1: открыть форму создания
    await page.getByRole('button', { name: 'Добавить вакансию' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новая вакансия' }).waitFor({ state: 'visible' })
    for (const selector of [
      '#vacancy-title',
      '#vacancy-company',
      '#vacancy-column',
      '#vacancy-salary',
      '#vacancy-format',
      '#vacancy-url',
      '#vacancy-contact-name',
      '#vacancy-contact-type',
      '#vacancy-contact-value',
      '#vacancy-due',
      '#vacancy-description',
    ]) {
      assert.ok(await page.locator(selector).count(), `В форме должно быть поле ${selector}`)
    }

    // Шаг 2: заполнить поля
    vacancyDue = await localParts(1, 10, 0)
    await page.locator('#vacancy-title').fill('UX/UI-дизайнер')
    await page.locator('#vacancy-company').fill('ООО Тест')
    await page.locator('#vacancy-column').selectOption({ label: 'Запланирован отклик' })
    await page.locator('#vacancy-salary').fill('120000')
    await page.locator('#vacancy-format').selectOption('remote')
    await page.locator('#vacancy-url').fill('https://example.com/vacancy/ux-ui-designer')
    await page.locator('#vacancy-due').fill(`${vacancyDue.date}T${vacancyDue.time}`)
    await page.locator('#vacancy-description').fill('Разработка и поддержка пользовательских интерфейсов')
    assert.equal(await page.locator('#vacancy-contact-name').inputValue(), '')
    assert.equal(await page.locator('#vacancy-contact-value').inputValue(), '')
    assert.match(await page.locator('#vacancy-salary').inputValue(), /120\s?000/)
    await page.locator('.modal-panel .modal-body').evaluate((element) => {
      element.scrollTop = 0
    })
    await shoot('04-vacancy-create.png', {
      container: '.modal-panel',
      highlights: [
        '#vacancy-title',
        '#vacancy-company',
        '#vacancy-column',
        '#vacancy-salary',
        '#vacancy-url',
        '.modal-panel .modal-foot button[type=submit]',
      ],
      padding: 14,
    })

    // Шаг 3: сохранить карточку
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Вакансия добавлена')
    const plannedColumn = page.locator('.kanban-col', { hasText: 'Запланирован отклик' })
    await plannedColumn.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.match(
      await plannedColumn.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).innerText(),
      /ООО Тест/,
    )

    // Шаг 4: открыть созданную карточку и проверить сохранённые сведения
    await plannedColumn.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-panel').waitFor({ state: 'visible' })
    const drawerText = await page.locator('.drawer-body').innerText()
    assert.match(drawerText, /ООО Тест/)
    assert.match(drawerText, /120\s?000\s?₽/)
    assert.match(drawerText, /Удалённо/)
    assert.equal(
      await page.locator('.drawer-info__link').getAttribute('href'),
      'https://example.com/vacancy/ux-ui-designer',
    )
    assert.match(drawerText, /example\.com\/vacancy\/ux-ui/)
    assert.match(drawerText, /Разработка и поддержка пользовательских интерфейсов/)
    assert.match(drawerText, /Следующее событие/)
    const monthsGenitive = [
      'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
      'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря',
    ]
    const dueDisplay = `${Number(vacancyDue.date.slice(8, 10))} ${monthsGenitive[Number(vacancyDue.date.slice(5, 7)) - 1]} ${vacancyDue.date.slice(0, 4)} · 10:00`
    assert.ok(drawerText.includes(dueDisplay), `Ожидалась дата события ${dueDisplay}`)
    assert.match(await page.locator('.stage-select__control option:checked').innerText(), /Запланирован отклик/)
    assert.match(drawerText, /Контактов пока нет/)

    // Шаг 5: редактирование описания
    await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#vacancy-title').inputValue(), 'UX/UI-дизайнер')
    assert.equal(await page.locator('#vacancy-company').inputValue(), 'ООО Тест')
    await page.locator('#vacancy-description').fill('Проектирование пользовательских интерфейсов')
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Изменения сохранены')
    await page
      .locator('.drawer-description', { hasText: 'Проектирование пользовательских интерфейсов' })
      .waitFor({ state: 'visible' })

    // Шаг 6: закрыть и повторно открыть карточку
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.match(await page.locator('.drawer-description').innerText(), /Проектирование пользовательских интерфейсов/)
    assert.match(await page.locator('.drawer-body').innerText(), /120\s?000\s?₽/)

    // Шаг 7: пустое обязательное поле не сохраняется
    await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
    await page.locator('#vacancy-title').fill('')
    await modalSubmit()
    await page.locator('.field__error', { hasText: 'Укажите должность' }).waitFor({ state: 'visible' })
    await page.locator('.form-error-box', { hasText: 'Проверьте выделенные поля' }).waitFor({ state: 'visible' })
    await page.locator('.modal-panel .modal-foot button.btn-secondary', { hasText: 'Отмена' }).click()
    await waitModalClosed()
    assert.equal(await page.locator('.drawer-title').innerText(), 'UX/UI-дизайнер')
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
  })

  // =========================================================================
  await runTest(5, 'Фиксация отклика и изменение статуса карточки', async () => {
    // Шаг 1: открыть карточку
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.match(await page.locator('.drawer-body').innerText(), /Ещё не отправлен/)

    // Шаг 2: зафиксировать факт отправки отклика и дату
    await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
    await page.locator('.applied-box input[type=checkbox]').check()
    const appliedAt = await localParts(0, 12, 0)
    await page.locator('#vacancy-applied-at').fill(`${appliedAt.date}T${appliedAt.time}`)
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Изменения сохранены')
    await page.waitForFunction(
      () => !document.querySelector('.drawer-info')?.textContent.includes('Ещё не отправлен'),
    )
    assert.match(await page.locator('.drawer-info').innerText(), /Отклик отправлен/)
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })

    // Шаг 3: переместить в «Отклик отправлен» перетаскиванием
    const card = page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' })
    const appliedColumn = page.locator('.kanban-col', { hasText: 'Отклик отправлен' })
    await card.dragTo(appliedColumn, { targetPosition: { x: 100, y: 180 } })
    await expectToast('Вакансия перемещена: Отклик отправлен')
    await appliedColumn.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.equal(
      await page.locator('.kanban-col', { hasText: 'Запланирован отклик' }).locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).count(),
      0,
    )

    // Шаг 4: переместить в «Собеседование»
    const interviewColumn = page.locator('.kanban-col', { hasText: 'Собеседование' })
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).dragTo(interviewColumn, {
      targetPosition: { x: 100, y: 180 },
    })
    await expectToast('Вакансия перемещена: Собеседование')
    await interviewColumn.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })

    // Шаг 5: обновить страницу, открыть карточку
    await page.reload({ waitUntil: 'networkidle' })
    await page.locator('.kanban').waitFor({ state: 'visible' })
    const interviewAfterReload = page.locator('.kanban-col', { hasText: 'Собеседование' })
    await interviewAfterReload.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.match(await page.locator('.stage-select__control option:checked').innerText(), /Собеседование/)
    await page.waitForFunction(
      () => !document.querySelector('.drawer-info')?.textContent.includes('Ещё не отправлен'),
    )
    const appliedInfo = page.locator('.drawer-info__item').nth(3)
    await shoot('05-card-stage.png', {
      container: '.drawer-panel',
      highlights: [page.locator('.stage-select'), appliedInfo],
      padding: 12,
      maxHeight: 470,
    })
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
  })

  // =========================================================================
  await runTest(6, 'Архивирование и восстановление карточки вакансии', async () => {
    // Шаг 1: открыть карточку
    await page.locator('.kanban-col', { hasText: 'Собеседование' }).locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.ok(await page.locator('.drawer-top').getByRole('button', { name: 'В архив' }).isVisible())

    // Шаг 2: архивировать
    await page.locator('.drawer-top').getByRole('button', { name: 'В архив' }).click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
    await expectToast('Вакансия перенесена в архив')
    assert.equal(await page.locator('.kanban .vacancy-card', { hasText: 'UX/UI-дизайнер' }).count(), 0)
    await page.locator('.underline-tab', { hasText: 'Архив · 1' }).waitFor({ state: 'visible' })

    // Шаг 3: открыть вкладку «Архив», найти карточку
    await page.locator('.underline-tab', { hasText: 'Архив' }).click()
    await page.waitForURL('**/archive')
    const archivedCard = page.locator('.archive-card', { hasText: 'UX/UI-дизайнер' })
    await archivedCard.waitFor({ state: 'visible' })
    const archiveText = await archivedCard.innerText()
    assert.match(archiveText, /ООО Тест/)
    assert.match(archiveText, /Отклик отправлен:/)
    assert.ok(await archivedCard.getByRole('button', { name: 'Восстановить' }).isVisible())
    await shoot('06-archive.png', {
      highlights: [archivedCard],
      container: archivedCard,
      padding: 10,
    })

    // Шаг 4: восстановить
    await archivedCard.getByRole('button', { name: 'Восстановить' }).click()
    await expectToast('Вакансия возвращена на доску')
    await page.locator('.empty-state', { hasText: 'В архиве пока пусто' }).waitFor({ state: 'visible' })

    // Шаг 5: вернуться на доску и проверить колонку «Собеседование»
    await page.getByRole('link', { name: 'На доску вакансий' }).click()
    await page.waitForURL('**/vacancies')
    await page.locator('.kanban').waitFor({ state: 'visible' })
    await page
      .locator('.kanban-col', { hasText: 'Собеседование' })
      .locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' })
      .waitFor({ state: 'visible' })
    assert.equal(await page.locator('.underline-tab', { hasText: 'Архив · 0' }).count(), 1)
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.match(await page.locator('.drawer-description').innerText(), /Проектирование пользовательских интерфейсов/)
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
  })

  // =========================================================================
  await runTest(7, 'Удаление карточки вакансии', async () => {
    // Предварительное условие: отдельная карточка на основной доске
    const board = await api('GET', '/board')
    await api('POST', '/cards', {
      title: 'Тестовая вакансия для удаления',
      company_name: 'ООО Тест',
      column_id: board.columns[0].id,
    })
    await go('/vacancies')
    await page.locator('.kanban').waitFor({ state: 'visible' })

    // Шаг 1: открыть карточку
    await page.locator('.vacancy-card', { hasText: 'Тестовая вакансия для удаления' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'Тестовая вакансия для удаления' }).waitFor({ state: 'visible' })

    // Шаг 2: инициировать удаление
    await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
    await page.locator('.form-foot__left').getByRole('button', { name: 'Удалить вакансию' }).click()
    const confirmDialog = page.locator('.modal-panel--sm', { hasText: 'Удалить вакансию?' })
    await confirmDialog.waitFor({ state: 'visible' })
    assert.match(await confirmDialog.innerText(), /ООО Тест · Тестовая вакансия для удаления/)
    await shoot('07-delete-confirm.png', {
      container: confirmDialog,
      highlights: [confirmDialog.locator('.confirm-actions button').nth(0), confirmDialog.locator('.confirm-actions button').nth(1)],
      padding: 14,
    })

    // Шаг 3: отмена удаления
    await confirmDialog.getByRole('button', { name: 'Оставить вакансию' }).click()
    await confirmDialog.waitFor({ state: 'hidden' })
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).getByRole('button', { name: 'Отмена' }).click()
    await page.locator('.modal-layer').waitFor({ state: 'hidden' })
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
    await page.locator('.vacancy-card', { hasText: 'Тестовая вакансия для удаления' }).waitFor({ state: 'visible' })
    await page.locator('.vacancy-card', { hasText: 'Тестовая вакансия для удаления' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'Тестовая вакансия для удаления' }).waitFor({ state: 'visible' })

    // Шаг 4: подтвердить удаление
    await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
    await page.locator('.form-foot__left').getByRole('button', { name: 'Удалить вакансию' }).click()
    await confirmDialog.waitFor({ state: 'visible' })
    await clickConfirm()
    await confirmDialog.waitFor({ state: 'hidden' })
    await page.locator('.modal-layer').waitFor({ state: 'hidden' })
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
    await expectToast('Вакансия удалена')

    // Шаг 5: проверить отсутствие карточки на доске и в архиве
    await page.locator('.kanban .vacancy-card', { hasText: 'Тестовая вакансия для удаления' }).waitFor({ state: 'detached' })
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    await page.locator('.underline-tab', { hasText: 'Архив' }).click()
    await page.waitForURL('**/archive')
    await page.locator('.empty-state', { hasText: 'В архиве пока пусто' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('.archive-card', { hasText: 'Тестовая вакансия для удаления' }).count(), 0)
    await go('/vacancies')
  })

  // =========================================================================
  await runTest(8, 'Создание, редактирование и удаление контакта', async () => {
    await go('/vacancies')
    // Шаг 1: меню «Контакты» -> создать контакт
    await menu('Контакты')
    await page.waitForURL('**/contacts')
    await page.getByRole('button', { name: 'Добавить контакт' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новый контакт' }).waitFor({ state: 'visible' })
    for (const selector of ['#contact-name', '#contact-company', '#contact-position', '#contact-type', '#contact-value']) {
      assert.ok(await page.locator(selector).isVisible())
    }

    // Шаг 2: заполнить первый контакт (email)
    await page.locator('#contact-name').fill('Анна Смирнова')
    await page.locator('#contact-company').fill('ООО Тест')
    await page.locator('#contact-position').fill('HR-менеджер')
    await page.locator('#contact-type').selectOption('email')
    await page.locator('#contact-value').fill('anna.smirnova@example.com')

    // Шаг 3: сохранить
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Контакт добавлен')
    const emailRow = page.locator('.contact-card', { hasText: 'anna.smirnova@example.com' })
    await emailRow.waitFor({ state: 'visible' })
    const emailRowText = await emailRow.innerText()
    assert.match(emailRowText, /Анна Смирнова/)
    assert.match(emailRowText, /ООО Тест · HR-менеджер/)

    // Шаг 4: второй контакт (телефон)
    await page.getByRole('button', { name: 'Добавить контакт' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новый контакт' }).waitFor({ state: 'visible' })
    await page.locator('#contact-name').fill('Анна Смирнова')
    await page.locator('#contact-company').fill('ООО Тест')
    await page.locator('#contact-position').fill('HR-менеджер')
    await page.locator('#contact-type').selectOption('phone')
    await page.locator('#contact-value').fill('+79990000000')
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Контакт добавлен')
    const phoneRow = page.locator('.contact-card', { hasText: '+79990000000' })
    await phoneRow.waitFor({ state: 'visible' })
    assert.equal(await page.locator('.contact-card', { hasText: 'Анна Смирнова' }).count(), 2)
    assert.match(await emailRow.innerText(), /anna\.smirnova@example\.com/)

    // Шаг 5: редактировать первый контакт
    await emailRow.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать контакт' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#contact-name').inputValue(), 'Анна Смирнова')
    assert.equal(await page.locator('#contact-company').inputValue(), 'ООО Тест')
    assert.equal(await page.locator('#contact-type').inputValue(), 'email')
    assert.equal(await page.locator('#contact-value').inputValue(), 'anna.smirnova@example.com')
    await page.locator('#contact-value').fill('anna.new@example.com')
    await shoot('08-contact-edit.png', {
      container: '.modal-panel',
      highlights: ['#contact-name', '#contact-type', '#contact-value', '.modal-panel .modal-foot button[type=submit]'],
      padding: 14,
    })
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Контакт сохранён')
    const updatedRow = page.locator('.contact-card', { hasText: 'anna.new@example.com' })
    await updatedRow.waitFor({ state: 'visible' })
    assert.equal(await page.locator('.contact-card', { hasText: 'anna.smirnova@example.com' }).count(), 0)
    assert.match(await phoneRow.innerText(), /\+79990000000/)

    // Шаг 6: удалить первый контакт
    await updatedRow.getByRole('button', { name: 'Удалить' }).click()
    const confirmDialog = page.locator('.modal-panel--sm', { hasText: 'Удалить контакт?' })
    await confirmDialog.waitFor({ state: 'visible' })
    await clickConfirm()
    await confirmDialog.waitFor({ state: 'hidden' })
    await expectToast('Контакт удалён')
    await updatedRow.waitFor({ state: 'detached' })
    await phoneRow.waitFor({ state: 'visible' })
    assert.equal(await page.locator('.contact-card', { hasText: 'Анна Смирнова' }).count(), 1)
  })

  // =========================================================================
  await runTest(9, 'Создание, редактирование и удаление заметки', async () => {
    await go('/vacancies')
    // Шаг 1: меню «Заметки» -> создать заметку
    await menu('Заметки')
    await page.waitForURL('**/notes')
    await page.getByRole('button', { name: 'Создать заметку' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новая заметка' }).waitFor({ state: 'visible' })
    for (const selector of ['#note-title', '#note-description', '#note-card']) {
      assert.ok(await page.locator(selector).isVisible())
    }

    // Шаг 2: заполнить заметку и выбрать вакансию
    await page.locator('#note-title').fill('Итоги общения с работодателем')
    await page
      .locator('#note-description')
      .fill('Обсудили условия работы, график и дальнейшие этапы отбора')
    await page.locator('#note-card option', { hasText: 'ООО Тест · UX/UI-дизайнер' }).waitFor({ state: 'attached' })
    await page.locator('#note-card').selectOption({ label: 'ООО Тест · UX/UI-дизайнер' })
    await shoot('09-note-create.png', {
      container: '.modal-panel',
      highlights: ['#note-title', '#note-description', '#note-card', '.modal-panel .modal-foot button[type=submit]'],
      padding: 14,
    })

    // Шаг 3: сохранить заметку
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Заметка создана')
    const noteRow = page.locator('.note-card', { hasText: 'Итоги общения с работодателем' })
    await noteRow.waitFor({ state: 'visible' })
    assert.match(await noteRow.innerText(), /ООО Тест · UX\/UI-дизайнер/)
    assert.match(await noteRow.innerText(), /Обсудили условия работы, график и дальнейшие этапы отбора/)

    // Шаг 4: заметка видна в карточке вакансии
    await menu('Вакансии')
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    const drawerNote = page.locator('.drawer-panel .note-item', { hasText: 'Итоги общения с работодателем' })
    await drawerNote.waitFor({ state: 'visible' })
    assert.match(await drawerNote.innerText(), /Обсудили условия работы, график и дальнейшие этапы отбора/)
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })

    // Шаг 5: редактировать заметку
    await menu('Заметки')
    await page.waitForURL('**/notes')
    const noteRowEdit = page.locator('.note-card', { hasText: 'Итоги общения с работодателем' })
    await noteRowEdit.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать заметку' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#note-title').inputValue(), 'Итоги общения с работодателем')
    const updatedText =
      'Обсудили условия работы, график, заработную плату и дату следующего собеседования'
    await page.locator('#note-description').fill(updatedText)
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Заметка сохранена')
    await page.locator('.note-card', { hasText: updatedText }).waitFor({ state: 'visible' })

    // Шаг 6: повторно открыть карточку вакансии
    await menu('Вакансии')
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    const drawerNoteUpdated = page.locator('.drawer-panel .note-item', { hasText: updatedText })
    await drawerNoteUpdated.waitFor({ state: 'visible' })
    assert.match(await drawerNoteUpdated.innerText(), /Итоги общения с работодателем/)
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })

    // Шаг 7: удалить заметку и проверить карточку
    await menu('Заметки')
    await page.waitForURL('**/notes')
    const noteForDelete = page.locator('.note-card', { hasText: updatedText })
    await noteForDelete.getByRole('button', { name: 'Удалить' }).click()
    const confirmDialog = page.locator('.modal-panel--sm', { hasText: 'Удалить заметку?' })
    await confirmDialog.waitFor({ state: 'visible' })
    await clickConfirm()
    await confirmDialog.waitFor({ state: 'hidden' })
    await expectToast('Заметка удалена')
    await page.locator('.note-card', { hasText: updatedText }).waitFor({ state: 'detached' })
    await menu('Вакансии')
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.match(await page.locator('.drawer-body').innerText(), /Заметок пока нет/)
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
  })

  // =========================================================================
  await runTest(10, 'Создание, редактирование и изменение задачи', async () => {
    // Шаг 1: меню «Задачи» -> создать задачу
    await menu('Задачи')
    await page.waitForURL('**/tasks')
    await page.getByRole('button', { name: 'Создать задачу' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новая задача' }).waitFor({ state: 'visible' })
    for (const selector of ['#task-name', '#task-description', '#task-due-date', '#task-due-time', '#task-card']) {
      assert.ok(await page.locator(selector).isVisible())
    }

    // Шаг 2: заполнить задачу
    const dueFirst = await localParts(1, 12, 0)
    await page.locator('#task-name').fill('Подготовить резюме')
    await page.locator('#task-description').fill('Адаптировать резюме под требования вакансии')
    await page.locator('#task-due-date').fill(dueFirst.date)
    await page.locator('#task-due-time').fill(dueFirst.time)
    await page.locator('#task-card option', { hasText: 'ООО Тест · UX/UI-дизайнер' }).waitFor({ state: 'attached' })
    await page.locator('#task-card').selectOption({ label: 'ООО Тест · UX/UI-дизайнер' })
    assert.match(await page.locator('#task-card option:checked').innerText(), /UX\/UI-дизайнер/)
    await shoot('10-task-create.png', {
      container: '.modal-panel',
      highlights: ['#task-name', '#task-card', '#task-due-date', '#task-due-time', '.modal-panel .modal-foot button[type=submit]'],
      padding: 14,
    })

    // Шаг 3: сохранить
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Задача создана')
    const taskRow = page.locator('.tasks-table tbody tr', { hasText: 'Подготовить резюме' })
    await taskRow.waitFor({ state: 'visible' })
    const taskText = await taskRow.innerText()
    assert.match(taskText, /Активная|Активна/)
    assert.match(taskText, /ООО Тест · UX\/UI-дизайнер/)
    assert.match(taskText, /Завтра, 12:00|12:00/)

    // Шаг 4: редактировать задачу
    await taskRow.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать задачу' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#task-name').inputValue(), 'Подготовить резюме')
    const dueSecond = await localParts(2, 12, 0)
    await page.locator('#task-name').fill('Обновить резюме')
    await page.locator('#task-due-date').fill(dueSecond.date)
    await page.locator('#task-due-time').fill(dueSecond.time)
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Задача сохранена')
    const updatedTaskRow = page.locator('.tasks-table tbody tr', { hasText: 'Обновить резюме' })
    await updatedTaskRow.waitFor({ state: 'visible' })
    assert.match(await updatedTaskRow.innerText(), /Активная|Активна/)

    // Шаг 5: задача в карточке вакансии
    await menu('Вакансии')
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    const drawerTask = page.locator('.drawer-panel .task-card', { hasText: 'Обновить резюме' })
    await drawerTask.waitFor({ state: 'visible' })
    assert.match(await drawerTask.innerText(), /Дедлайн/)
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })

    // Шаг 6: удалить задачу из меню «Задачи»
    await menu('Задачи')
    await page.waitForURL('**/tasks')
    const rowForDelete = page.locator('.tasks-table tbody tr', { hasText: 'Обновить резюме' })
    await rowForDelete.getByRole('button', { name: 'Удалить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать задачу' }).waitFor({ state: 'visible' })
    await page.locator('.form-foot__left').getByRole('button', { name: 'Удалить задачу' }).click()
    const confirmDialog = page.locator('.modal-panel--sm', { hasText: 'Удалить задачу?' })
    await confirmDialog.waitFor({ state: 'visible' })
    await clickConfirm()
    await confirmDialog.waitFor({ state: 'hidden' })
    await page.locator('.modal-layer').waitFor({ state: 'hidden' })
    await expectToast('Задача удалена')
    await page.locator('.tasks-table tbody tr', { hasText: 'Обновить резюме' }).waitFor({ state: 'detached' })
    await menu('Вакансии')
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('.drawer-panel .task-card', { hasText: 'Обновить резюме' }).count(), 0)
    assert.match(await page.locator('.drawer-body').innerText(), /Задач по этой вакансии пока нет/)
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
  })

  // =========================================================================
  await runTest(11, 'Изменение статуса задачи и проверка срока выполнения', async () => {
    await menu('Задачи')
    await page.waitForURL('**/tasks')

    const createTaskUi = async ({ name, description = '', due = null }) => {
      await page.getByRole('button', { name: 'Создать задачу' }).first().click()
      await page.locator('.modal-panel', { hasText: 'Новая задача' }).waitFor({ state: 'visible' })
      await page.locator('#task-name').fill(name)
      if (description) await page.locator('#task-description').fill(description)
      if (due) {
        await page.locator('#task-due-date').fill(due.date)
        await page.locator('#task-due-time').fill(due.time)
      }
      await modalSubmit()
      await waitModalClosed()
      await expectToast('Задача создана')
      await page.locator('.tasks-table tbody tr', { hasText: name }).waitFor({ state: 'visible' })
    }

    const yesterday = await localParts(-1, 12, 0)
    const tomorrow = await localParts(1, 12, 0)

    // Шаг 1
    await createTaskUi({ name: 'Подготовить тестовое задание', due: yesterday })
    // Шаг 2
    await createTaskUi({ name: 'Подготовиться к собеседованию', due: tomorrow })
    // Шаг 3
    await createTaskUi({ name: 'Обновить портфолио' })
    // Шаг 4
    await createTaskUi({ name: 'Отправить тестовое задание', due: yesterday })
    const fourthRow = page.locator('.tasks-table tbody tr', { hasText: 'Отправить тестовое задание' })
    await fourthRow.locator('.task-check').click()
    await expectToast('Задача завершена')
    await page.waitForFunction(() =>
      [...document.querySelectorAll('.tasks-table tbody tr')]
        .find((row) => row.textContent.includes('Отправить тестовое задание'))
        ?.querySelector('.task-check')
        ?.classList.contains('is-checked'),
    )

    // Шаг 5: вкладка «Активные»
    await page.locator('.count-tab', { hasText: 'Активные' }).click()
    await pause(350)
    const activeRows = page.locator('.tasks-table tbody tr')
    assert.equal(await activeRows.count(), 3)
    assert.match(await activeRows.filter({ hasText: 'Подготовить тестовое задание' }).innerText(), /Просроченная/)
    assert.match(await activeRows.filter({ hasText: 'Подготовиться к собеседованию' }).innerText(), /Активная/)
    assert.match(await activeRows.filter({ hasText: 'Обновить портфолио' }).innerText(), /Без срока/)
    assert.equal(await activeRows.filter({ hasText: 'Отправить тестовое задание' }).count(), 0)
    await page.locator('.count-tab', { hasText: 'Завершённые' }).click()
    await pause(350)
    assert.equal(await page.locator('.tasks-table tbody tr').count(), 1)
    assert.match(await page.locator('.tasks-table tbody tr').innerText(), /Отправить тестовое задание/)
    await page.locator('.count-tab', { hasText: 'Все' }).click()
    await pause(350)
    assert.equal(await page.locator('.tasks-table tbody tr').count(), 4)
    await page
      .waitForFunction(() => !document.querySelector('.toast'), null, { timeout: 7000 })
      .catch(() => {})
    await shoot('11-tasks-statuses.png', {
      highlights: [
        page.locator('.tasks-tabs'),
        page.locator('.tasks-table tbody tr', { hasText: 'Подготовить тестовое задание' }).locator('.task-status'),
        page.locator('.tasks-table tbody tr', { hasText: 'Отправить тестовое задание' }).locator('.task-status'),
      ],
      padding: 18,
    })

    // Шаг 6: дашборд
    await menu('Аналитика')
    await page.waitForURL('**/analytics')
    await page.locator('.stat-grid').waitFor({ state: 'visible' })
    const stats = await page.locator('.stat-card').allInnerTexts()
    assert.match(stats[2], /Активные задачи\s*3\b/)
    assert.match(stats[3], /Просроченные задачи\s*1\b/)
  })

  // =========================================================================
  let uxCardId = null
  await runTest(12, 'Проверка показателей дашборда', async () => {
    // Подготовка данных по подразделу 6.4: очищаем прежние карточки и задачи
    // первой учётной записи и создаём набор из 4 карточек и 4 задач.
    const existingCards = [...(await api('GET', '/cards?archived=false')), ...(await api('GET', '/cards?archived=true'))]
    for (const item of existingCards) await api('DELETE', `/cards/${item.id}`)
    const existingTasks = await api('GET', '/tasks?status=all')
    for (const item of existingTasks.items) await api('DELETE', `/tasks/${item.id}`)

    const board = await api('GET', '/board')
    const columnByName = Object.fromEntries(board.columns.map((column) => [column.name, column.id]))
    const applied3 = (await localParts(-3, 12, 0)).iso
    const applied10 = (await localParts(-10, 12, 0)).iso
    const applied20 = (await localParts(-20, 12, 0)).iso

    const card4 = await api('POST', '/cards', {
      title: 'Бизнес-аналитик',
      company_name: 'ООО Гамма',
      column_id: columnByName['Запланирован отклик'],
      applied_at: applied20,
    })
    await api('POST', `/cards/${card4.id}/archive`)

    await api('POST', '/cards', {
      title: 'UX/UI-дизайнер',
      company_name: 'ООО Тест',
      column_id: columnByName['Запланирован отклик'],
    })
    await api('POST', '/cards', {
      title: 'Продуктовый дизайнер',
      company_name: 'ООО Альфа',
      column_id: columnByName['Отклик отправлен'],
      applied_at: applied3,
    })
    await api('POST', '/cards', {
      title: 'UX-исследователь',
      company_name: 'ООО Бета',
      column_id: columnByName['Собеседование'],
      applied_at: applied10,
    })

    const duePast = await localParts(-1, 12, 0)
    const dueFuture = await localParts(1, 12, 0)
    await api('POST', '/tasks', {
      name: 'Отправить резюме',
      description: 'Отправить адаптированное резюме работодателю.',
      due_at: duePast.iso,
    })
    await api('POST', '/tasks', {
      name: 'Подготовиться к собеседованию',
      description: 'Повторить материалы и подготовить вопросы о команде.',
      due_at: dueFuture.iso,
    })
    await api('POST', '/tasks', {
      name: 'Изучить требования вакансии',
      description: 'Внимательно прочитать описание вакансии и требования.',
    })
    const doneTask = await api('POST', '/tasks', {
      name: 'Обновить портфолио',
      description: 'Добавить последние проекты и обновить описание роли.',
      due_at: (await localParts(-2, 12, 0)).iso,
    })
    await api('POST', `/tasks/${doneTask.id}/complete`)

    const cards = await api('GET', '/cards?archived=false')
    uxCardId = cards.find((item) => item.title === 'UX/UI-дизайнер')?.id || null

    // Шаг 1: Kanban-доска
    await menu('Вакансии')
    await page.waitForURL('**/vacancies')
    await page.locator('.kanban').waitFor({ state: 'visible' })
    assert.equal(await page.locator('.kanban .vacancy-card').count(), 3)
    assert.equal(
      await page.locator('.kanban-col', { hasText: 'Запланирован отклик' }).locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).count(),
      1,
    )
    assert.equal(
      await page.locator('.kanban-col', { hasText: 'Отклик отправлен' }).locator('.vacancy-card', { hasText: 'Продуктовый дизайнер' }).count(),
      1,
    )
    assert.equal(
      await page.locator('.kanban-col', { hasText: 'Собеседование' }).locator('.vacancy-card', { hasText: 'UX-исследователь' }).count(),
      1,
    )
    assert.equal(await page.locator('.kanban .vacancy-card', { hasText: 'Бизнес-аналитик' }).count(), 0)
    await page.locator('.underline-tab', { hasText: 'Архив · 1' }).waitFor({ state: 'visible' })

    // Шаг 2: даты отправки отклика у четырёх карточек
    for (const title of ['UX/UI-дизайнер', 'Продуктовый дизайнер', 'UX-исследователь']) {
      await page.locator('.vacancy-card', { hasText: title }).click()
      await page.locator('.drawer-panel .drawer-title', { hasText: title }).waitFor({ state: 'visible' })
      const info = await page.locator('.drawer-info__item').nth(3).innerText()
      if (title === 'UX/UI-дизайнер') assert.match(info, /Ещё не отправлен/)
      else assert.match(info, /Отклик отправлен\s+\d+\s+\S+\s+\d{4}/)
      await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
      await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
    }
    await page.locator('.underline-tab', { hasText: 'Архив' }).click()
    await page.waitForURL('**/archive')
    const archived = page.locator('.archive-card', { hasText: 'Бизнес-аналитик' })
    await archived.waitFor({ state: 'visible' })
    assert.match(await archived.innerText(), /Отклик отправлен:\s+\d+\s+\S+\s+\d{4}/)

    // Шаг 3: задачи
    await menu('Задачи')
    await page.waitForURL('**/tasks')
    await page.locator('.count-tab', { hasText: 'Активные' }).click()
    await pause(350)
    assert.equal(await page.locator('.tasks-table tbody tr').count(), 3)
    assert.match(await page.locator('.tasks-table tbody tr', { hasText: 'Отправить резюме' }).innerText(), /Просроченная/)
    assert.match(await page.locator('.tasks-table tbody tr', { hasText: 'Подготовиться к собеседованию' }).innerText(), /Активная/)
    assert.match(await page.locator('.tasks-table tbody tr', { hasText: 'Изучить требования вакансии' }).innerText(), /Без срока/)
    await page.locator('.count-tab', { hasText: 'Завершённые' }).click()
    await pause(350)
    assert.equal(await page.locator('.tasks-table tbody tr').count(), 1)
    assert.match(await page.locator('.tasks-table tbody tr').innerText(), /Обновить портфолио/)

    // Шаги 4–8: аналитика
    await menu('Аналитика')
    await page.waitForURL('**/analytics')
    await page.locator('.stat-grid').waitFor({ state: 'visible' })
    let stats = await page.locator('.stat-card').allInnerTexts()
    assert.match(stats[0], /Всего вакансий\s*4\b/)
    assert.match(stats[0], /3 на доске · 1 в архиве/)
    assert.match(stats[1], /Отправлено откликов\s*3\b/)
    assert.match(stats[2], /Активные задачи\s*3\b/)
    assert.match(stats[3], /Просроченные задачи\s*1\b/)

    const barCount = async (name) => {
      const row = page.locator('.bar-row', { hasText: name })
      return Number((await row.locator('.bar-row__count').innerText()).trim())
    }
    assert.equal(await barCount('Запланирован отклик'), 1)
    assert.equal(await barCount('Отклик отправлен'), 1)
    assert.equal(await barCount('Собеседование'), 1)
    assert.equal(await barCount('Тестовое задание'), 0)
    assert.equal(await barCount('Архив'), 1)

    // Шаг 9: обновить страницу аналитики
    await page.reload({ waitUntil: 'networkidle' })
    await page.locator('.stat-grid').waitFor({ state: 'visible' })
    stats = await page.locator('.stat-card').allInnerTexts()
    assert.match(stats[0], /Всего вакансий\s*4\b/)
    assert.match(stats[1], /Отправлено откликов\s*3\b/)
    assert.match(stats[2], /Активные задачи\s*3\b/)
    assert.match(stats[3], /Просроченные задачи\s*1\b/)
    await shoot('12-analytics.png', {
      highlights: [
        page.locator('.stat-grid'),
        page.locator('.chart-card'),
        page.locator('.tasks-info-card'),
      ],
      padding: 20,
    })
  })

  // =========================================================================
  await runTest(13, 'Изоляция данных пользователей', async () => {
    // Предварительное условие 6.5: под первой учётной записью созданы карточка,
    // контакт, заметка и задача. Карточка и контакт остались после тестов 8 и 12;
    // создаём заметку «Тестовая заметка» и задачу «Подготовить резюме».
    await api('POST', '/notes', {
      title: 'Тестовая заметка',
      description: 'Текст тестовой заметки для проверки изоляции данных.',
      card_id: uxCardId,
    })
    await api('POST', '/tasks', {
      name: 'Подготовить резюме',
      description: 'Проверка изоляции данных пользователей.',
      card_id: uxCardId,
    })

    // Шаг 1: авторизоваться под первой учётной записью
    await logoutUi()
    await loginUi(ACCOUNTS.first.email, ACCOUNTS.first.password)
    // Шаг 2: карточка первого пользователя на доске
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    // Шаг 3: контакты
    await menu('Контакты')
    await page.locator('.contact-card', { hasText: 'Анна Смирнова' }).waitFor({ state: 'visible' })
    // Шаг 4: заметки
    await menu('Заметки')
    await page.locator('.note-card', { hasText: 'Тестовая заметка' }).waitFor({ state: 'visible' })
    // Шаг 5: задачи
    await menu('Задачи')
    await page.locator('.tasks-table tbody tr', { hasText: 'Подготовить резюме' }).waitFor({ state: 'visible' })

    // Шаг 6: выход и вход под второй учётной записью
    await logoutUi()
    await loginUi(ACCOUNTS.second.email, ACCOUNTS.second.password)
    // Шаг 7: доска второго пользователя
    await page.locator('.vacancy-card', { hasText: 'Личная вакансия второго пользователя' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('.kanban .vacancy-card', { hasText: 'UX/UI-дизайнер' }).count(), 0)
    assert.equal(await page.locator('.kanban .vacancy-card').count(), 1)
    await shoot('13-isolation.png', {
      highlights: [
        page.locator('.sidebar__nav'),
        page.locator('.sidebar__user'),
        page.locator('.sidebar__logout'),
        page.locator('.vacancy-card').first(),
      ],
      padding: 16,
    })

    // Шаг 8: контакты второго пользователя
    await menu('Контакты')
    await page.waitForURL('**/contacts')
    await page.locator('.empty-state', { hasText: 'Контактов пока нет' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('.contact-card', { hasText: 'Анна Смирнова' }).count(), 0)

    // Шаг 9: заметки второго пользователя
    await menu('Заметки')
    await page.waitForURL('**/notes')
    await page.locator('.empty-state', { hasText: 'Заметок пока нет' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('.note-card', { hasText: 'Тестовая заметка' }).count(), 0)

    // Шаг 10: задачи второго пользователя
    await menu('Задачи')
    await page.waitForURL('**/tasks')
    await page.locator('.empty-state', { hasText: 'Задач пока нет' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('.tasks-table tbody tr', { hasText: 'Подготовить резюме' }).count(), 0)

    // Шаг 11: дашборд второго пользователя
    await menu('Аналитика')
    await page.waitForURL('**/analytics')
    await page.locator('.stat-grid').waitFor({ state: 'visible' })
    const stats = await page.locator('.stat-card').allInnerTexts()
    assert.match(stats[0], /Всего вакансий\s*1\b/)
    assert.match(stats[1], /Отправлено откликов\s*0\b/)
    assert.match(stats[2], /Активные задачи\s*0\b/)
    assert.match(stats[3], /Просроченные задачи\s*0\b/)

    // Шаг 12: выход и попытка вернуться назад / открыть защищённую страницу
    await logoutUi()
    await page.goBack()
    await pause(300)
    if (!page.url().includes('/login')) {
      await page.goto(`${BASE_URL}/vacancies`, { waitUntil: 'networkidle' })
    }
    assert.ok(page.url().includes('/login'), `Ожидался экран входа, получено: ${page.url()}`)
    await page.locator('.auth-panel').waitFor({ state: 'visible' })
    await page.goto(`${BASE_URL}/tasks`, { waitUntil: 'networkidle' })
    assert.ok(page.url().includes('/login'))
    await page.locator('.auth-panel').waitFor({ state: 'visible' })
  })

  // =========================================================================
  await runTest(14, 'Удаление карточки и проверка целостности данных', async () => {
    await loginUi(ACCOUNTS.first.email, ACCOUNTS.first.password)
    const cardsBefore = await api('GET', '/cards?archived=false')
    const archivedBefore = await api('GET', '/cards?archived=true')
    const totalCardsBefore = cardsBefore.length + archivedBefore.length

    // Шаг 1: создать карточку
    await page.locator('.kanban').waitFor({ state: 'visible' })
    await page.getByRole('button', { name: 'Добавить вакансию' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новая вакансия' }).waitFor({ state: 'visible' })
    await page.locator('#vacancy-title').fill('Тестовая вакансия для проверки удаления')
    await page.locator('#vacancy-company').fill('ООО Тест')
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Вакансия добавлена')
    await page.locator('.vacancy-card', { hasText: 'Тестовая вакансия для проверки удаления' }).waitFor({ state: 'visible' })

    // Шаг 2: создать контакт «Иван Петров» в меню «Контакты»
    await menu('Контакты')
    await page.waitForURL('**/contacts')
    await page.getByRole('button', { name: 'Добавить контакт' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новый контакт' }).waitFor({ state: 'visible' })
    await page.locator('#contact-name').fill('Иван Петров')
    await page.locator('#contact-company').fill('ООО Тест')
    await page.locator('#contact-position').fill('HR-менеджер')
    await page.locator('#contact-type').selectOption('email')
    await page.locator('#contact-value').fill('ivan.test@example.com')
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Контакт добавлен')
    await page.locator('.contact-card', { hasText: 'Иван Петров' }).waitFor({ state: 'visible' })

    // Шаг 3: привязать существующий контакт к карточке вакансии
    await menu('Вакансии')
    await page.locator('.vacancy-card', { hasText: 'Тестовая вакансия для проверки удаления' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'Тестовая вакансия для проверки удаления' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-panel').getByRole('button', { name: 'Добавить контакт' }).click()
    await page.locator('.modal-panel', { hasText: 'Новый контакт' }).waitFor({ state: 'visible' })
    await page.locator('#contact-existing option', { hasText: 'Иван Петров' }).waitFor({ state: 'attached' })
    const existingValue = await page.locator('#contact-existing option', { hasText: 'Иван Петров' }).getAttribute('value')
    await page.locator('#contact-existing').selectOption(existingValue)
    await page.locator('.link-preview', { hasText: 'Иван Петров' }).waitFor({ state: 'visible' })
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Контакт привязан к вакансии')
    await page.locator('.drawer-panel .contact-row', { hasText: 'Иван Петров' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })

    // Шаг 4: создать заметку, связанную с карточкой
    await menu('Заметки')
    await page.waitForURL('**/notes')
    await page.getByRole('button', { name: 'Создать заметку' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новая заметка' }).waitFor({ state: 'visible' })
    await page.locator('#note-title').fill('Заметка для проверки удаления')
    await page.locator('#note-description').fill('Проверка сохранения заметки после удаления карточки')
    const noteTargetLabel = 'ООО Тест · Тестовая вакансия для проверки удаления'
    await page.locator('#note-card option', { hasText: noteTargetLabel }).waitFor({ state: 'attached' })
    await page.locator('#note-card').selectOption({ label: noteTargetLabel })
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Заметка создана')
    await page.locator('.note-card', { hasText: 'Заметка для проверки удаления' }).waitFor({ state: 'visible' })

    // Шаг 5: создать задачу, связанную с карточкой
    await menu('Задачи')
    await page.waitForURL('**/tasks')
    await page.getByRole('button', { name: 'Создать задачу' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новая задача' }).waitFor({ state: 'visible' })
    await page.locator('#task-name').fill('Задача для проверки удаления')
    await page.locator('#task-description').fill('Проверка сохранения задачи после удаления карточки')
    await page.locator('#task-card option', { hasText: noteTargetLabel }).waitFor({ state: 'attached' })
    await page.locator('#task-card').selectOption({ label: noteTargetLabel })
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Задача создана')
    await page.locator('.tasks-table tbody tr', { hasText: 'Задача для проверки удаления' }).waitFor({ state: 'visible' })

    // Шаг 6: повторно открыть карточку и проверить связи
    await menu('Вакансии')
    await page.locator('.vacancy-card', { hasText: 'Тестовая вакансия для проверки удаления' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'Тестовая вакансия для проверки удаления' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-panel .contact-row', { hasText: 'Иван Петров' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-panel .task-card', { hasText: 'Задача для проверки удаления' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-panel .note-item', { hasText: 'Заметка для проверки удаления' }).waitFor({ state: 'visible' })
    await shoot('14-linked-card.png', {
      highlights: [
        page.locator('.drawer-panel .contact-row', { hasText: 'Иван Петров' }),
        page.locator('.drawer-panel .task-card', { hasText: 'Задача для проверки удаления' }),
        page.locator('.drawer-panel .note-item', { hasText: 'Заметка для проверки удаления' }),
      ],
      padding: 18,
      viewportHeight: 1240,
      scrollBody: page.locator('.drawer-body'),
    })

    // Шаг 7: удалить карточку
    await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
    await page.locator('.form-foot__left').getByRole('button', { name: 'Удалить вакансию' }).click()
    const confirmDialog = page.locator('.modal-panel--sm', { hasText: 'Удалить вакансию?' })
    await confirmDialog.waitFor({ state: 'visible' })
    await shoot('14b-delete-card.png', {
      container: confirmDialog,
      highlights: [confirmDialog.locator('.confirm-actions button').nth(1)],
      padding: 14,
    })
    await clickConfirm()
    await confirmDialog.waitFor({ state: 'hidden' })
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
    await expectToast('Вакансия удалена')
    await page.locator('.vacancy-card', { hasText: 'Тестовая вакансия для проверки удаления' }).waitFor({ state: 'detached' })

    // Шаг 8: контакт остался и доступен для редактирования
    await menu('Контакты')
    await page.waitForURL('**/contacts')
    const contactRow = page.locator('.contact-card', { hasText: 'Иван Петров' })
    await contactRow.waitFor({ state: 'visible' })
    await contactRow.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать контакт' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#contact-name').inputValue(), 'Иван Петров')
    assert.equal(await page.locator('#contact-company').inputValue(), 'ООО Тест')
    assert.equal(await page.locator('#contact-value').inputValue(), 'ivan.test@example.com')
    await page.locator('.modal-panel .modal-foot button.btn-secondary', { hasText: 'Отмена' }).click()
    await waitModalClosed()

    // Шаг 9: заметка осталась, связь с удалённой карточкой отсутствует
    await menu('Заметки')
    await page.waitForURL('**/notes')
    const keptNote = page.locator('.note-card', { hasText: 'Заметка для проверки удаления' })
    await keptNote.waitFor({ state: 'visible' })
    assert.match(await keptNote.innerText(), /Без привязки к вакансии/)
    await keptNote.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать заметку' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#note-title').inputValue(), 'Заметка для проверки удаления')
    assert.equal(
      await page.locator('#note-description').inputValue(),
      'Проверка сохранения заметки после удаления карточки',
    )
    assert.match(await page.locator('#note-card option:checked').innerText(), /Без привязки к вакансии/)
    await page.locator('.modal-panel .modal-foot button.btn-secondary', { hasText: 'Отмена' }).click()
    await waitModalClosed()

    // Шаг 10: задача осталась, связь с удалённой карточкой отсутствует
    await menu('Задачи')
    await page.waitForURL('**/tasks')
    const keptTask = page.locator('.tasks-table tbody tr', { hasText: 'Задача для проверки удаления' })
    await keptTask.waitFor({ state: 'visible' })
    assert.match(await keptTask.innerText(), /Без привязки к вакансии/)
    assert.match(await keptTask.innerText(), /Активная/)
    await keptTask.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать задачу' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#task-name').inputValue(), 'Задача для проверки удаления')
    assert.equal(
      await page.locator('#task-description').inputValue(),
      'Проверка сохранения задачи после удаления карточки',
    )
    assert.match(await page.locator('#task-card option:checked').innerText(), /Без привязки к вакансии/)
    assert.match(await page.locator('.task-status-box').innerText(), /Активная/)
    await page.locator('.modal-panel .modal-foot button.btn-secondary', { hasText: 'Отмена' }).click()
    await waitModalClosed()

    // Шаг 11: дашборд не учитывает удалённую карточку
    await menu('Аналитика')
    await page.waitForURL('**/analytics')
    await page.locator('.stat-grid').waitFor({ state: 'visible' })
    const stats = await page.locator('.stat-card').allInnerTexts()
    assert.match(stats[0], new RegExp(`Всего вакансий\\s*${totalCardsBefore}\\b`))
    assert.match(stats[0], new RegExp(`${cardsBefore.length} на доске · ${archivedBefore.length} в архиве`))
    assert.equal(await page.locator('.bar-row', { hasText: 'Запланирован отклик' }).locator('.bar-row__count').innerText(), '1')
    assert.equal(await page.locator('.bar-row', { hasText: 'Собеседование' }).locator('.bar-row__count').innerText(), '1')
  })

  // =========================================================================
  await runTest(15, 'Проверка работы веб-интерфейса', async () => {
    // Шаги 1–2: веб-сервис открывается в браузере, рабочая область доступна после входа
    await go('/')
    await page.waitForURL('**/vacancies')
    await page.locator('.vacancies-page').waitFor({ state: 'visible' })
    assert.ok(await page.locator('.sidebar').isVisible())
    assert.ok(await page.locator('.topbar').isVisible())

    // Шаг 3: Kanban-доска и открытие карточки
    await page.locator('.kanban').waitFor({ state: 'visible' })
    assert.ok((await page.locator('.kanban-col').count()) === 7)
    assert.ok((await page.locator('.kanban .vacancy-card').count()) >= 3)
    await page.locator('.vacancy-card', { hasText: 'UX/UI-дизайнер' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'UX/UI-дизайнер' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
    await shoot('15-sidebar.png', {
      highlights: [page.locator('.sidebar__nav'), page.locator('.sidebar__user'), page.locator('.sidebar__logout')],
      container: '.sidebar',
      padding: 10,
      maxHeight: 620,
    })
    await shoot('15b-add-vacancy-button.png', {
      highlights: [page.locator('.page-head__actions .btn-primary')],
      padding: 18,
    })

    // Шаг 4: меню «Контакты»
    await menu('Контакты')
    await page.waitForURL('**/contacts')
    await page.locator('.contacts-page').waitFor({ state: 'visible' })
    const existingContact = page.locator('.contact-card').first()
    await existingContact.waitFor({ state: 'visible' })
    await existingContact.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать контакт' }).waitFor({ state: 'visible' })
    assert.ok((await page.locator('#contact-name').inputValue()).length > 0)
    await page.locator('.modal-panel .modal-foot button.btn-secondary', { hasText: 'Отмена' }).click()
    await waitModalClosed()

    // Шаг 5: меню «Заметки»
    await menu('Заметки')
    await page.waitForURL('**/notes')
    await page.locator('.notes-page').waitFor({ state: 'visible' })
    const existingNote = page.locator('.note-card', { hasText: 'Тестовая заметка' })
    await existingNote.waitFor({ state: 'visible' })
    await existingNote.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать заметку' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#note-title').inputValue(), 'Тестовая заметка')
    assert.ok((await page.locator('#note-description').inputValue()).length > 0)
    await page.locator('.modal-panel .modal-foot button.btn-secondary', { hasText: 'Отмена' }).click()
    await waitModalClosed()

    // Шаг 6: меню «Задачи»
    await menu('Задачи')
    await page.waitForURL('**/tasks')
    await page.locator('.tasks-page').waitFor({ state: 'visible' })
    const existingTaskRow = page.locator('.tasks-table tbody tr', { hasText: 'Отправить резюме' })
    await existingTaskRow.waitFor({ state: 'visible' })
    await existingTaskRow.getByRole('button', { name: 'Изменить' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать задачу' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#task-name').inputValue(), 'Отправить резюме')
    assert.ok((await page.locator('#task-description').inputValue()).length > 0)
    assert.match(await page.locator('.task-status-box').innerText(), /Активная/)
    await page.locator('.modal-panel .modal-foot button.btn-secondary', { hasText: 'Отмена' }).click()
    await waitModalClosed()

    // Шаг 7: аналитика
    await menu('Аналитика')
    await page.waitForURL('**/analytics')
    await page.locator('.stat-grid').waitFor({ state: 'visible' })
    assert.equal(await page.locator('.stat-card').count(), 4)
    assert.ok(await page.locator('.chart-card .bar-row').first().isVisible())
    assert.ok((await page.locator('.next-table tbody tr').count()) >= 1)

    // Шаг 8: создание тестовой карточки
    await menu('Вакансии')
    await page.waitForURL('**/vacancies')
    await page.getByRole('button', { name: 'Добавить вакансию' }).first().click()
    await page.locator('.modal-panel', { hasText: 'Новая вакансия' }).waitFor({ state: 'visible' })
    await page.locator('#vacancy-title').fill('Тестовая карточка интерфейса')
    await page.locator('#vacancy-company').fill('ООО Интерфейс')
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Вакансия добавлена')
    await page.locator('.vacancy-card', { hasText: 'Тестовая карточка интерфейса' }).waitFor({ state: 'visible' })

    // Шаг 9: редактирование описания и повторное открытие
    await page.locator('.vacancy-card', { hasText: 'Тестовая карточка интерфейса' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'Тестовая карточка интерфейса' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#vacancy-title').inputValue(), 'Тестовая карточка интерфейса')
    await page.locator('#vacancy-description').fill('Первичное описание вакансии')
    await modalSubmit()
    await waitModalClosed()
    await expectToast('Изменения сохранены')
    await page.locator('.drawer-description', { hasText: 'Первичное описание вакансии' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
    await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
    await page.locator('#vacancy-description').fill('Обновлённое описание после редактирования')
    await modalSubmit()
    await waitModalClosed()
    await page.locator('.drawer-description', { hasText: 'Обновлённое описание после редактирования' }).waitFor({ state: 'visible' })
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
    await page.locator('.vacancy-card', { hasText: 'Тестовая карточка интерфейса' }).click()
    await page.locator('.drawer-panel .drawer-title', { hasText: 'Тестовая карточка интерфейса' }).waitFor({ state: 'visible' })
    assert.match(await page.locator('.drawer-description').innerText(), /Обновлённое описание после редактирования/)
    await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
    await page.locator('.drawer-panel').waitFor({ state: 'hidden' })

    // Шаг 10: последовательные переходы по пунктам бокового меню
    for (const [name, url, selector] of [
      ['Вакансии', '/vacancies', '.vacancies-page'],
      ['Контакты', '/contacts', '.contacts-page'],
      ['Заметки', '/notes', '.notes-page'],
      ['Задачи', '/tasks', '.tasks-page'],
      ['Аналитика', '/analytics', '.analytics-page'],
    ]) {
      await menu(name)
      await page.waitForURL(`**${url}`)
      await page.locator(selector).waitFor({ state: 'visible' })
    }
  })

  fs.writeFileSync(
    path.join(SHOTS_DIR, 'pmi-results.json'),
    JSON.stringify({ date: new Date().toISOString(), results: testResults, shots }, null, 2),
    'utf-8',
  )
  console.log('\nВсе тесты 1–15 пройдены. Результаты:', testResults.length)
  const unexpected = consoleErrors.filter((text) => !/favicon|422|409|401/.test(text))
  if (unexpected.length) console.log('Ошибки консоли:', unexpected)
} catch (error) {
  console.error('\nPMI RUN FAILED:', error)
  try {
    await page.screenshot({ path: path.join(SHOTS_DIR, 'pmi-failure.png'), fullPage: false })
    console.error('URL:', page.url())
    console.error((await page.locator('body').innerText()).slice(0, 1800))
  } catch {
    // ignore
  }
  if (consoleErrors.length) console.error('Ошибки консоли:', consoleErrors)
  process.exitCode = 1
} finally {
  await browser.close()
}
