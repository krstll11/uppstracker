import { CONTACT_TYPES, COLUMN_TONES, WORK_FORMATS } from '@/utils/constants'

export function plural(count, forms) {
  const n = Math.abs(Number(count) || 0)
  const mod10 = n % 10
  const mod100 = n % 100
  if (mod10 === 1 && mod100 !== 11) return forms[0]
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return forms[1]
  return forms[2]
}

export function formatCount(count, forms) {
  return `${count} ${plural(count, forms)}`
}

export function formatSalary(value) {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  if (!Number.isFinite(number)) return null
  return `${new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 }).format(number)} ₽`
}

export function workFormatLabel(code) {
  return WORK_FORMATS.find((item) => item.value === code)?.label || null
}

export function contactTypeLabel(code) {
  return CONTACT_TYPES.find((item) => item.value === code)?.label || 'Контакт'
}

export function contactHref(type, value) {
  const clean = String(value || '').trim()
  if (!clean) return null
  if (type === 'email') return `mailto:${clean}`
  if (type === 'phone') return `tel:${clean.replace(/[^\d+]/g, '')}`
  if (type === 'telegram') {
    const handle = clean.replace(/^https?:\/\/t\.me\//i, '').replace(/^@/, '')
    return `https://t.me/${handle}`
  }
  if (/^https?:\/\//i.test(clean)) return clean
  return null
}

export function contactLine(contact) {
  if (!contact) return ''
  return `${contactTypeLabel(contact.contact_type)} · ${contact.contact_value}`
}

export function toneByPosition(position) {
  const index = Number(position)
  if (!Number.isFinite(index)) return 'gray'
  return COLUMN_TONES[index] || 'gray'
}

export function toneClass(tone) {
  return `tone-${tone || 'gray'}`
}

export function hostLabel(url, maxLength = 34) {
  if (!url) return ''
  try {
    const parsed = new URL(url)
    const withoutProtocol = `${parsed.hostname.replace(/^www\./, '')}${parsed.pathname}${parsed.search}`
    const clean = withoutProtocol.replace(/\/$/, '')
    return clean.length > maxLength ? `${clean.slice(0, maxLength - 1)}…` : clean
  } catch {
    return url.length > maxLength ? `${url.slice(0, maxLength - 1)}…` : url
  }
}

export function initials(name) {
  const parts = String(name || '')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
  if (!parts.length) return 'JF'
  return parts
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}

export function errorBoxFromApi(apiError, fallbackTitle = 'Не удалось выполнить действие') {
  const status = apiError?.status
  const message = apiError?.message || 'Попробуйте ещё раз.'
  if (status === 401) {
    return { title: 'Не удалось войти', message: 'Проверьте email и пароль и попробуйте снова.' }
  }
  if (status === 409) {
    return {
      title: 'Этот email уже используется',
      message: 'Войдите в аккаунт или укажите другой адрес.',
    }
  }
  if (status === 429) {
    return { title: 'Слишком много попыток', message }
  }
  return { title: fallbackTitle, message }
}
