// Сквозной smoke-тест основных пользовательских сценариев через реальный браузер.
// Запуск: node e2e/smoke.mjs
// Требуется: запущенный backend (по умолчанию http://127.0.0.1:8010) и frontend (http://127.0.0.1:5180).
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import fs from 'node:fs'

const BASE_URL = process.env.E2E_BASE_URL || 'http://127.0.0.1:5180'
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

const stamp = Date.now()
const user = {
  name: 'Игорь Тестов',
  email: `e2e_${stamp}@example.com`,
  password: 'password123',
}

const browser = await chromium.launch({ executablePath, headless: true })
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  locale: 'ru-RU',
  timezoneId: 'Asia/Yekaterinburg',
})
const page = await context.newPage()
page.setDefaultTimeout(12000)

const consoleErrors = []
page.on('console', (message) => {
  if (message.type() === 'error') consoleErrors.push(message.text())
})
page.on('pageerror', (error) => consoleErrors.push(String(error)))

const step = (name) => console.log(`• ${name}`)

async function expectToast(text) {
  await page.locator('.toast', { hasText: text }).first().waitFor({ state: 'visible' })
}

async function clickConfirm() {
  await page.locator('.modal-panel--sm .confirm-actions button').last().click()
}

async function selectOptionByLabel(selectLocator, label) {
  await selectLocator.selectOption({ label })
}

try {
  // 1. Регистрация нового пользователя через интерфейс
  step('Регистрация через интерфейс')
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' })
  await page.getByRole('tab', { name: 'Регистрация' }).click()
  await page.locator('#auth-name').fill(user.name)
  await page.locator('#auth-email').fill(user.email)
  await page.locator('#auth-password').fill(user.password)
  await page.getByRole('button', { name: 'Создать аккаунт' }).click()
  await page.waitForURL('**/vacancies')
  await page.locator('.board-empty').waitFor({ state: 'visible' })
  assert.match(await page.locator('.board-empty').innerText(), /Всё начинается с одной вакансии/)

  // 2. Создание первой вакансии с контактом HR
  step('Создание вакансии с контактом HR')
  await page.getByRole('button', { name: 'Добавить вакансию' }).first().click()
  await page.locator('.modal-panel', { hasText: 'Новая вакансия' }).waitFor({ state: 'visible' })
  await page.locator('#vacancy-title').fill('Product designer')
  await page.locator('#vacancy-company').fill('Яндекс')
  await page.locator('#vacancy-salary').fill('180000')
  await page.locator('#vacancy-format').selectOption('remote')
  await page.locator('#vacancy-url').fill('https://hh.ru/vacancy/123456')
  await page.locator('#vacancy-description').fill('Проектировать сценарии поиска и проверять гипотезы.')
  await page.locator('#vacancy-contact-name').fill('Анна Смирнова')
  await page.locator('#vacancy-contact-value').fill('@anna_hr')
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await page.locator('.vacancy-card', { hasText: 'Product designer' }).waitFor({ state: 'visible' })
  await expectToast('Вакансия добавлена')
  assert.match(await page.locator('.toolbar__count').innerText(), /1 вакансия/)

  // 3. Карточка вакансии: смена этапа, контакты, задачи, заметки
  step('Открытие карточки вакансии и смена этапа')
  await page.locator('.vacancy-card', { hasText: 'Product designer' }).click()
  await page.locator('.drawer-panel .drawer-title').waitFor({ state: 'visible' })
  assert.equal(await page.locator('.drawer-title').innerText(), 'Product designer')
  assert.match(await page.locator('.contact-row').first().innerText(), /Анна Смирнова/)
  assert.match(await page.locator('.contact-row').first().innerText(), /Telegram · @anna_hr/)

  const appliedColumnValue = await page
    .locator('.stage-select__control option', { hasText: 'Отклик отправлен' })
    .getAttribute('value')
  await selectOptionByLabel(page.locator('.stage-select__control'), 'Отклик отправлен')
  await expectToast('Этап изменён: Отклик отправлен')
  await page.waitForFunction(
    () => !document.querySelector('.drawer-info')?.textContent.includes('Ещё не отправлен'),
  )
  assert.equal(await page.locator('.stage-select__control').inputValue(), appliedColumnValue)

  step('Добавление задачи в карточке вакансии')
  await page.locator('.drawer-panel').getByRole('button', { name: 'Добавить задачу' }).click()
  await page.locator('.modal-panel', { hasText: 'Новая задача' }).waitFor({ state: 'visible' })
  const today = await page.evaluate(() => {
    const d = new Date()
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
  })
  await page.locator('#task-name').fill('Тестовое задание')
  await page.locator('#task-due-date').fill(today)
  await page.locator('#task-due-time').fill('18:00')
  await page.locator('#task-description').fill('Подготовить прототип и описание логики.')
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await page.locator('.task-card', { hasText: 'Тестовое задание' }).waitFor({ state: 'visible' })
  await expectToast('Задача создана')

  step('Добавление заметки в карточке вакансии')
  const notesSection = page.locator('.drawer-section--flat', { hasText: 'Заметки' })
  await notesSection.getByRole('button', { name: 'Добавить', exact: true }).click()
  await page.locator('.modal-panel', { hasText: 'Новая заметка' }).waitFor({ state: 'visible' })
  await page.locator('#note-title').fill('Подготовка к интервью')
  await page.locator('#note-description').fill('Повторить вопросы о процессах и ожиданиях.')
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await page.locator('.note-item', { hasText: 'Подготовка к интервью' }).waitFor({ state: 'visible' })
  await expectToast('Заметка создана')

  step('Добавление контакта и привязка существующего контакта из карточки')
  await page.locator('.drawer-panel').getByRole('button', { name: 'Добавить контакт' }).click()
  await page.locator('.modal-panel', { hasText: 'Новый контакт' }).waitFor({ state: 'visible' })
  await page.locator('#contact-name').fill('Иван Рекрутер')
  await page.locator('#contact-company').fill('Яндекс')
  await page.locator('#contact-position').fill('Recruiter')
  await page.locator('#contact-value').fill('@ivan_hr')
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await page.locator('.contact-row', { hasText: 'Иван Рекрутер' }).waitFor({ state: 'visible' })
  await expectToast('Контакт добавлен')

  await page.locator('.drawer-panel').getByRole('button', { name: 'Добавить контакт' }).click()
  await page.locator('.modal-panel', { hasText: 'Новый контакт' }).waitFor({ state: 'visible' })
  const existingSelect = page.locator('#contact-existing')
  const existingValue = await existingSelect.locator('option', { hasText: 'Иван Рекрутер' }).getAttribute('value')
  await existingSelect.selectOption(existingValue)
  await page.locator('.link-preview', { hasText: 'Иван Рекрутер' }).waitFor({ state: 'visible' })
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await expectToast('Контакт привязан к вакансии')

  // 4. Уведомления и переход к связанной задаче
  step('Уведомления: список, прочтение и переход к задаче')
  await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
  await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
  await page.locator('.topbar__bell').click()
  await page.locator('.notif-panel').waitFor({ state: 'visible' })
  await page.locator('.notif-item--unread').first().waitFor({ state: 'visible' })
  const unreadBefore = await page.locator('.notif-item--unread').count()
  assert.ok(unreadBefore >= 1, 'Ожидалось хотя бы одно непрочитанное уведомление')
  await page.locator('.notif-item--unread').first().click()
  await page.waitForURL('**/tasks**')
  await page.locator('.modal-panel', { hasText: 'Редактировать задачу' }).waitFor({ state: 'visible' })
  assert.equal(await page.locator('#task-name').inputValue(), 'Тестовое задание')
  await page.keyboard.press('Escape')
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await page.locator('.tasks-table').waitFor({ state: 'visible' })

  // 5. Задачи: завершение и возврат в работу
  step('Задачи: завершение и возврат в работу')
  const firstTaskRow = page.locator('.tasks-table tbody tr').first()
  await firstTaskRow.locator('.task-check').click()
  await expectToast('Задача завершена')
  await page.waitForFunction(() =>
    document.querySelector('.tasks-table tbody tr .task-check')?.classList.contains('is-checked'),
  )
  await page.locator('.tasks-table tbody tr .task-check').first().click()
  await expectToast('Задача возвращена в работу')
  await page.waitForFunction(
    () =>
      !document.querySelector('.tasks-table tbody tr .task-check')?.classList.contains('is-checked'),
  )

  // 6. Заметки: редактирование и удаление
  step('Заметки: редактирование и удаление')
  await page.locator('.sidebar').getByRole('link', { name: 'Заметки' }).click()
  await page.waitForURL('**/notes')
  const noteCard = page.locator('.note-card', { hasText: 'Подготовка к интервью' })
  await noteCard.waitFor({ state: 'visible' })
  await noteCard.getByRole('button', { name: 'Изменить' }).click()
  await page.locator('.modal-panel', { hasText: 'Редактировать заметку' }).waitFor({ state: 'visible' })
  await page.locator('#note-title').fill('Подготовка к интервью обновлена')
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await page.locator('.note-card', { hasText: 'Подготовка к интервью обновлена' }).waitFor({ state: 'visible' })
  await expectToast('Заметка сохранена')
  await page
    .locator('.note-card', { hasText: 'Подготовка к интервью обновлена' })
    .getByRole('button', { name: 'Удалить' })
    .click()
  await page.locator('.modal-panel--sm').waitFor({ state: 'visible' })
  await clickConfirm()
  await page.locator('.modal-panel--sm').waitFor({ state: 'hidden' })
  await expectToast('Заметка удалена')
  await page.locator('.note-card', { hasText: 'Подготовка к интервью обновлена' }).waitFor({ state: 'detached' })

  // 7. Контакты: редактирование и удаление
  step('Контакты: редактирование и удаление')
  await page.locator('.sidebar').getByRole('link', { name: 'Контакты' }).click()
  await page.waitForURL('**/contacts')
  const annaRow = page.locator('.contact-card', { hasText: 'Анна Смирнова' })
  await annaRow.waitFor({ state: 'visible' })
  await annaRow.getByRole('button', { name: 'Изменить' }).click()
  await page.locator('.modal-panel', { hasText: 'Редактировать контакт' }).waitFor({ state: 'visible' })
  await page.locator('#contact-position').fill('Lead HR')
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await expectToast('Контакт сохранён')
  await page.locator('.contact-card', { hasText: 'Анна Смирнова' }).locator('.contact-card__meta', { hasText: 'Lead HR' }).waitFor({ state: 'visible' })

  const ivanRow = page.locator('.contact-card', { hasText: 'Иван Рекрутер' })
  await ivanRow.getByRole('button', { name: 'Удалить' }).click()
  await page.locator('.modal-panel--sm').waitFor({ state: 'visible' })
  await clickConfirm()
  await page.locator('.modal-panel--sm').waitFor({ state: 'hidden' })
  await expectToast('Контакт удалён')
  await ivanRow.waitFor({ state: 'detached' })

  // 8. Доска: вторая вакансия, drag-and-drop, редактирование
  step('Доска: вторая вакансия, drag-and-drop и редактирование')
  await page.locator('.sidebar').getByRole('link', { name: 'Вакансии' }).click()
  await page.waitForURL('**/vacancies')
  await page.locator('.kanban').waitFor({ state: 'visible' })

  await page.getByRole('button', { name: 'Добавить вакансию' }).first().click()
  await page.locator('.modal-panel', { hasText: 'Новая вакансия' }).waitFor({ state: 'visible' })
  await page.locator('#vacancy-title').fill('UX researcher')
  await page.locator('#vacancy-company').fill('МТС')
  await page.locator('#vacancy-format').selectOption('office')
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await page.locator('.vacancy-card', { hasText: 'UX researcher' }).waitFor({ state: 'visible' })
  await expectToast('Вакансия добавлена')

  // Перетаскиваем первую вакансию из «Отклик отправлен» в «Запланирован отклик»
  const firstCard = page.locator('.vacancy-card', { hasText: 'Product designer' })
  const plannedColumn = page.locator('.kanban-col', { hasText: 'Запланирован отклик' })
  await firstCard.dragTo(plannedColumn, { targetPosition: { x: 100, y: 180 } })
  await expectToast('Вакансия перемещена: Запланирован отклик')
  await plannedColumn.locator('.vacancy-card', { hasText: 'Product designer' }).waitFor({ state: 'visible' })

  // Редактирование вакансии из карточки
  await plannedColumn.locator('.vacancy-card', { hasText: 'Product designer' }).click()
  await page.locator('.drawer-panel .drawer-title').waitFor({ state: 'visible' })
  await page.locator('.drawer-footer').getByRole('button', { name: 'Редактировать' }).click()
  await page.locator('.modal-panel', { hasText: 'Редактировать вакансию' }).waitFor({ state: 'visible' })
  await page.locator('#vacancy-title').fill('Senior Product designer')
  await page.locator('.modal-panel .modal-foot button[type=submit]').click()
  await page.locator('.modal-panel').waitFor({ state: 'hidden' })
  await expectToast('Изменения сохранены')
  await page.locator('.drawer-panel .drawer-title', { hasText: 'Senior Product designer' }).waitFor({ state: 'visible' })
  await page.locator('.drawer-top button[aria-label="Закрыть"]').click()
  await page.locator('.drawer-panel').waitFor({ state: 'hidden' })

  // 9. Архив: архивация, восстановление, удаление
  step('Архив: архивация, восстановление и удаление')
  await page.locator('.vacancy-card', { hasText: 'UX researcher' }).click()
  await page.locator('.drawer-panel .drawer-title').waitFor({ state: 'visible' })
  await page.locator('.drawer-top').getByRole('button', { name: 'В архив' }).click()
  await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
  await expectToast('Вакансия перенесена в архив')
  await page.locator('.kanban .vacancy-card', { hasText: 'UX researcher' }).waitFor({ state: 'detached' })

  await page.locator('.underline-tab', { hasText: 'Архив' }).click()
  await page.waitForURL('**/archive')
  await page.locator('.archive-card', { hasText: 'UX researcher' }).waitFor({ state: 'visible' })
  await page.locator('.archive-card', { hasText: 'UX researcher' }).getByRole('button', { name: 'Восстановить' }).click()
  await expectToast('Вакансия возвращена на доску')
  await page.locator('.empty-state', { hasText: 'В архиве пока пусто' }).waitFor({ state: 'visible' })

  await page.getByRole('link', { name: 'На доску вакансий' }).click()
  await page.waitForURL('**/vacancies')
  await page.locator('.kanban').waitFor({ state: 'visible' })
  await page.locator('.vacancy-card', { hasText: 'UX researcher' }).click()
  await page.locator('.drawer-top').getByRole('button', { name: 'В архив' }).click()
  await page.locator('.drawer-panel').waitFor({ state: 'hidden' })
  await expectToast('Вакансия перенесена в архив')

  await page.locator('.underline-tab', { hasText: 'Архив' }).click()
  await page.waitForURL('**/archive')
  await page.locator('.archive-card', { hasText: 'UX researcher' }).waitFor({ state: 'visible' })
  await page.locator('.archive-card', { hasText: 'UX researcher' }).getByRole('button', { name: 'Удалить вакансию' }).click()
  await page.locator('.modal-panel--sm').waitFor({ state: 'visible' })
  await clickConfirm()
  await page.locator('.modal-panel--sm').waitFor({ state: 'hidden' })
  await expectToast('Вакансия удалена')
  await page.locator('.empty-state', { hasText: 'В архиве пока пусто' }).waitFor({ state: 'visible' })

  // 10. Аналитика
  step('Аналитика и переключение периода')
  await page.locator('.sidebar').getByRole('link', { name: 'Аналитика' }).click()
  await page.waitForURL('**/analytics')
  await page.locator('.stat-grid').waitFor({ state: 'visible' })
  const stats = await page.locator('.stat-card').allInnerTexts()
  assert.match(stats[0], /Всего вакансий\s*1\b/)
  assert.match(stats[1], /Отправлено откликов\s*1\b/)
  assert.match(stats[2], /Активные задачи\s*1\b/)
  // Задача была создана на сегодняшний дедлайн 18:00, поэтому после возврата в работу она просрочена
  assert.match(stats[3], /Просроченные задачи\s*1\b/)
  await page.locator('.chart-card').waitFor({ state: 'visible' })
  await page.getByRole('button', { name: 'Неделя' }).click()
  await page.locator('.period-btn.is-active', { hasText: 'Неделя' }).waitFor({ state: 'visible' })
  await page.locator('.stat-grid').waitFor({ state: 'visible' })
  await page.getByRole('button', { name: 'Всё время' }).click()
  await page.locator('.period-btn.is-active', { hasText: 'Всё время' }).waitFor({ state: 'visible' })

  // 11. Профиль
  step('Профиль: изменение имени')
  await page.locator('.sidebar').getByRole('link', { name: /Личный кабинет/ }).click()
  await page.waitForURL('**/profile')
  await page.locator('#profile-name').fill('Игорь Обновлённый')
  await page.getByRole('button', { name: 'Сохранить изменения' }).click()
  await expectToast('Изменения сохранены')
  await page.locator('.sidebar__user-name', { hasText: 'Игорь Обновлённый' }).waitFor({ state: 'visible' })
  assert.match(await page.locator('#profile-email').inputValue(), /e2e_/)

  // 12. Выход и повторный вход — данные сохраняются
  step('Выход и повторный вход')
  await page.locator('.sidebar__logout').click()
  await page.waitForURL('**/login')
  await page.locator('#auth-email').fill(user.email)
  await page.locator('#auth-password').fill(user.password)
  await page.getByRole('button', { name: 'Войти' }).click()
  await page.waitForURL('**/vacancies')
  await page.locator('.vacancy-card', { hasText: 'Senior Product designer' }).waitFor({ state: 'visible' })
  assert.match(await page.locator('.vacancy-card', { hasText: 'Senior Product designer' }).innerText(), /Яндекс/)

  console.log('E2E smoke: все шаги пройдены успешно')
  console.log('Пользователь:', user.email, '/', user.password)
  const unexpected = consoleErrors.filter((text) => !/favicon/.test(text))
  if (unexpected.length) {
    console.log('Ошибки консоли:', unexpected)
  }
} catch (error) {
  console.error('E2E smoke FAILED:', error)
  try {
    await page.screenshot({ path: 'e2e-failure.png', fullPage: false })
    console.error('URL:', page.url())
    console.error('Текст страницы:', (await page.locator('body').innerText()).slice(0, 1500))
  } catch {
    // ignore screenshot errors
  }
  if (consoleErrors.length) console.error('Ошибки консоли:', consoleErrors)
  process.exitCode = 1
} finally {
  await browser.close()
}
