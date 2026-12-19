<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Archive, BarChart3, LayoutGrid, Plus, Search } from 'lucide-vue-next'
import VacancyCard from '@/components/kanban/VacancyCard.vue'
import VacancyDrawer from '@/components/kanban/VacancyDrawer.vue'
import VacancyFormModal from '@/components/forms/VacancyFormModal.vue'
import { getApiError } from '@/api/http'
import { getCard, listCards, moveCard } from '@/api/cards'
import { useUiStore } from '@/stores/ui'
import { useWorkspaceStore } from '@/stores/workspace'
import { WORK_FORMATS } from '@/utils/constants'
import { formatCount, toneByPosition, toneClass } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const workspace = useWorkspaceStore()

const cards = ref([])
const archivedCards = ref([])
const loading = ref(true)
const loadError = ref('')
const search = ref('')
const urgentOnly = ref(false)
const formatFilter = ref('')
const nowTick = ref(Date.now())
let ticker = null

const drawerOpen = ref(false)
const detailCard = ref(null)
const detailLoading = ref(false)
const detailId = ref(null)

const createModalOpen = ref(false)
const createColumnId = ref(null)
const editModalOpen = ref(false)
const editCard = ref(null)

const kanbanRef = ref(null)
const draggingCard = ref(null)
const dragOverColumnId = ref(null)

const columns = computed(() => workspace.columns)
const tabs = computed(() => [
  { key: 'board', label: 'Доска', icon: LayoutGrid },
  { key: 'dashboard', label: 'Дашборд', icon: BarChart3 },
  { key: 'archive', label: `Архив · ${archivedCards.value.length}`, icon: Archive },
])

function isUrgent(card) {
  return Boolean(
    card.due_at && new Date(card.due_at).getTime() <= nowTick.value + 24 * 60 * 60 * 1000,
  )
}

const urgentCount = computed(() => cards.value.filter((card) => isUrgent(card)).length)

const filteredCards = computed(() => {
  const query = search.value.trim().toLowerCase()
  return cards.value.filter((card) => {
    if (query) {
      const haystack = `${card.title} ${card.company_name}`.toLowerCase()
      if (!haystack.includes(query)) return false
    }
    if (formatFilter.value && card.work_format !== formatFilter.value) return false
    if (urgentOnly.value && !isUrgent(card)) return false
    return true
  })
})

function cardsForColumn(columnId) {
  return filteredCards.value
    .filter((card) => card.column_id === columnId)
    .sort((a, b) => a.position - b.position || a.id - b.id)
}

function countForColumn(columnId) {
  return filteredCards.value.filter((card) => card.column_id === columnId).length
}

function resetFilters() {
  search.value = ''
  urgentOnly.value = false
  formatFilter.value = ''
}

async function loadCards(silent = false) {
  if (!silent) loading.value = true
  loadError.value = ''
  try {
    const [active, archived] = await Promise.all([
      listCards({ archived: false }),
      listCards({ archived: true }),
    ])
    cards.value = active
    archivedCards.value = archived
  } catch (error) {
    loadError.value = getApiError(error).message
    if (!silent) ui.error(loadError.value)
  } finally {
    loading.value = false
  }
}

async function refreshDetail() {
  if (!detailId.value) return
  try {
    detailCard.value = await getCard(detailId.value)
  } catch (error) {
    ui.error(getApiError(error).message)
    closeDrawer()
  }
}

function clearCardQuery() {
  if (route.query.card === undefined) return
  const query = { ...route.query }
  delete query.card
  router.replace({ query }).catch(() => {})
}

async function openDetail(cardId, syncQuery = true) {
  const id = Number(cardId)
  if (!id) return
  detailId.value = id
  drawerOpen.value = true
  detailLoading.value = true
  detailCard.value = null
  if (syncQuery && String(route.query.card || '') !== String(id)) {
    router.replace({ query: { ...route.query, card: String(id) } }).catch(() => {})
  }
  try {
    const fullCard = await getCard(id)
    if (detailId.value === id) detailCard.value = fullCard
  } catch (error) {
    ui.error(getApiError(error).message)
    drawerOpen.value = false
    detailId.value = null
    clearCardQuery()
  } finally {
    if (detailId.value === id || !drawerOpen.value) detailLoading.value = false
  }
}

function closeDrawer() {
  drawerOpen.value = false
  detailCard.value = null
  detailId.value = null
  detailLoading.value = false
  clearCardQuery()
}

async function refreshAfterMutation(cardId = null) {
  await loadCards(true)
  if (drawerOpen.value && detailId.value && (!cardId || Number(cardId) === detailId.value)) {
    await refreshDetail()
  }
}

function openCreate(columnId = null) {
  createColumnId.value = columnId
  createModalOpen.value = true
}

async function onCreated(card) {
  createModalOpen.value = false
  await loadCards(true)
  if (card?.id && drawerOpen.value && detailId.value === card.id) refreshDetail()
}

async function onUpdated(card) {
  editModalOpen.value = false
  await refreshAfterMutation(card?.id ?? detailId.value)
}

async function onDeleted(cardId) {
  editModalOpen.value = false
  if (drawerOpen.value && detailId.value === cardId) {
    drawerOpen.value = false
    detailCard.value = null
    detailId.value = null
    clearCardQuery()
  }
  await loadCards(true)
}

function openEdit(card) {
  editCard.value = card
  editModalOpen.value = true
}

async function onDrawerChanged() {
  await refreshAfterMutation(detailId.value)
}

function goTab(key) {
  if (key === 'dashboard') router.push('/analytics')
  else if (key === 'archive') router.push('/archive')
}

// ---------------------------------------------------------------------------
// Перетаскивание карточек между колонками.
// Собственная реализация на Pointer/Touch Events: работает мышью, пером и
// пальцем (на touch — удержание карточки или перетаскивание за ручку),
// поддерживает автопрокрутку доски и не зависит от нативного HTML5 DnD.
// ---------------------------------------------------------------------------

let dragSession = null
let dragGhostEl = null
let dragRafId = null
let ignoreClicksUntil = 0

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max)
}

function findColumnIdAt(clientX, clientY) {
  const board = kanbanRef.value
  const columnEls = board
    ? board.querySelectorAll('.kanban-col[data-column-id]')
    : document.querySelectorAll('.kanban-col[data-column-id]')
  let nearestId = null
  let nearestDistance = Infinity
  columnEls.forEach((element) => {
    const rect = element.getBoundingClientRect()
    if (
      clientX >= rect.left &&
      clientX <= rect.right &&
      clientY >= rect.top &&
      clientY <= rect.bottom
    ) {
      nearestId = Number(element.dataset.columnId)
      nearestDistance = 0
      return
    }
    if (clientY < rect.top - 32 || clientY > rect.bottom + 80) return
    let dx = 0
    if (clientX < rect.left) dx = rect.left - clientX
    else if (clientX > rect.right) dx = clientX - rect.right
    if (dx < nearestDistance) {
      nearestDistance = dx
      nearestId = Number(element.dataset.columnId)
    }
  })
  return nearestDistance <= 90 ? nearestId : null
}

function beginDrag(session, clientX, clientY) {
  if (session.active) return
  const rect = session.cardEl.getBoundingClientRect()
  session.offsetX = clamp(session.startX - rect.left, 0, rect.width)
  session.offsetY = clamp(session.startY - rect.top, 0, rect.height)
  session.active = true
  session.lastX = clientX
  session.lastY = clientY

  const ghost = session.cardEl.cloneNode(true)
  ghost.classList.add('vacancy-drag-ghost')
  ghost.classList.remove('is-dragging')
  ghost.setAttribute('aria-hidden', 'true')
  Object.assign(ghost.style, {
    position: 'fixed',
    margin: '0',
    width: `${rect.width}px`,
    height: `${rect.height}px`,
    left: `${clientX - session.offsetX}px`,
    top: `${clientY - session.offsetY}px`,
    pointerEvents: 'none',
    zIndex: '500',
    opacity: '0.97',
    transform: 'rotate(1.5deg) scale(1.02)',
    transformOrigin: 'top left',
    boxShadow: '0 18px 40px rgba(24, 24, 24, 0.22)',
    transition: 'none',
  })
  document.body.appendChild(ghost)
  dragGhostEl = ghost

  session.cardEl.classList.add('is-dragging')
  document.body.classList.add('is-card-dragging')
  draggingCard.value = session.card
  dragOverColumnId.value = findColumnIdAt(clientX, clientY)
}

function startAutoScrollLoop() {
  if (dragRafId) return
  const step = () => {
    dragRafId = null
    const session = dragSession
    if (!session?.active) return
    const board = kanbanRef.value
    if (board && session.pointerMoved) {
      const rect = board.getBoundingClientRect()
      const edge = 76
      const x = session.lastX
      let delta = 0
      if (x > rect.right - edge) {
        delta = Math.ceil(((x - (rect.right - edge)) / edge) * 16)
      } else if (x < rect.left + edge) {
        delta = -Math.ceil(((rect.left + edge - x) / edge) * 16)
      }
      if (delta !== 0) {
        const maxScroll = Math.max(0, board.scrollWidth - board.clientWidth)
        const before = board.scrollLeft
        board.scrollLeft = clamp(before + delta, 0, maxScroll)
        if (board.scrollLeft !== before) {
          const columnId = findColumnIdAt(session.lastX, session.lastY)
          if (dragOverColumnId.value !== columnId) dragOverColumnId.value = columnId
        }
      }
    }
    if (dragSession?.active) dragRafId = requestAnimationFrame(step)
  }
  dragRafId = requestAnimationFrame(step)
}

function moveDrag(clientX, clientY) {
  const session = dragSession
  if (!session?.active) return
  session.lastX = clientX
  session.lastY = clientY
  session.pointerMoved = true
  if (dragGhostEl) {
    dragGhostEl.style.left = `${clientX - session.offsetX}px`
    dragGhostEl.style.top = `${clientY - session.offsetY}px`
  }
  const columnId = findColumnIdAt(clientX, clientY)
  if (dragOverColumnId.value !== columnId) dragOverColumnId.value = columnId
  startAutoScrollLoop()
}

function cleanupDragVisuals(session) {
  if (dragRafId) {
    cancelAnimationFrame(dragRafId)
    dragRafId = null
  }
  if (dragGhostEl) {
    dragGhostEl.remove()
    dragGhostEl = null
  }
  if (session?.cardEl) session.cardEl.classList.remove('is-dragging')
  document.body.classList.remove('is-card-dragging')
  draggingCard.value = null
  dragOverColumnId.value = null
  dragSession = null
}

async function dropCardToColumn(card, columnId) {
  try {
    await moveCard(card.id, { column_id: columnId })
    const column = columns.value.find((item) => item.id === columnId)
    ui.success(column ? `Вакансия перемещена: ${column.name}` : 'Вакансия перемещена')
    await refreshAfterMutation(card.id)
  } catch (error) {
    ui.error(getApiError(error).message)
    await loadCards(true)
  }
}

function finishDrag(clientX, clientY) {
  const session = dragSession
  if (!session?.active) return
  const targetColumnId = findColumnIdAt(clientX, clientY)
  if (session.cleanup) session.cleanup()
  cleanupDragVisuals(session)
  ignoreClicksUntil = Date.now() + 350
  if (targetColumnId && targetColumnId !== session.card.column_id) {
    dropCardToColumn(session.card, targetColumnId)
  }
}

function cancelActiveDrag(session) {
  if (session?.cleanup) session.cleanup()
  if (dragSession === session) cleanupDragVisuals(session)
  ignoreClicksUntil = Date.now() + 350
}

function onCardPointerDown(event, card) {
  if (event.pointerType === 'touch') return
  if (event.button !== 0 || dragSession) return
  if (event.target instanceof Element && event.target.closest('button, a, input, textarea, select')) {
    return
  }
  const cardEl = event.currentTarget
  const onHandle =
    event.target instanceof Element && Boolean(event.target.closest('[data-drag-handle]'))
  const session = {
    mode: 'pointer',
    pointerId: event.pointerId,
    card,
    cardEl,
    startX: event.clientX,
    startY: event.clientY,
    lastX: event.clientX,
    lastY: event.clientY,
    onHandle,
    active: false,
    pointerMoved: false,
    offsetX: 0,
    offsetY: 0,
    cleanup: null,
  }

  const detach = () => {
    window.removeEventListener('pointermove', onMove)
    window.removeEventListener('pointerup', onUp)
    window.removeEventListener('pointercancel', onCancel)
  }
  const onMove = (moveEvent) => {
    if (moveEvent.pointerId !== session.pointerId || dragSession !== session) return
    if (!session.active) {
      const distance = Math.hypot(
        moveEvent.clientX - session.startX,
        moveEvent.clientY - session.startY,
      )
      if (distance < 6) return
      beginDrag(session, moveEvent.clientX, moveEvent.clientY)
    }
    if (moveEvent.cancelable) moveEvent.preventDefault()
    moveDrag(moveEvent.clientX, moveEvent.clientY)
  }
  const onUp = (upEvent) => {
    if (upEvent.pointerId !== session.pointerId) return
    detach()
    if (session.active) {
      finishDrag(upEvent.clientX, upEvent.clientY)
    } else {
      dragSession = null
      if (session.onHandle) ignoreClicksUntil = Date.now() + 250
    }
  }
  const onCancel = (cancelEvent) => {
    if (cancelEvent.pointerId !== session.pointerId) return
    if (session.active) cancelActiveDrag(session)
    else {
      detach()
      dragSession = null
    }
  }

  session.cleanup = detach
  dragSession = session
  window.addEventListener('pointermove', onMove, { passive: false })
  window.addEventListener('pointerup', onUp)
  window.addEventListener('pointercancel', onCancel)
}

function onCardTouchStart(event, card) {
  if (dragSession || event.touches.length !== 1) return
  const touch = event.touches[0]
  const cardEl = event.currentTarget
  const onHandle =
    event.target instanceof Element && Boolean(event.target.closest('[data-drag-handle]'))
  const session = {
    mode: 'touch',
    touchId: touch.identifier,
    card,
    cardEl,
    startX: touch.clientX,
    startY: touch.clientY,
    lastX: touch.clientX,
    lastY: touch.clientY,
    onHandle,
    active: false,
    pointerMoved: false,
    offsetX: 0,
    offsetY: 0,
    longPressTimer: null,
    cleanup: null,
  }

  const findTouch = (list) => {
    for (const item of list) {
      if (item.identifier === session.touchId) return item
    }
    return null
  }
  const clearLongPress = () => {
    if (session.longPressTimer) {
      window.clearTimeout(session.longPressTimer)
      session.longPressTimer = null
    }
  }
  const detach = () => {
    clearLongPress()
    window.removeEventListener('touchmove', onMove)
    window.removeEventListener('touchend', onEnd)
    window.removeEventListener('touchcancel', onCancel)
  }
  const onMove = (moveEvent) => {
    const current = findTouch(moveEvent.touches)
    if (!current) return
    session.lastX = current.clientX
    session.lastY = current.clientY
    if (!session.active) {
      if (dragSession !== session) return
      const distance = Math.hypot(
        current.clientX - session.startX,
        current.clientY - session.startY,
      )
      if (session.onHandle) {
        if (distance < 4) return
        beginDrag(session, current.clientX, current.clientY)
      } else {
        // До срабатывания удержания движение пальца означает прокрутку —
        // не мешаем пользователю и отменяем возможный drag.
        if (distance > 10) {
          detach()
          dragSession = null
          return
        }
        return
      }
    }
    if (moveEvent.cancelable) moveEvent.preventDefault()
    moveDrag(current.clientX, current.clientY)
  }
  const onEnd = (endEvent) => {
    const current = findTouch(endEvent.changedTouches)
    if (!current) {
      detach()
      if (session.active) cancelActiveDrag(session)
      else dragSession = null
      return
    }
    if (session.active || session.onHandle) {
      if (endEvent.cancelable) endEvent.preventDefault()
    }
    detach()
    if (session.active) {
      finishDrag(current.clientX, current.clientY)
    } else {
      dragSession = null
      if (session.onHandle) ignoreClicksUntil = Date.now() + 300
    }
  }
  const onCancel = () => {
    if (session.active) cancelActiveDrag(session)
    else {
      detach()
      dragSession = null
    }
  }

  session.cleanup = detach
  dragSession = session
  window.addEventListener('touchmove', onMove, { passive: false })
  window.addEventListener('touchend', onEnd, { passive: false })
  window.addEventListener('touchcancel', onCancel, { passive: false })

  if (!onHandle) {
    // Долгое нажатие на карточку запускает перетаскивание на touch-устройствах
    session.longPressTimer = window.setTimeout(() => {
      session.longPressTimer = null
      if (dragSession !== session || session.active) return
      beginDrag(session, session.lastX, session.lastY)
    }, 220)
  }
}

function handleCardOpen(cardId) {
  if (Date.now() < ignoreClicksUntil || dragSession?.active) return
  openDetail(cardId)
}

watch(
  () => route.query.card,
  (value) => {
    if (value) {
      const id = Number(value)
      if (!id) return
      if (!drawerOpen.value || detailId.value !== id) openDetail(id, false)
    } else if (drawerOpen.value) {
      drawerOpen.value = false
      detailCard.value = null
      detailId.value = null
      detailLoading.value = false
    }
  },
)

onMounted(async () => {
  try {
    await workspace.ensureLoaded()
  } catch (error) {
    loadError.value = getApiError(error).message
  }
  await loadCards()
  if (route.query.card) await openDetail(route.query.card, false)
  ticker = window.setInterval(() => {
    nowTick.value = Date.now()
  }, 30_000)
})

onBeforeUnmount(() => {
  if (ticker) window.clearInterval(ticker)
  if (dragSession) {
    if (dragSession.cleanup) dragSession.cleanup()
    cleanupDragVisuals(dragSession)
  }
})
</script>

<template>
  <div class="vacancies-page">
    <div class="page-head">
      <div class="page-head__text">
        <h1 class="page-title">Мой поиск работы</h1>
        <p class="page-subtitle">Меньше хаоса. Больше ясности в следующем шаге.</p>
      </div>
      <div class="page-head__actions">
        <button type="button" class="btn btn-primary" @click="openCreate(null)">
          <Plus :size="16" aria-hidden="true" />
          Добавить вакансию
        </button>
      </div>
    </div>

    <div class="underline-tabs" role="tablist" aria-label="Разделы вакансий">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        role="tab"
        class="underline-tab"
        :class="{ 'is-active': tab.key === 'board' }"
        :aria-selected="tab.key === 'board'"
        @click="goTab(tab.key)"
      >
        <component :is="tab.icon" :size="16" :stroke-width="1.8" aria-hidden="true" />
        {{ tab.label }}
      </button>
    </div>

    <div class="vacancies-toolbar">
      <div class="search-box">
        <Search :size="16" class="search-box__icon" aria-hidden="true" />
        <input
          v-model="search"
          class="input"
          type="search"
          placeholder="Компания или должность"
          aria-label="Поиск по компании или должности"
        />
      </div>

      <button
        type="button"
        class="pill-toggle"
        :class="{ 'is-active': urgentOnly }"
        :aria-pressed="urgentOnly"
        @click="urgentOnly = !urgentOnly"
      >
        Горят дедлайны
        <span class="pill-toggle__count">{{ urgentCount }}</span>
      </button>

      <select v-model="formatFilter" class="select filter-select" aria-label="Формат работы">
        <option value="">Все форматы</option>
        <option v-for="item in WORK_FORMATS" :key="item.value" :value="item.value">
          {{ item.label }}
        </option>
      </select>

      <span class="toolbar__count">
        {{ formatCount(filteredCards.length, ['вакансия', 'вакансии', 'вакансий']) }}
      </span>
    </div>

    <!-- Загрузка -->
    <div v-if="loading" class="kanban kanban--loading" aria-label="Загрузка доски">
      <div v-for="n in 5" :key="n" class="kanban-col">
        <div class="skeleton skeleton-pill"></div>
        <div class="skeleton skeleton-card"></div>
        <div class="skeleton skeleton-card skeleton-card--short"></div>
      </div>
    </div>

    <!-- Ошибка загрузки -->
    <div v-else-if="loadError && !cards.length" class="surface empty-state board-message">
      <div class="empty-state__title">Не удалось загрузить доску</div>
      <p class="empty-state__text">{{ loadError }}</p>
      <button type="button" class="btn btn-secondary" @click="loadCards()">Повторить</button>
    </div>

    <!-- Совсем нет активных вакансий -->
    <template v-else-if="!cards.length">
      <div class="status-pills" aria-hidden="true">
        <div
          v-for="column in columns"
          :key="column.id"
          class="status-pill"
          :class="toneClass(toneByPosition(column.position))"
        >
          <span class="status-pill__name">{{ column.name }}</span>
          <span class="status-pill__count">0</span>
        </div>
      </div>

      <div class="board-empty">
        <h2 class="board-empty__title">Всё начинается с одной вакансии</h2>
        <p class="board-empty__text">
          Нашли интересную позицию? Сохраните компанию, условия и контакт HR. JobFlow поможет не
          потерять следующий шаг и напомнит о дедлайне.
        </p>
        <button type="button" class="btn btn-primary" @click="openCreate(null)">
          Добавить первую вакансию
        </button>
        <p class="board-empty__hint">
          Первый шаг — сохранить вакансию. Задачи, контакты и заметки наполнятся по мере работы.
        </p>
      </div>
    </template>

    <!-- Доска -->
    <template v-else>
      <div v-if="!filteredCards.length" class="filter-empty">
        <span>По вашему запросу ничего не найдено.</span>
        <button type="button" class="btn-link" @click="resetFilters">Сбросить фильтры</button>
      </div>

      <div ref="kanbanRef" class="kanban" :class="{ 'is-dragging': draggingCard }">
        <section
          v-for="column in columns"
          :key="column.id"
          class="kanban-col"
          :class="{ 'is-drag-over': dragOverColumnId === column.id }"
          :data-column-id="column.id"
          :aria-label="column.name"
        >
          <div
            class="status-pill"
            :class="toneClass(toneByPosition(column.position))"
          >
            <span class="status-pill__name">{{ column.name }}</span>
            <span class="status-pill__count">{{ countForColumn(column.id) }}</span>
          </div>

          <div class="kanban-col__cards">
            <VacancyCard
              v-for="card in cardsForColumn(column.id)"
              :key="card.id"
              :card="card"
              :column="column"
              :now="nowTick"
              @open="handleCardOpen(card.id)"
              @pointerdown="onCardPointerDown($event, card)"
              @touchstart="onCardTouchStart($event, card)"
            />

            <button type="button" class="add-card-btn" @click="openCreate(column.id)">
              <Plus :size="15" aria-hidden="true" />
              Новая вакансия
            </button>
          </div>
        </section>
      </div>
    </template>

    <VacancyDrawer
      :open="drawerOpen"
      :card="detailCard"
      :columns="columns"
      :loading="detailLoading"
      @close="closeDrawer"
      @edit="openEdit"
      @changed="onDrawerChanged"
    />

    <VacancyFormModal
      :open="createModalOpen"
      :columns="columns"
      :default-column-id="createColumnId"
      @close="createModalOpen = false"
      @saved="onCreated"
    />

    <VacancyFormModal
      :open="editModalOpen"
      :card="editCard"
      :columns="columns"
      @close="editModalOpen = false"
      @saved="onUpdated"
      @deleted="onDeleted"
    />
  </div>
</template>

<style scoped>
.vacancies-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-top: 22px;
  margin-bottom: 22px;
}

.status-pills {
  display: flex;
  flex-wrap: nowrap;
  gap: 12px;
  overflow-x: auto;
  padding-bottom: 4px;
  scrollbar-width: thin;
}
.status-pills .status-pill {
  flex: 0 0 184px;
}

.status-pill {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 29px;
  padding: 4px 12px;
  border-radius: 6px;
  background: var(--tone-bg);
  color: var(--tone-text);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.25;
  white-space: nowrap;
}
.status-pill__name {
  overflow: hidden;
  text-overflow: ellipsis;
}
.status-pill__count {
  font-weight: 500;
  opacity: 0.9;
}

.kanban {
  display: flex;
  align-items: stretch;
  gap: 13px;
  margin: 0 calc(var(--page-pad-x) * -1);
  padding: 0 var(--page-pad-x) 14px;
  overflow-x: auto;
  scrollbar-width: thin;
  scrollbar-color: #d9d6cf transparent;
  min-height: 420px;
}

.kanban-col {
  display: flex;
  flex-direction: column;
  flex: 0 0 208px;
  min-height: 380px;
  padding: 0 6px 10px;
  border-radius: 12px;
  transition:
    background-color 0.15s ease,
    box-shadow 0.15s ease;
}
.kanban-col .status-pill {
  margin-bottom: 12px;
}
.kanban-col.is-drag-over {
  background: #f1f6fd;
  box-shadow: inset 0 0 0 2px #93b3e8;
}
.kanban-col.is-drag-over .status-pill {
  box-shadow: 0 0 0 2px rgba(47, 102, 201, 0.25);
}

.kanban-col__cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
  flex: 1;
}

.add-card-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  align-self: flex-start;
  margin-top: 2px;
  padding: 8px 6px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--blue);
  font-size: 12.5px;
  font-weight: 550;
  white-space: nowrap;
  transition: background-color 0.15s ease;
}
.add-card-btn:hover {
  background: var(--blue-soft);
}

.board-empty {
  width: 100%;
  max-width: 672px;
  margin: 44px auto 0;
  padding: 42px 44px 38px;
  border-radius: 14px;
  background: #f8f7f4;
}
.board-empty__title {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.015em;
}
.board-empty__text {
  max-width: 440px;
  margin-top: 16px;
  font-size: 14px;
  line-height: 1.55;
  color: var(--muted);
}
.board-empty .btn {
  margin-top: 26px;
}
.board-empty__hint {
  margin-top: 16px;
  font-size: 12px;
  color: var(--muted);
}

.board-message {
  margin-top: 24px;
}

.filter-empty {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  padding: 10px 14px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--bg-subtle);
  font-size: 13px;
  color: var(--muted);
}

.skeleton-pill {
  height: 29px;
  margin-bottom: 12px;
  border-radius: 6px;
}
.skeleton-card {
  height: 148px;
  border-radius: 10px;
}
.skeleton-card--short {
  height: 132px;
  opacity: 0.7;
}
.kanban--loading .kanban-col {
  padding: 0;
}

.is-dragging :deep(.vacancy-card:not(.is-dragging)) {
  opacity: 0.92;
}
:deep(.vacancy-card.is-dragging) {
  opacity: 0.28;
  transform: none;
  box-shadow: none;
}
.kanban.is-dragging {
  scroll-behavior: auto;
}

@media (max-width: 1024px) {
  .kanban {
    margin: 0 calc(var(--page-pad-x) * -1);
  }
}

@media (max-width: 640px) {
  .vacancies-toolbar {
    margin-top: 16px;
    margin-bottom: 16px;
  }
  .kanban-col {
    flex-basis: 236px;
  }
  .status-pills .status-pill {
    flex-basis: 200px;
  }
  .board-empty {
    margin-top: 24px;
    padding: 28px 22px 26px;
  }
  .board-empty__title {
    font-size: 18px;
  }
}
</style>
