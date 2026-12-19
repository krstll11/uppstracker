export const WORK_FORMATS = [
  { value: 'remote', label: 'Удалённо' },
  { value: 'office', label: 'Офис' },
  { value: 'hybrid', label: 'Гибрид' },
]

export const CONTACT_TYPES = [
  { value: 'telegram', label: 'Telegram' },
  { value: 'email', label: 'Email' },
  { value: 'phone', label: 'Телефон' },
  { value: 'other', label: 'Другое' },
]

export const PERIOD_OPTIONS = [
  { value: 'week', label: 'Неделя' },
  { value: 'month', label: 'Месяц' },
  { value: 'all', label: 'Всё время' },
]

export const TASK_TABS = [
  { key: 'all', label: 'Все', countKey: 'all' },
  { key: 'active', label: 'Активные', countKey: 'active' },
  { key: 'overdue', label: 'Просроченные', countKey: 'overdue' },
  { key: 'completed', label: 'Завершённые', countKey: 'completed' },
]

// Цветовые тона колонок по позиции (0..6). Совпадают с палитрой макетов.
export const COLUMN_TONES = ['gray', 'blue', 'teal', 'purple', 'orange', 'green', 'red']

export const LINKED_FILTER_OPTIONS = [
  { value: 'all', label: 'Все' },
  { value: 'linked', label: 'С вакансией' },
  { value: 'unlinked', label: 'Без привязки' },
]
