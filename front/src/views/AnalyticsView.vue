<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { Loader2 } from 'lucide-vue-next'
import { getApiError } from '@/api/http'
import { getDashboard } from '@/api/dashboard'
import { PERIOD_OPTIONS } from '@/utils/constants'
import { formatMoment, remainingLabel } from '@/utils/date'
import { formatCount, plural, toneByPosition, toneClass } from '@/utils/format'

const router = useRouter()

const period = ref('all')
const data = ref(null)
const loading = ref(true)
const errorMessage = ref('')

const periodSub = computed(() => {
  if (period.value === 'week') return 'За 7 дней'
  if (period.value === 'month') return 'За 30 дней'
  return 'За всё время'
})

const activeOnBoard = computed(() => {
  if (!data.value) return 0
  return Math.max(0, data.value.total_cards - data.value.archived_count)
})

const distribution = computed(() => {
  const rows = data.value?.status_distribution || []
  const max = Math.max(1, ...rows.map((item) => item.count))
  return rows.map((item) => ({
    ...item,
    tone: item.is_archive ? 'gray' : toneByPosition(item.position),
    width: item.count > 0 ? Math.max(6, Math.round((item.count / max) * 100)) : 0,
  }))
})

async function loadDashboard() {
  loading.value = true
  errorMessage.value = ''
  try {
    data.value = await getDashboard(period.value)
  } catch (error) {
    errorMessage.value = getApiError(error).message
  } finally {
    loading.value = false
  }
}

function taskTone(task) {
  if (task.is_completed) return 'green'
  if (task.is_overdue) return 'red'
  if (remainingLabel(task.due_at)) return 'orange'
  return 'purple'
}

function taskStatusLabel(task) {
  if (task.is_completed) return 'Завершённая'
  if (task.is_overdue) return 'Просроченная'
  return 'Активная'
}

function openTask(task) {
  router.push({ path: '/tasks', query: { open: String(task.id) } })
}

watch(period, () => {
  loadDashboard()
})

onMounted(loadDashboard)
</script>

<template>
  <div class="analytics-page">
    <div class="page-head">
      <div class="page-head__text">
        <h1 class="page-title">Ваш поиск в цифрах</h1>
        <p class="page-subtitle">Каждый отклик — шаг к следующей возможности.</p>
      </div>
      <div class="page-head__actions">
        <div class="period-switch" role="group" aria-label="Период отображения данных">
          <button
            v-for="option in PERIOD_OPTIONS"
            :key="option.value"
            type="button"
            class="period-btn"
            :class="{ 'is-active': period === option.value }"
            :aria-pressed="period === option.value"
            @click="period = option.value"
          >
            {{ option.label }}
          </button>
        </div>
      </div>
    </div>

    <div v-if="loading" class="analytics-loading">
      <Loader2 :size="22" class="spin" aria-hidden="true" />
      <span>Считаем показатели…</span>
    </div>

    <div v-else-if="errorMessage" class="surface empty-state analytics-error">
      <div class="empty-state__title">Не удалось загрузить аналитику</div>
      <p class="empty-state__text">{{ errorMessage }}</p>
      <button type="button" class="btn btn-secondary" @click="loadDashboard">Повторить</button>
    </div>

    <template v-else-if="data">
      <div class="stat-grid">
        <article class="stat-card">
          <div class="stat-card__label">Всего вакансий</div>
          <div class="stat-card__value">{{ data.total_cards }}</div>
          <div class="stat-card__sub">
            {{ activeOnBoard }} на доске · {{ data.archived_count }} в архиве
          </div>
        </article>
        <article class="stat-card">
          <div class="stat-card__label">Отправлено откликов</div>
          <div class="stat-card__value">{{ data.applied_count }}</div>
          <div class="stat-card__sub">{{ periodSub }}</div>
        </article>
        <article class="stat-card">
          <div class="stat-card__label">Активные задачи</div>
          <div class="stat-card__value">{{ data.active_tasks }}</div>
          <div class="stat-card__sub">Включая задачи без вакансии</div>
        </article>
        <article class="stat-card">
          <div class="stat-card__label">Просроченные задачи</div>
          <div class="stat-card__value" :class="{ 'is-danger': data.overdue_tasks > 0 }">
            {{ data.overdue_tasks }}
          </div>
          <div class="stat-card__sub">
            Из {{ formatCount(data.total_tasks, ['задачи', 'задач', 'задач']) }}
          </div>
        </article>
      </div>

      <div class="analytics-grid">
        <section class="surface chart-card">
          <h2 class="section-title">Распределение вакансий по статусам</h2>
          <p class="chart-card__sub">
            Всего {{ data.total_cards }} · архивирование не означает отказ работодателя
          </p>

          <div class="bars">
            <div v-for="item in distribution" :key="item.name" class="bar-row">
              <span class="bar-row__label">{{ item.name }}</span>
              <div class="bar-row__track" aria-hidden="true">
                <div
                  v-if="item.width > 0"
                  class="bar-row__fill"
                  :class="toneClass(item.tone)"
                  :style="{ width: `${item.width}%` }"
                ></div>
              </div>
              <span class="bar-row__count">{{ item.count }}</span>
            </div>
          </div>
        </section>

        <section class="surface tasks-info-card">
          <h2 class="section-title">Все задачи в одном месте</h2>
          <p class="tasks-info-card__text">
            Задача может быть самостоятельной или связанной с вакансией.
          </p>
          <div class="tasks-info-card__stats">
            <strong>
              {{ data.tasks_with_card }}
              {{ plural(data.tasks_with_card, ['задача', 'задачи', 'задач']) }} с вакансией
            </strong>
            <strong>
              {{ data.tasks_without_card }}
              {{ plural(data.tasks_without_card, ['задача', 'задачи', 'задач']) }} без привязки
            </strong>
          </div>
          <RouterLink to="/tasks" class="tasks-info-card__link">
            Перейти в меню «Задачи»
          </RouterLink>
        </section>
      </div>

      <section class="surface next-card">
        <div class="next-card__head">
          <h2 class="section-title">Что дальше</h2>
          <span class="next-card__count">
            {{ formatCount(data.tasks.length, ['задача', 'задачи', 'задач']) }}
          </span>
        </div>

        <div v-if="!data.tasks.length" class="empty-state next-card__empty">
          <div class="empty-state__title">Задач пока нет</div>
          <p class="empty-state__text">
            Добавьте первый шаг — например, подготовить портфолио или написать рекрутеру.
          </p>
          <RouterLink
            :to="{ path: '/tasks', query: { create: '1' } }"
            class="btn btn-secondary btn-sm"
          >
            Создать задачу
          </RouterLink>
        </div>

        <div v-else class="table-wrap">
          <table class="data-table next-table">
            <thead>
              <tr>
                <th>Задача</th>
                <th>Вакансия</th>
                <th>Срок</th>
                <th>Статус</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="task in data.tasks"
                :key="task.id"
                class="is-clickable"
                tabindex="0"
                @click="openTask(task)"
                @keydown.enter="openTask(task)"
              >
                <td class="next-table__name">{{ task.name }}</td>
                <td>
                  <template v-if="task.card">
                    {{ task.card.company_name }} · {{ task.card.title }}
                  </template>
                  <span v-else class="muted">Без привязки</span>
                </td>
                <td>{{ task.due_at ? formatMoment(task.due_at) : 'Без срока' }}</td>
                <td>
                  <span class="next-table__status" :class="toneClass(taskTone(task))">
                    {{ taskStatusLabel(task) }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.period-switch {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0;
}
.period-btn {
  min-height: 38px;
  padding: 0 20px;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: #ffffff;
  color: var(--muted);
  font-size: 13px;
  font-weight: 550;
  white-space: nowrap;
  transition:
    background-color 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}
.period-btn:hover {
  color: var(--ink);
  background: var(--bg-subtle);
}
.period-btn.is-active {
  border-color: var(--primary);
  background: var(--primary);
  color: #ffffff;
}

.analytics-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 320px;
  color: var(--muted);
  font-size: 13.5px;
}
.analytics-error {
  margin-top: 10px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
}
.stat-card {
  padding: 20px 20px 18px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #ffffff;
}
.stat-card__label {
  font-size: 12.5px;
  color: var(--muted);
}
.stat-card__value {
  margin-top: 12px;
  font-size: 34px;
  line-height: 1;
  font-weight: 700;
  letter-spacing: -0.03em;
  color: var(--ink);
}
.stat-card__value.is-danger {
  color: var(--red);
}
.stat-card__sub {
  margin-top: 14px;
  font-size: 12px;
  color: var(--muted);
}

.analytics-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.72fr) minmax(0, 1fr);
  gap: 18px;
  margin-top: 18px;
}

.chart-card {
  padding: 22px 24px 24px;
  border-radius: 12px;
}
.chart-card__sub {
  margin-top: 7px;
  font-size: 12.5px;
  color: var(--muted);
}
.bars {
  display: flex;
  flex-direction: column;
  gap: 13px;
  margin-top: 26px;
}
.bar-row {
  display: grid;
  grid-template-columns: minmax(120px, 168px) minmax(0, 1fr) 28px;
  align-items: center;
  gap: 14px;
}
.bar-row__label {
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.bar-row__track {
  height: 13px;
  border-radius: 4px;
  background: transparent;
  overflow: hidden;
}
.bar-row__fill {
  height: 100%;
  border-radius: 4px;
  background: var(--tone-fill);
  transition: width 0.35s ease;
}
.bar-row__count {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-soft);
  text-align: right;
}

.tasks-info-card {
  display: flex;
  flex-direction: column;
  padding: 22px 24px 24px;
  border-radius: 12px;
  background: #f8f7f4;
  border-color: transparent;
}
.tasks-info-card__text {
  margin-top: 14px;
  max-width: 280px;
  font-size: 13px;
  line-height: 1.55;
  color: var(--muted);
}
.tasks-info-card__stats {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 26px;
}
.tasks-info-card__stats strong {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}
.tasks-info-card__link {
  margin-top: auto;
  padding-top: 28px;
  font-size: 13px;
  font-weight: 600;
  color: var(--blue);
}

.next-card {
  margin-top: 18px;
  padding: 22px 24px 6px;
  border-radius: 12px;
}
.next-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 10px;
}
.next-card__count {
  font-size: 12px;
  color: var(--muted);
}
.table-wrap {
  margin: 0 -24px;
  overflow-x: auto;
}
.next-table {
  min-width: 720px;
}
.next-table th {
  padding: 12px 22px;
}
.next-table td {
  padding: 13px 22px;
  font-size: 13px;
}
.next-table__name {
  font-weight: 500;
  color: var(--ink);
}
.next-table__status {
  font-size: 12.5px;
  font-weight: 550;
  color: var(--tone-text);
  white-space: nowrap;
}
.next-card__empty {
  padding: 28px 16px 34px;
}

@media (max-width: 1100px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .analytics-grid {
    grid-template-columns: 1fr;
  }
  .tasks-info-card__link {
    padding-top: 20px;
  }
}

@media (max-width: 640px) {
  .stat-grid {
    gap: 12px;
  }
  .stat-card {
    padding: 16px;
  }
  .stat-card__value {
    font-size: 28px;
  }
  .period-switch {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    width: 100%;
    gap: 6px;
  }
  .period-btn {
    padding: 0 10px;
  }
  .bar-row {
    grid-template-columns: 104px minmax(0, 1fr) 24px;
    gap: 10px;
  }
  .chart-card,
  .tasks-info-card,
  .next-card {
    padding: 18px 16px;
  }
  .table-wrap {
    margin: 0 -16px;
  }
  .next-card__head {
    margin-bottom: 6px;
  }
}
</style>
