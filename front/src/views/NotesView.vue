<script setup>
import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { Loader2, Plus, Search } from 'lucide-vue-next'
import NoteFormModal from '@/components/forms/NoteFormModal.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { getApiError } from '@/api/http'
import { deleteNote, listNotes } from '@/api/notes'
import { useUiStore } from '@/stores/ui'
import { formatDate } from '@/utils/date'
import { formatCount } from '@/utils/format'

const ui = useUiStore()

const notes = ref([])
const search = ref('')
const linked = ref('all')
const loading = ref(true)
const loadError = ref('')
const modal = reactive({ open: false, note: null })
const confirm = reactive({ open: false, note: null, loading: false })

let searchTimer = null

const linkedOptions = [
  { value: 'all', label: 'Все заметки' },
  { value: 'linked', label: 'С вакансией' },
  { value: 'unlinked', label: 'Без привязки' },
]

async function loadNotes(silent = false) {
  if (!silent) loading.value = true
  loadError.value = ''
  try {
    notes.value = await listNotes({
      search: search.value.trim() || undefined,
      linked: linked.value === 'all' ? undefined : linked.value,
    })
  } catch (error) {
    loadError.value = getApiError(error).message
    if (!silent) ui.error(loadError.value)
  } finally {
    loading.value = false
  }
}

function onSearchInput() {
  if (searchTimer) window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => loadNotes(true), 260)
}

function resetFilters() {
  search.value = ''
  linked.value = 'all'
  loadNotes(true)
}

function openCreate() {
  modal.note = null
  modal.open = true
}

function openEdit(note) {
  modal.note = note
  modal.open = true
}

async function onSaved() {
  await loadNotes(true)
}

async function onDeleted() {
  await loadNotes(true)
}

function askDelete(note) {
  confirm.note = note
  confirm.open = true
}

async function confirmDelete() {
  if (!confirm.note || confirm.loading) return
  confirm.loading = true
  try {
    await deleteNote(confirm.note.id)
    ui.success('Заметка удалена')
    confirm.open = false
    confirm.note = null
    await loadNotes(true)
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    confirm.loading = false
  }
}

watch(linked, () => loadNotes(true))

onMounted(() => loadNotes())

onBeforeUnmount(() => {
  if (searchTimer) window.clearTimeout(searchTimer)
})
</script>

<template>
  <div class="notes-page">
    <div class="page-head">
      <div class="page-head__text">
        <h1 class="page-title">Заметки</h1>
        <p class="page-subtitle">
          Заметки о поиске работы, встречах и вакансиях — всё под рукой.
        </p>
      </div>
      <div class="page-head__actions">
        <button type="button" class="btn btn-primary" @click="openCreate">
          <Plus :size="16" aria-hidden="true" />
          Создать заметку
        </button>
      </div>
    </div>

    <div class="toolbar notes-toolbar">
      <div class="search-box">
        <Search :size="16" class="search-box__icon" aria-hidden="true" />
        <input
          v-model="search"
          class="input"
          type="search"
          placeholder="Поиск по заметкам"
          aria-label="Поиск по заметкам"
          @input="onSearchInput"
        />
      </div>

      <select v-model="linked" class="select filter-select notes-linked" aria-label="Привязка к вакансии">
        <option v-for="option in linkedOptions" :key="option.value" :value="option.value">
          {{ option.label }}
        </option>
      </select>

      <span class="toolbar__count">
        {{ formatCount(notes.length, ['заметка', 'заметки', 'заметок']) }}
      </span>
    </div>

    <div v-if="loading" class="loading-panel">
      <Loader2 :size="20" class="spin" aria-hidden="true" />
      <span>Загружаем заметки…</span>
    </div>

    <div v-else-if="loadError" class="surface empty-state">
      <div class="empty-state__title">Не удалось загрузить заметки</div>
      <p class="empty-state__text">{{ loadError }}</p>
      <button type="button" class="btn btn-secondary btn-sm" @click="loadNotes()">Повторить</button>
    </div>

    <div v-else-if="!notes.length" class="surface empty-state">
      <template v-if="!search.trim() && linked === 'all'">
        <div class="empty-state__title">Заметок пока нет</div>
        <p class="empty-state__text">
          Записывайте итоги созвонов, вопросы к интервью и мысли о вакансиях — всё сохранится в
          одном месте.
        </p>
        <button type="button" class="btn btn-secondary btn-sm" @click="openCreate">
          Создать заметку
        </button>
      </template>
      <template v-else>
        <div class="empty-state__title">Ничего не найдено</div>
        <p class="empty-state__text">Попробуйте изменить запрос или фильтр привязки к вакансии.</p>
        <button type="button" class="btn btn-secondary btn-sm" @click="resetFilters">
          Сбросить фильтры
        </button>
      </template>
    </div>

    <div v-else class="notes-list">
      <article v-for="note in notes" :key="note.id" class="note-card surface">
        <div class="note-card__main">
          <h2 class="note-card__title">{{ note.title }}</h2>
          <p class="note-card__text">{{ note.description }}</p>
          <div class="note-card__meta">
            <span class="note-card__vacancy" :class="{ 'is-muted': !note.card }">
              {{ note.card ? `${note.card.company_name} · ${note.card.title}` : 'Без привязки к вакансии' }}
            </span>
            <span class="note-card__dot">·</span>
            <span>{{ formatDate(note.updated_at || note.created_at) }}</span>
          </div>
        </div>
        <div class="note-card__actions">
          <button type="button" class="btn-link" @click="openEdit(note)">Изменить</button>
          <button type="button" class="btn-link btn-link--danger" @click="askDelete(note)">
            Удалить
          </button>
        </div>
      </article>
    </div>

    <NoteFormModal
      :open="modal.open"
      :note="modal.note"
      @close="modal.open = false"
      @saved="onSaved"
      @deleted="onDeleted"
    />

    <ConfirmDialog
      :open="confirm.open"
      title="Удалить заметку?"
      :item-name="confirm.note?.title || ''"
      message="Заметка будет удалена из общего списка и карточки вакансии. Сама вакансия сохранится. Это действие нельзя отменить."
      confirm-label="Удалить"
      cancel-label="Отмена"
      :loading="confirm.loading"
      @cancel="confirm.open = false"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.notes-toolbar {
  margin-bottom: 22px;
}
.notes-linked {
  min-width: 170px;
}
.loading-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 9px;
  min-height: 220px;
  color: var(--muted);
  font-size: 13px;
}
.notes-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.note-card {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 24px;
  align-items: start;
  padding: 22px 26px 20px;
  border-radius: 12px;
}
.note-card__main {
  min-width: 0;
}
.note-card__title {
  font-size: 18px;
  line-height: 1.3;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.note-card__text {
  margin-top: 10px;
  max-width: 690px;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--ink-soft);
  white-space: pre-line;
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.note-card__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 18px;
  font-size: 12px;
  color: var(--muted);
}
.note-card__vacancy {
  color: var(--ink-soft);
}
.note-card__vacancy.is-muted {
  color: var(--muted);
}
.note-card__dot {
  color: var(--muted-light);
}
.note-card__actions {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 16px;
  min-width: 82px;
  padding-top: 2px;
}
.note-card__actions .btn-link {
  font-size: 13px;
  font-weight: 550;
}

@media (max-width: 640px) {
  .note-card {
    gap: 14px;
    padding: 18px 16px;
  }
  .note-card__title {
    font-size: 16.5px;
  }
  .note-card__actions {
    min-width: 72px;
    gap: 12px;
  }
  .notes-toolbar {
    margin-bottom: 16px;
  }
}
</style>
