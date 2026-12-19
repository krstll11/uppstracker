<script setup>
import { computed } from 'vue'
import { GripVertical } from 'lucide-vue-next'
import { dayjs, formatDateShort, formatMoment, overdueDuration } from '@/utils/date'
import { formatSalary, toneByPosition, toneClass } from '@/utils/format'

const props = defineProps({
  card: { type: Object, required: true },
  column: { type: Object, default: null },
  now: { type: [Date, Number, String], default: () => Date.now() },
})

const emit = defineEmits(['open'])

const nowDate = computed(() => new Date(props.now))
const tone = computed(() => toneClass(toneByPosition(props.column?.position ?? 0)))
const salary = computed(() => formatSalary(props.card.salary))

const hrLine = computed(() => {
  const contacts = props.card.contacts || []
  if (!contacts.length) return 'Контакт не указан'
  const first = contacts[0].contact_value
  const extra = contacts.length > 1 ? ` +${contacts.length - 1}` : ''
  return `HR · ${first}${extra}`
})

const footer = computed(() => {
  const card = props.card
  const position = Number(props.column?.position ?? 0)
  const now = dayjs(nowDate.value)

  if (position === 5) {
    return { tone: 'green', text: 'Оффер получен' }
  }

  const due = card.due_at ? dayjs(card.due_at) : null
  if (due && due.isValid()) {
    if (due.isBefore(now)) {
      return { tone: 'red', text: `Просрочено на ${overdueDuration(due, nowDate.value)}` }
    }
    if (due.isSame(now, 'day')) {
      return { tone: 'orange', text: `Сегодня, ${due.format('HH:mm')}` }
    }
    if (position === 6) {
      return { tone: 'gray', text: `Отказ · ${due.format('D MMM')}` }
    }
    if (due.diff(now, 'hour') <= 24) {
      return { tone: 'orange', text: formatMoment(due, nowDate.value) }
    }
    return { tone: 'gray', text: formatMoment(due, nowDate.value) }
  }

  if (position === 6) {
    return {
      tone: 'gray',
      text: card.applied_at ? `Отказ · ${formatDateShort(card.applied_at)}` : 'Отказ',
    }
  }

  if (position === 1) {
    return {
      tone: 'blue',
      text: card.applied_at ? `Отклик ${formatDateShort(card.applied_at)}` : 'Отклик отправлен',
    }
  }

  if (position === 2) {
    return {
      tone: 'blue',
      text: card.applied_at ? `Отклик ${formatDateShort(card.applied_at)}` : 'Ожидание ответа',
    }
  }

  return { tone: 'gray', text: `Сохранено ${formatDateShort(card.created_at)}` }
})
</script>

<template>
  <article
    class="vacancy-card"
    role="button"
    tabindex="0"
    draggable="false"
    :aria-label="`Открыть вакансию ${card.title} в компании ${card.company_name}`"
    @click="emit('open', card)"
    @keydown.enter.prevent="emit('open', card)"
    @keydown.space.prevent="emit('open', card)"
  >
    <span
      class="vacancy-card__handle"
      data-drag-handle
      title="Перетащите карточку в другую колонку"
      aria-hidden="true"
    >
      <GripVertical :size="15" :stroke-width="1.9" />
    </span>
    <div class="vacancy-card__company">{{ card.company_name }}</div>
    <h3 class="vacancy-card__title">{{ card.title }}</h3>
    <div class="vacancy-card__salary" :class="{ 'is-empty': !salary }">
      {{ salary || 'Зарплата не указана' }}
    </div>
    <div class="vacancy-card__hr">{{ hrLine }}</div>
    <div class="vacancy-card__strip" :class="toneClass(footer.tone)">
      {{ footer.text }}
    </div>
    <div class="vacancy-card__accent" :class="tone" aria-hidden="true"></div>
  </article>
</template>

<style scoped>
.vacancy-card {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 14px 14px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #ffffff;
  box-shadow: var(--shadow-xs);
  cursor: pointer;
  user-select: none;
  transition:
    box-shadow 0.16s ease,
    border-color 0.16s ease,
    transform 0.16s ease;
  overflow: hidden;
}
.vacancy-card:hover {
  border-color: #d6d2ca;
  box-shadow: 0 6px 18px rgba(24, 24, 24, 0.08);
  transform: translateY(-1px);
}
.vacancy-card:active {
  cursor: grabbing;
}

.vacancy-card__handle {
  position: absolute;
  top: 7px;
  right: 7px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 6px;
  color: var(--muted-light);
  opacity: 0.35;
  cursor: grab;
  touch-action: none;
  transition:
    opacity 0.15s ease,
    background-color 0.15s ease,
    color 0.15s ease;
}
.vacancy-card:hover .vacancy-card__handle,
.vacancy-card:focus-visible .vacancy-card__handle {
  opacity: 1;
}
.vacancy-card__handle:hover {
  background: var(--bg-hover);
  color: var(--ink-soft);
}
@media (hover: none) {
  .vacancy-card__handle {
    opacity: 0.75;
  }
}

.vacancy-card__company {
  padding-right: 22px;
  font-size: 11.5px;
  line-height: 1.3;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.vacancy-card__title {
  margin-top: 5px;
  font-size: 14px;
  line-height: 1.3;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.vacancy-card__salary {
  margin-top: 12px;
  font-size: 12.5px;
  font-weight: 550;
  color: #404040;
}
.vacancy-card__salary.is-empty {
  font-weight: 400;
  color: var(--muted);
}

.vacancy-card__hr {
  margin-top: 5px;
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.vacancy-card__strip {
  margin-top: 13px;
  padding: 6px 9px;
  border-radius: 6px;
  background: var(--tone-bg);
  color: var(--tone-text);
  font-size: 11.5px;
  font-weight: 500;
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.vacancy-card__accent {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  opacity: 0.85;
}
</style>
