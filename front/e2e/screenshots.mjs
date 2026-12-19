// Снимает скриншоты основных экранов в desktop-разрешении 1440x900.
// Запуск: node e2e/screenshots.mjs [outputDir]
// Требуется запущенный backend (VITE_API_PROXY_TARGET / 8010) и frontend (5180).
import { chromium } from 'playwright-core'
import fs from 'node:fs'
import path from 'node:path'

const BASE_URL = process.env.E2E_BASE_URL || 'http://127.0.0.1:5180'
const API_URL = process.env.E2E_API_URL || 'http://127.0.0.1:8010/api/v1'
const OUT_DIR = path.resolve(process.argv[2] || 'screenshots')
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

fs.mkdirSync(OUT_DIR, { recursive: true })

const loginResponse = await fetch(`${API_URL}/auth/login`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email: 'demo@jobflow.ru', password: 'demo12345' }),
})
if (!loginResponse.ok) {
  throw new Error(`Не удалось войти демо-пользователем: ${loginResponse.status}`)
}
const session = await loginResponse.json()

const browser = await chromium.launch({ executablePath, headless: true })
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  locale: 'ru-RU',
  timezoneId: 'Asia/Yekaterinburg',
})
await context.addInitScript(
  ([token, user]) => {
    localStorage.setItem('jobflow_token', token)
    localStorage.setItem('jobflow_user', JSON.stringify(user))
  },
  [session.access_token, session.user],
)

const page = await context.newPage()
const consoleErrors = []
page.on('console', (message) => {
  if (message.type() === 'error') consoleErrors.push(message.text())
})
page.on('pageerror', (error) => consoleErrors.push(String(error)))

async function capture(name, url, waitFor) {
  await page.goto(`${BASE_URL}${url}`, { waitUntil: 'networkidle' })
  if (waitFor) await page.waitForSelector(waitFor, { timeout: 10000 })
  await page.waitForTimeout(350)
  const file = path.join(OUT_DIR, `${name}.png`)
  await page.screenshot({ path: file, fullPage: false })
  console.log('saved', file)
}

await capture('01-vacancies', '/vacancies', '.kanban')

// Карточка вакансии (drawer)
await page.locator('.vacancy-card', { hasText: 'Яндекс' }).first().click()
await page.waitForSelector('.drawer-panel .drawer-title', { timeout: 8000 })
await page.waitForTimeout(250)
await page.screenshot({ path: path.join(OUT_DIR, '02-drawer.png') })
console.log('saved', path.join(OUT_DIR, '02-drawer.png'))

// Форма редактирования вакансии
await page.getByRole('button', { name: 'Редактировать' }).click()
await page.waitForSelector('.modal-panel', { timeout: 5000 })
await page.waitForTimeout(250)
await page.screenshot({ path: path.join(OUT_DIR, '03-vacancy-edit.png') })
console.log('saved', path.join(OUT_DIR, '03-vacancy-edit.png'))
await page.keyboard.press('Escape')
await page.waitForTimeout(200)
await page.keyboard.press('Escape')

await capture('04-analytics', '/analytics', '.stat-grid')
await capture('05-tasks', '/tasks', '.tasks-table')
await capture('06-contacts', '/contacts', '.contacts-list')
await capture('07-notes', '/notes', '.notes-list')
await capture('08-archive', '/archive', '.archive-card')
await capture('09-profile', '/profile', '.profile-card')

// Уведомления
await page.goto(`${BASE_URL}/vacancies`, { waitUntil: 'networkidle' })
await page.locator('.topbar__bell').click()
await page.waitForTimeout(450)
await page.screenshot({ path: path.join(OUT_DIR, '10-notifications.png') })
console.log('saved', path.join(OUT_DIR, '10-notifications.png'))

// Экран входа/регистрации без сессии
const anon = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  locale: 'ru-RU',
  timezoneId: 'Asia/Yekaterinburg',
})
const anonPage = await anon.newPage()
await anonPage.goto(`${BASE_URL}/login?mode=register`, { waitUntil: 'networkidle' })
await anonPage.waitForTimeout(300)
await anonPage.screenshot({ path: path.join(OUT_DIR, '11-register.png') })
console.log('saved', path.join(OUT_DIR, '11-register.png'))
await anon.close()

console.log('console errors:', consoleErrors.length ? consoleErrors : 'none')
await browser.close()
