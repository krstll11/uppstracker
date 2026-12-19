import dayjs from 'dayjs'
import 'dayjs/locale/ru'
import { plural } from '@/utils/format'

dayjs.locale('ru')

export { dayjs }

function valid(value) {
  if (!value) return null
  const parsed = dayjs(value)
  return parsed.isValid() ? parsed : null
}

export function toIso(value) {
  const parsed = valid(value)
  return parsed ? parsed.toISOString() : null
}

/** «13 ноября 2026» */
export function formatDate(value) {
  const parsed = valid(value)
  return parsed ? parsed.format('D MMMM YYYY') : '—'
}

/** «13 нояб. 2026» или «13 нояб.» */
export function formatDateShort(value, { year = false } = {}) {
  const parsed = valid(value)
  if (!parsed) return '—'
  return parsed.format(year ? 'D MMM YYYY' : 'D MMM')
}

/** «13 ноября 2026 · 18:00» */
export function formatDateTime(value) {
  const parsed = valid(value)
  return parsed ? parsed.format('D MMMM YYYY · HH:mm') : '—'
}

/** «Сегодня, 18:00», «Вчера, 18:00», «16 нояб., 12:00», «16 нояб. 2027, 12:00» */
export function formatMoment(value, nowValue = new Date()) {
  const parsed = valid(value)
  if (!parsed) return '—'
  const now = dayjs(nowValue)
  const time = parsed.format('HH:mm')
  if (parsed.isSame(now, 'day')) return `Сегодня, ${time}`
  if (parsed.isSame(now.add(1, 'day'), 'day')) return `Завтра, ${time}`
  if (parsed.isSame(now.subtract(1, 'day'), 'day')) return `Вчера, ${time}`
  if (parsed.year() === now.year()) return `${parsed.format('D MMM')}, ${time}`
  return `${parsed.format('D MMM YYYY')}, ${time}`
}

/** Длительность просрочки: «1 день», «3 часа», «15 минут» */
export function overdueDuration(dueValue, nowValue = new Date()) {
  const due = valid(dueValue)
  if (!due) return ''
  const now = dayjs(nowValue)
  const diffMs = Math.max(0, now.diff(due))
  const days = Math.floor(diffMs / 86_400_000)
  if (days >= 1) return `${days} ${plural(days, ['день', 'дня', 'дней'])}`
  const hours = Math.floor(diffMs / 3_600_000)
  if (hours >= 1) return `${hours} ${plural(hours, ['час', 'часа', 'часов'])}`
  const minutes = Math.max(1, Math.floor(diffMs / 60_000))
  return `${minutes} ${plural(minutes, ['минута', 'минуты', 'минут'])}`
}

export function isPast(value, nowValue = new Date()) {
  const parsed = valid(value)
  return Boolean(parsed && parsed.isBefore(dayjs(nowValue)))
}

export function isToday(value, nowValue = new Date()) {
  const parsed = valid(value)
  return Boolean(parsed && parsed.isSame(dayjs(nowValue), 'day'))
}

/** Осталось времени до срока: «Осталось 5 часов», «Осталось 20 минут» или null */
export function remainingLabel(value, nowValue = new Date()) {
  const parsed = valid(value)
  if (!parsed) return null
  const now = dayjs(nowValue)
  if (parsed.isBefore(now)) return null
  const diffMinutes = parsed.diff(now, 'minute')
  if (diffMinutes < 60) {
    const minutes = Math.max(1, diffMinutes)
    return `Осталось ${minutes} ${plural(minutes, ['минута', 'минуты', 'минут'])}`
  }
  const hours = parsed.diff(now, 'hour')
  if (hours < 24) {
    return `Осталось ${hours} ${plural(hours, ['час', 'часа', 'часов'])}`
  }
  return null
}

/** Значение для <input type="datetime-local"> из ISO */
export function toLocalInput(value) {
  const parsed = valid(value)
  return parsed ? parsed.format('YYYY-MM-DDTHH:mm') : ''
}

/** ISO из значения <input type="datetime-local"> */
export function fromLocalInput(value) {
  if (!value) return null
  const parsed = valid(value)
  return parsed ? parsed.toISOString() : null
}

/** Разбивает ISO на локальные дату и время для двух полей формы */
export function splitLocalDateTime(value) {
  const parsed = valid(value)
  if (!parsed) return { date: '', time: '' }
  return { date: parsed.format('YYYY-MM-DD'), time: parsed.format('HH:mm') }
}

/** Собирает локальные дату и время в ISO; если дата не задана — null */
export function combineLocalDateTime(date, time) {
  if (!date) return null
  const parsed = dayjs(`${date}T${time || '18:00'}`)
  return parsed.isValid() ? parsed.toISOString() : null
}

export function formatMonthYear(value = new Date()) {
  const text = dayjs(value).format('MMMM YYYY')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function formatNumber(value) {
  return new Intl.NumberFormat('ru-RU').format(Number(value) || 0)
}
