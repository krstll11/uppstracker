<script setup>
import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Check, Loader2, Plus, Search } from 'lucide-vue-next'
import TaskFormModal from '@/components/forms/TaskFormModal.vue'
import { getApiError } from '@/api/http'
import { completeTask, getTask, listTasks, reopenTask } from '@/api/tasks'
import { useUiStore } from '@/stores/ui'
import { TASK_TABS } from '@/utils/constants'
import { formatMoment, remainingLabel } from '@/utils/date'
import { formatCount, toneClass } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const activeTab = ref('all')
const search = ref('')
const linked = ref('all')
const data = ref({ items: [], counts: { all: 0, active: 0, overdue: 0, completed: 0 } })
const loading = ref(true)
const loadError = ref('')
const togglingId = ref(null)
const modal = reactive({ open: false, task: null })

let searchTimer = null

const linkedOptions = [
  { value: 'all', label: 'Все вакансии' },
  { value: 'linked', label: 'С вакансией' },
  { value: 'unlinked', label: 'Без привязки' },
]

async function loadTasks(silent = false) {
  if (!silent) loading.value = true
  loadError.value = ''
  try {
    const response = await listTasks({
      status: activeTab.value,
      search: search.value.trim() || undefined,
      linked: linked.value === 'all' ? undefined : linked.value,
    })
    data.value = response
  } catch (error) {
    loadError.value = getApiError(error).message
    if (!silent) ui.error(loadError.value)
  } finally {
    loading.value = false
  }
}

function onSearchInput() {
  if (searchTimer) window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => loadTasks(true), 260)
}

function clearQuery(keys = ['open', 'create']) {
  const query = { ...route.query }
  let changed = false
  for (const key of keys) {
    if (query[key] !== undefined) {
      delete query[key]
      changed = true
    }
  }
  if (changed) router.replace({ query }).catch(() => {})
}

function resetFilters() {
  search.value = ''
  linked.value = 'all'
  activeTab.value = 'all'
  loadTasks(true)
}

function openCreate() {
  modal.task = null
  modal.open = true
}

function openEdit(task) {
  modal.task = task
  modal.open = true
}

async function openTaskFromQuery(rawId) {
  const id = Number(rawId)
  if (!id) {
    clearQuery(['open'])
    return
  }
  try {
    const task = await getTask(id)
    modal.task = task
    modal.open = true
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    clearQuery(['open'])
  }
}

async function onSaved() {
  modal.open = false
  await loadTasks(true)
}

async function onDeleted() {
  modal.open = false
  await loadTasks(true)
}

async function toggleTask(task) {
  if (togglingId.value) return
  togglingId.value = task.id
  try {
    if (task.is_completed) {
      await reopenTask(task.id)
      ui.success('Задача возвращена в работу')
    } else {
      await completeTask(task.id)
      ui.success('Задача завершена')
    }
    await loadTasks(true)
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    togglingId.value = null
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

watch([activeTab, linked], () => {
  loadTasks(true)
})

watch(
  () => route.query.open,
  (value) => {
    if (value) openTaskFromQuery(value)
  },
)

watch(
  () => route.query.create,
  (value) => {
    if (value === '1') {
      openCreate()
      clearQuery(['create'])
    }
  },
)

onMounted(async () => {
  await loadTasks()
  if (route.query.open) await openTaskFromQuery(route.query.open)
  else if (route.query.create === '1') {
    openCreate()
    clearQuery(['create'])
  }
})

onBeforeUnmount(() => {
  if (searchTimer) window.clearTimeout(searchTimer)
})
</script>

<template>
  <div class="tasks-page">
    <div class="page-head">
      <div class="page-head__text">
        <h1 class="page-title">Задачи</h1>
        <p class="page-subtitle">
          Все задачи — с вакансией и без неё. Планируйте следующий шаг в одном месте.
        </p>
      </div>
      <div class="page-head__actions">
        <button type="button" class="btn btn-primary" @click="openCreate">
          <Plus :size="16" aria-hidden="true" />
          Создать задачу
        </button>
      </div>
    </div>

    <div class="count-tabs tasks-tabs" role="tablist" aria-label="Фильтр задач по статусу">
      <button
        v-for="tab in TASK_TABS"
        :key="tab.key"
        type="button"
        role="tab"
        class="count-tab"
        :class="{ 'is-active': activeTab === tab.key }"
        :aria-selected="activeTab === tab.key"
        @click="activeTab = tab.key"
      >
        {{ tab.label }} · {{ data.counts[tab.countKey] ?? 0 }}
      </button>
    </div>

    <div class="toolbar tasks-toolbar">
      <div class="search-box">
        <Search :size="16" class="search-box__icon" aria-hidden="true" />
        <input
          v-model="search"
          class="input"
          type="search"
          placeholder="Поиск по задачам"
          aria-label="Поиск по задачам"
          @input="onSearchInput"
        />
      </div>

      <select v-model="linked" class="select filter-select tasks-linked" aria-label="Привязка к вакансии">
        <option v-for="option in linkedOptions" :key="option.value" :value="option.value">
          {{ option.label }}
        </option>
      </select>

      <span class="toolbar__count">
        {{ formatCount(data.counts.all, ['задача', 'задачи', 'задач']) }}
      </span>
    </div>

    <div class="surface tasks-card">
      <div v-if="loading" class="tasks-loading">
        <Loader2 :size="20" class="spin" aria-hidden="true" />
        <span>Загружаем задачи…</span>
      </div>

      <div v-else-if="loadError" class="empty-state">
        <div class="empty-state__title">Не удалось загрузить задачи</div>
        <p class="empty-state__text">{{ loadError }}</p>
        <button type="button" class="btn btn-secondary btn-sm" @click="loadTasks()">Повторить</button>
      </div>

      <div v-else-if="!data.items.length" class="empty-state">
        <template v-if="data.counts.all === 0 && !search.trim() && linked === 'all'">
          <div class="empty-state__title">Задач пока нет</div>
          <p class="empty-state__text">
            Добавьте первый шаг: тестовое задание, звонок рекрутеру или подготовку портфолио.
          </p>
          <button type="button" class="btn btn-secondary btn-sm" @click="openCreate">
            Создать задачу
          </button>
        </template>
        <template v-else>
          <div class="empty-state__title">Ничего не найдено</div>
          <p class="empty-state__text">
            Попробуйте изменить запрос, статус или фильтр привязки к вакансии.
          </p>
          <button type="button" class="btn btn-secondary btn-sm" @click="resetFilters">
            Сбросить фильтры
          </button>
        </template>
      </div>

      <div v-else class="table-wrap">
        <table class="data-table tasks-table">
          <thead>
            <tr>
              <th>Задача</th>
              <th>Вакансия</th>
              <th>Дедлайн</th>
              <th>Статус</th>
              <th>Действия</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="task in data.items" :key="task.id">
              <td>
                <div class="task-cell">
                  <button
                    type="button"
                    class="task-check"
                    :class="{ 'is-checked': task.is_completed }"
                    :disabled="togglingId === task.id"
                    :aria-label="
                      task.is_completed ? 'Вернуть задачу в работу' : 'Завершить задачу'
                    "
                    :title="task.is_completed ? 'Вернуть в работу' : 'Завершить задачу'"
                    @click="toggleTask(task)"
                  >
                    <Loader2
                      v-if="togglingId === task.id"
                      :size="13"
                      class="spin"
                      aria-hidden="true"
                    />
                    <Check v-else-if="task.is_completed" :size="13" aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    class="task-cell__name"
                    :class="{ 'is-done': task.is_completed }"
                    :title="task.description || task.name"
                    @click="openEdit(task)"
                  >
                    {{ task.name }}
                  </button>
                </div>
              </td>
              <td>
                <template v-if="task.card">
                  {{ task.card.company_name }} · {{ task.card.title }}
                </template>
                <span v-else class="muted">Без привязки к вакансии</span>
              </td>
              <td class="task-deadline">
                {{ task.due_at ? formatMoment(task.due_at) : 'Без срока' }}
              </td>
              <td>
                <span class="task-status" :class="toneClass(taskTone(task))">
                  {{ taskStatusLabel(task) }}
                </span>
              </td>
              <td>
                <div class="row-actions">
                  <button type="button" class="btn-link" @click="openEdit(task)">Изменить</button>
                  <span class="row-actions__sep">·</span>
                  <button type="button" class="btn-link" @click="openEdit(task)">Удалить</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <p class="tasks-footnote">
      Самостоятельные задачи и задачи с вакансией отображаются в одном списке.
    </p>

    <TaskFormModal
      :open="modal.open"
      :task="modal.task"
      @close="modal.open = false"
      @saved="onSaved"
      @deleted="onDeleted"
    />
  </div>
</template>

<style scoped>
.tasks-tabs {
  margin-bottom: 20px;
}
.tasks-toolbar {
  margin-bottom: 16px;
}
.tasks-linked {
  min-width: 190px;
}
.tasks-card {
  overflow: hidden;
  border-radius: 12px;
}
.tasks-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 9px;
  padding: 52px 20px;
  color: var(--muted);
  font-size: 13px;
}
.table-wrap {
  overflow-x: auto;
}
.tasks-table {
  min-width: 880px;
}
.tasks-table th:nth-child(1) {
  width: 30%;
}
.tasks-table th:nth-child(2) {
  width: 24%;
}
.tasks-table th:nth-child(3) {
  width: 16%;
}
.tasks-table td {
  padding-top: 16px;
  padding-bottom: 16px;
}
.task-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}
.task-check {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 17px;
  height: 17px;
  padding: 0;
  border: 1.5px solid #b8b4ac;
  border-radius: 4px;
  background: #ffffff;
  color: #ffffff;
  flex-shrink: 0;
  transition:
    background-color 0.15s ease,
    border-color 0.15s ease;
}
.task-check:hover:not(:disabled) {
  border-color: var(--ink);
}
.task-check.is-checked {
  background: var(--green);
  border-color: var(--green);
}
.task-check:disabled {
  opacity: 0.7;
}
.task-cell__name {
  padding: 0;
  border: 0;
  background: none;
  color: var(--ink);
  font-size: 13.5px;
  font-weight: 500;
  text-align: left;
  line-height: 1.4;
  overflow-wrap: anywhere;
}
.task-cell__name:hover {
  color: var(--blue);
}
.task-cell__name.is-done {
  color: var(--muted);
  text-decoration: line-through;
}
.task-deadline {
  color: var(--ink-soft);
  white-space: nowrap;
}
.task-status {
  font-size: 12.5px;
  font-weight: 550;
  color: var(--tone-text);
  white-space: nowrap;
}
.row-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}
.row-actions__sep {
  color: var(--muted-light);
}
.tasks-footnote {
  margin-top: 18px;
  font-size: 12px;
  color: var(--muted);
}

@media (max-width: 640px) {
  .tasks-tabs {
    gap: 16px;
    margin-bottom: 16px;
  }
  .tasks-toolbar {
    margin-bottom: 12px;
  }
  .tasks-footnote {
    margin-top: 14px;
  }
}
</style>
