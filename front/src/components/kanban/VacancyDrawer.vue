<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import {
  ArrowUpRight,
  Archive,
  Check,
  Loader2,
  Pencil,
  Plus,
  RotateCcw,
  X,
} from 'lucide-vue-next'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import ContactFormModal from '@/components/forms/ContactFormModal.vue'
import NoteFormModal from '@/components/forms/NoteFormModal.vue'
import TaskFormModal from '@/components/forms/TaskFormModal.vue'
import { getApiError } from '@/api/http'
import { archiveCard, moveCard, restoreCard, updateCard } from '@/api/cards'
import { deleteContact } from '@/api/contacts'
import { completeTask, reopenTask } from '@/api/tasks'
import { useUiStore } from '@/stores/ui'
import {
  formatDate,
  formatDateTime,
  formatMoment,
  remainingLabel,
} from '@/utils/date'
import {
  contactHref,
  contactLine,
  contactTypeLabel,
  formatSalary,
  hostLabel,
  toneByPosition,
  toneClass,
  workFormatLabel,
} from '@/utils/format'
import { lockBodyScroll, unlockBodyScroll } from '@/utils/scrollLock'

const props = defineProps({
  open: { type: Boolean, default: false },
  card: { type: Object, default: null },
  columns: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'edit', 'changed'])

const ui = useUiStore()
let locked = false

const stageBusy = ref(false)
const archiveBusy = ref(false)
const appliedBusy = ref(false)
const togglingTaskId = ref(null)

const contactModal = reactive({ open: false, contact: null })
const taskModal = reactive({ open: false, task: null })
const noteModal = reactive({ open: false, note: null })
const contactConfirm = reactive({ open: false, contact: null, loading: false })

const sortedContacts = computed(() =>
  [...(props.card?.contacts || [])].sort((a, b) => a.name.localeCompare(b.name, 'ru')),
)
const sortedTasks = computed(() => [
  ...(props.card?.tasks || []).sort(
    (a, b) =>
      Number(a.is_completed) - Number(b.is_completed) ||
      Number(a.is_overdue) - Number(b.is_overdue) ||
      String(a.due_at || '9999').localeCompare(String(b.due_at || '9999')),
  ),
])
const sortedNotes = computed(() =>
  [...(props.card?.notes || [])].sort((a, b) =>
    String(b.updated_at || '').localeCompare(String(a.updated_at || '')),
  ),
)

const stageColumn = computed(
  () => props.columns.find((column) => column.id === props.card?.column_id) || null,
)
const stageTone = computed(() => toneClass(toneByPosition(stageColumn.value?.position ?? 0)))
const salaryLabel = computed(() => formatSalary(props.card?.salary) || 'Не указана')
const formatLabel = computed(() => workFormatLabel(props.card?.work_format) || 'Не указан')
const sourceLabel = computed(() => hostLabel(props.card?.url, 28))

function lockScroll() {
  if (!locked) {
    locked = true
    lockBodyScroll()
  }
}

function releaseScroll() {
  if (locked) {
    locked = false
    unlockBodyScroll()
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) lockScroll()
    else releaseScroll()
  },
  { immediate: true },
)

function onKeydown(event) {
  if (event.key !== 'Escape' || !props.open) return
  if (document.querySelector('[data-modal-layer]')) return
  emit('close')
}

window.addEventListener('keydown', onKeydown)
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  releaseScroll()
})

function requestClose() {
  if (archiveBusy.value) return
  emit('close')
}

async function onStageChange(event) {
  if (!props.card || stageBusy.value) return
  const targetId = Number(event.target.value)
  if (!targetId || targetId === props.card.column_id) return
  stageBusy.value = true
  try {
    await moveCard(props.card.id, { column_id: targetId })
    const column = props.columns.find((item) => item.id === targetId)
    ui.success(column ? `Этап изменён: ${column.name}` : 'Этап изменён')
    emit('changed')
  } catch (error) {
    event.target.value = props.card.column_id
    ui.error(getApiError(error).message)
  } finally {
    stageBusy.value = false
  }
}

async function markApplied() {
  if (!props.card || appliedBusy.value) return
  appliedBusy.value = true
  try {
    await updateCard(props.card.id, { applied_at: new Date().toISOString() })
    ui.success('Отклик отмечен отправленным')
    emit('changed')
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    appliedBusy.value = false
  }
}

async function onArchiveToggle() {
  if (!props.card || archiveBusy.value) return
  archiveBusy.value = true
  try {
    if (props.card.is_archived) {
      await restoreCard(props.card.id)
      ui.success('Вакансия возвращена на доску')
    } else {
      await archiveCard(props.card.id)
      ui.success('Вакансия перенесена в архив')
    }
    emit('changed')
    emit('close')
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    archiveBusy.value = false
  }
}

function openAddContact() {
  contactModal.contact = null
  contactModal.open = true
}
function openEditContact(contact) {
  contactModal.contact = contact
  contactModal.open = true
}
function askDeleteContact(contact) {
  contactConfirm.contact = contact
  contactConfirm.open = true
}
async function confirmDeleteContact() {
  if (!contactConfirm.contact || contactConfirm.loading) return
  contactConfirm.loading = true
  try {
    await deleteContact(contactConfirm.contact.id)
    ui.success('Контакт удалён')
    contactConfirm.open = false
    contactConfirm.contact = null
    emit('changed')
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    contactConfirm.loading = false
  }
}

function openAddTask() {
  taskModal.task = null
  taskModal.open = true
}
function openEditTask(task) {
  taskModal.task = task
  taskModal.open = true
}

async function toggleTask(task) {
  if (togglingTaskId.value) return
  togglingTaskId.value = task.id
  try {
    if (task.is_completed) {
      await reopenTask(task.id)
      ui.success('Задача возвращена в работу')
    } else {
      await completeTask(task.id)
      ui.success('Задача завершена')
    }
    emit('changed')
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    togglingTaskId.value = null
  }
}

function taskBadge(task) {
  if (task.is_completed) return { tone: 'green', text: 'Завершена' }
  if (task.is_overdue) return { tone: 'red', text: 'Просрочено' }
  const remaining = remainingLabel(task.due_at)
  if (remaining) return { tone: 'orange', text: remaining }
  return null
}

function taskDeadline(task) {
  if (!task.due_at) return 'Без срока'
  return `Дедлайн · ${formatDateTime(task.due_at)}`
}

function openAddNote() {
  noteModal.note = null
  noteModal.open = true
}
function openEditNote(note) {
  noteModal.note = note
  noteModal.open = true
}

function onChildSaved() {
  emit('changed')
}
function onChildDeleted() {
  emit('changed')
}
</script>

<template>
  <Teleport to="body">
    <Transition name="drawer">
      <div v-if="open" class="drawer-layer" @mousedown.self="requestClose">
        <aside class="drawer-panel" role="dialog" aria-modal="true" aria-label="Карточка вакансии">
          <template v-if="card">
            <div class="drawer-top">
              <a
                v-if="card.url"
                class="drawer-top__external"
                :href="card.url"
                target="_blank"
                rel="noopener noreferrer"
              >
                <ArrowUpRight :size="15" aria-hidden="true" />
                Открыть отдельно
              </a>
              <span v-else class="drawer-top__external is-disabled">
                <ArrowUpRight :size="15" aria-hidden="true" />
                Источник не указан
              </span>

              <div class="drawer-top__actions">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  :disabled="archiveBusy"
                  @click="onArchiveToggle"
                >
                  <Loader2 v-if="archiveBusy" :size="15" class="spin" aria-hidden="true" />
                  <component
                    :is="card.is_archived ? RotateCcw : Archive"
                    v-else
                    :size="15"
                    aria-hidden="true"
                  />
                  {{ card.is_archived ? 'Восстановить' : 'В архив' }}
                </button>
                <button type="button" class="icon-btn" aria-label="Закрыть" @click="requestClose">
                  <X :size="20" />
                </button>
              </div>
            </div>

            <div class="drawer-body">
              <header class="drawer-heading">
                <h2 class="drawer-title">{{ card.title }}</h2>
                <p class="drawer-company">{{ card.company_name }}</p>
                <span v-if="card.is_archived" class="badge tone-surface tone-gray">
                  В архиве{{ card.archived_at ? ` · ${formatDate(card.archived_at)}` : '' }}
                </span>
              </header>

              <div class="drawer-info">
                <div class="drawer-info__item">
                  <div class="drawer-info__label">Этап</div>
                  <div class="stage-select" :class="stageTone">
                    <select
                      :value="card.column_id"
                      class="stage-select__control"
                      aria-label="Этап поиска работы"
                      :disabled="stageBusy || archiveBusy || card.is_archived"
                      @change="onStageChange"
                    >
                      <option v-for="column in columns" :key="column.id" :value="column.id">
                        {{ column.name }}
                      </option>
                    </select>
                    <Loader2 v-if="stageBusy" :size="14" class="spin" aria-hidden="true" />
                  </div>
                </div>

                <div class="drawer-info__item">
                  <div class="drawer-info__label">Зарплата</div>
                  <div class="drawer-info__value">{{ salaryLabel }}</div>
                </div>

                <div class="drawer-info__item">
                  <div class="drawer-info__label">Формат</div>
                  <div class="drawer-info__value">{{ formatLabel }}</div>
                </div>

                <div class="drawer-info__item">
                  <div class="drawer-info__label">Отклик отправлен</div>
                  <div v-if="card.applied_at" class="drawer-info__value">
                    {{ formatDate(card.applied_at) }}
                  </div>
                  <div v-else class="drawer-info__value drawer-info__value--muted">
                    Ещё не отправлен
                    <button
                      type="button"
                      class="btn-link drawer-info__action"
                      :disabled="appliedBusy"
                      @click="markApplied"
                    >
                      Отметить
                    </button>
                  </div>
                </div>

                <div class="drawer-info__item">
                  <div class="drawer-info__label">Следующее событие</div>
                  <div
                    class="drawer-info__value"
                    :class="{ 'drawer-info__value--muted': !card.due_at }"
                  >
                    {{ card.due_at ? formatDateTime(card.due_at) : 'Не запланировано' }}
                  </div>
                </div>

                <div class="drawer-info__item">
                  <div class="drawer-info__label">Создано</div>
                  <div class="drawer-info__value">{{ formatDate(card.created_at) }}</div>
                </div>

                <div class="drawer-info__item">
                  <div class="drawer-info__label">Источник</div>
                  <a
                    v-if="card.url"
                    class="drawer-info__link"
                    :href="card.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    :title="card.url"
                  >
                    {{ sourceLabel }}
                    <ArrowUpRight :size="13" aria-hidden="true" />
                  </a>
                  <div v-else class="drawer-info__value drawer-info__value--muted">Не указан</div>
                </div>
              </div>

              <section class="drawer-section">
                <div class="drawer-section__head">
                  <h3 class="drawer-section__title">Контакты</h3>
                  <button type="button" class="btn-link" @click="openAddContact">
                    <Plus :size="15" aria-hidden="true" />
                    Добавить контакт
                  </button>
                </div>

                <p v-if="!sortedContacts.length" class="drawer-empty">
                  Контактов пока нет. Добавьте рекрутера или найм-менеджера, чтобы не потерять
                  связь.
                </p>

                <div v-else class="contact-list">
                  <div v-for="contact in sortedContacts" :key="contact.id" class="contact-row">
                    <div class="contact-row__main">
                      <div class="contact-row__name">{{ contact.name }}</div>
                      <div v-if="contact.company || contact.position" class="contact-row__meta">
                        {{ [contact.company, contact.position].filter(Boolean).join(' · ') }}
                      </div>
                      <a
                        v-if="contactHref(contact.contact_type, contact.contact_value)"
                        class="contact-row__channel"
                        :href="contactHref(contact.contact_type, contact.contact_value)"
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {{ contactTypeLabel(contact.contact_type) }} · {{ contact.contact_value }}
                        <ArrowUpRight :size="13" aria-hidden="true" />
                      </a>
                      <span v-else class="contact-row__channel contact-row__channel--plain">
                        {{ contactLine(contact) }}
                      </span>
                    </div>
                    <div class="contact-row__actions">
                      <button type="button" class="btn-link" @click="openEditContact(contact)">
                        Изменить
                      </button>
                      <button
                        type="button"
                        class="btn-link btn-link--danger"
                        @click="askDeleteContact(contact)"
                      >
                        Удалить
                      </button>
                    </div>
                  </div>
                </div>
              </section>

              <section class="drawer-section">
                <div class="drawer-section__head">
                  <h3 class="drawer-section__title">Задачи</h3>
                  <button type="button" class="btn-link" @click="openAddTask">
                    <Plus :size="15" aria-hidden="true" />
                    Добавить задачу
                  </button>
                </div>

                <p v-if="!sortedTasks.length" class="drawer-empty">
                  Задач по этой вакансии пока нет. Добавьте следующий шаг и срок — JobFlow напомнит
                  о дедлайне.
                </p>

                <div v-else class="task-list">
                  <article v-for="task in sortedTasks" :key="task.id" class="task-card">
                    <div class="task-card__top">
                      <button
                        type="button"
                        class="task-check"
                        :class="{ 'is-checked': task.is_completed }"
                        :disabled="togglingTaskId === task.id"
                        :aria-label="
                          task.is_completed ? 'Вернуть задачу в работу' : 'Завершить задачу'
                        "
                        :title="task.is_completed ? 'Вернуть в работу' : 'Завершить задачу'"
                        @click="toggleTask(task)"
                      >
                        <Loader2
                          v-if="togglingTaskId === task.id"
                          :size="13"
                          class="spin"
                          aria-hidden="true"
                        />
                        <Check v-else-if="task.is_completed" :size="13" aria-hidden="true" />
                      </button>
                      <div class="task-card__name" :class="{ 'is-done': task.is_completed }">
                        {{ task.name }}
                      </div>
                      <span
                        v-if="taskBadge(task)"
                        class="badge task-card__badge"
                        :class="toneClass(taskBadge(task).tone)"
                        style="background: var(--tone-bg); color: var(--tone-text)"
                      >
                        {{ taskBadge(task).text }}
                      </span>
                    </div>

                    <div class="task-card__deadline">{{ taskDeadline(task) }}</div>

                    <template v-if="task.description">
                      <div class="task-card__label">Описание</div>
                      <div class="task-card__description">{{ task.description }}</div>
                    </template>

                    <div class="task-card__actions">
                      <button type="button" class="btn-link" @click="openEditTask(task)">
                        Изменить
                      </button>
                      <button
                        type="button"
                        class="btn-link btn-link--danger"
                        @click="openEditTask(task)"
                      >
                        Удалить
                      </button>
                    </div>
                  </article>
                </div>
              </section>

              <div class="drawer-two-col">
                <section class="drawer-section drawer-section--flat">
                  <h3 class="drawer-section__title">Описание вакансии</h3>
                  <p v-if="card.description" class="drawer-description">{{ card.description }}</p>
                  <p v-else class="drawer-empty">Описание не добавлено.</p>
                </section>

                <section class="drawer-section drawer-section--flat">
                  <div class="drawer-section__head">
                    <h3 class="drawer-section__title">Заметки</h3>
                    <button type="button" class="btn-link" @click="openAddNote">
                      <Plus :size="15" aria-hidden="true" />
                      Добавить
                    </button>
                  </div>
                  <p v-if="!sortedNotes.length" class="drawer-empty">Заметок пока нет.</p>
                  <div v-else class="note-list">
                    <article v-for="note in sortedNotes" :key="note.id" class="note-item">
                      <div class="note-item__title">{{ note.title }}</div>
                      <p class="note-item__text">{{ note.description }}</p>
                      <div class="note-item__foot">
                        <span class="note-item__date">
                          {{ formatMoment(note.updated_at || note.created_at) }}
                        </span>
                        <span class="note-item__actions">
                          <button type="button" class="btn-link" @click="openEditNote(note)">
                            Изменить
                          </button>
                          <button
                            type="button"
                            class="btn-link btn-link--danger"
                            @click="openEditNote(note)"
                          >
                            Удалить
                          </button>
                        </span>
                      </div>
                    </article>
                  </div>
                </section>
              </div>
            </div>

            <footer class="drawer-footer">
              <span class="drawer-footer__note">Все изменения сохранены</span>
              <button type="button" class="btn btn-secondary" @click="emit('edit', card)">
                <Pencil :size="15" aria-hidden="true" />
                Редактировать
              </button>
            </footer>
          </template>

          <div v-else class="drawer-loading">
            <Loader2 :size="22" class="spin" aria-hidden="true" />
            <span>Загружаем карточку вакансии…</span>
          </div>
        </aside>
      </div>
    </Transition>
  </Teleport>

  <template v-if="card">
    <ContactFormModal
      :open="contactModal.open"
      :contact="contactModal.contact"
      :fixed-card-id="card.id"
      :allow-link-existing="!contactModal.contact"
      @close="contactModal.open = false"
      @saved="onChildSaved"
      @deleted="onChildDeleted"
    />

    <TaskFormModal
      :open="taskModal.open"
      :task="taskModal.task"
      :fixed-card-id="card.id"
      @close="taskModal.open = false"
      @saved="onChildSaved"
      @deleted="onChildDeleted"
    />

    <NoteFormModal
      :open="noteModal.open"
      :note="noteModal.note"
      :fixed-card-id="card.id"
      @close="noteModal.open = false"
      @saved="onChildSaved"
      @deleted="onChildDeleted"
    />

    <ConfirmDialog
      :open="contactConfirm.open"
      title="Удалить контакт?"
      :item-name="contactConfirm.contact?.name || ''"
      message="Контакт будет удалён из общего списка и связанных вакансий. Сами вакансии сохранятся. Это действие нельзя отменить."
      confirm-label="Удалить"
      cancel-label="Отмена"
      :loading="contactConfirm.loading"
      @cancel="contactConfirm.open = false"
      @confirm="confirmDeleteContact"
    />
  </template>
</template>

<style scoped>
.drawer-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 24px 14px 32px;
  flex-shrink: 0;
}
.drawer-top__external {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--ink-soft);
  font-size: 12.5px;
  font-weight: 500;
  text-decoration: none;
}
.drawer-top__external:hover {
  color: var(--ink);
  text-decoration: none;
}
.drawer-top__external.is-disabled {
  color: var(--muted-light);
  cursor: default;
}
.drawer-top__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.drawer-body {
  flex: 1;
  min-height: 0;
  padding: 4px 32px 28px;
  overflow-y: auto;
}

.drawer-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  column-gap: 12px;
  row-gap: 6px;
  margin-bottom: 26px;
}
.drawer-title {
  font-size: 28px;
  line-height: 1.15;
  font-weight: 750;
  letter-spacing: -0.025em;
  overflow-wrap: anywhere;
}
.drawer-company {
  font-size: 13.5px;
  color: var(--muted);
}

.drawer-info {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px 28px;
  padding-bottom: 26px;
  border-bottom: 1px solid var(--line);
}
.drawer-info__item {
  min-width: 0;
}
.drawer-info__label {
  margin-bottom: 6px;
  font-size: 12px;
  color: var(--muted);
}
.drawer-info__value {
  font-size: 13.5px;
  font-weight: 500;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.drawer-info__value--muted {
  font-weight: 400;
  color: var(--muted);
}
.drawer-info__action {
  margin-left: 6px;
  font-size: 12.5px;
  vertical-align: baseline;
}
.drawer-info__link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  color: var(--blue);
  font-size: 13px;
  font-weight: 500;
  overflow-wrap: anywhere;
}
.stage-select {
  position: relative;
  display: inline-flex;
  align-items: center;
  max-width: 100%;
  border-radius: 7px;
  background: var(--tone-bg);
  color: var(--tone-text);
}
.stage-select__control {
  max-width: 100%;
  padding: 5px 26px 5px 9px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--tone-text);
  font-size: 12.5px;
  font-weight: 600;
  appearance: none;
  cursor: pointer;
  text-overflow: ellipsis;
}
.stage-select__control:disabled {
  cursor: default;
  opacity: 0.85;
}
.stage-select::after {
  content: '';
  position: absolute;
  right: 10px;
  top: 50%;
  width: 6px;
  height: 6px;
  border-right: 1.6px solid currentColor;
  border-bottom: 1.6px solid currentColor;
  transform: translateY(-70%) rotate(45deg);
  pointer-events: none;
}
.stage-select > svg {
  margin-right: 8px;
}

.drawer-section {
  padding: 24px 0 4px;
}
.drawer-section + .drawer-section {
  margin-top: 0;
}
.drawer-section__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
}
.drawer-section__title {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--ink);
}
.drawer-empty {
  font-size: 13px;
  line-height: 1.5;
  color: var(--muted);
}

.contact-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.contact-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
  border-radius: 10px;
  background: var(--bg-subtle);
}
.contact-row__main {
  min-width: 0;
}
.contact-row__name {
  font-size: 13.5px;
  font-weight: 600;
}
.contact-row__meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--muted);
}
.contact-row__channel {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 7px;
  color: var(--blue);
  font-size: 12.5px;
  font-weight: 500;
  overflow-wrap: anywhere;
}
.contact-row__channel--plain {
  color: var(--ink-soft);
}
.contact-row__actions {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  flex-shrink: 0;
}

.task-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.task-card {
  padding: 14px 16px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #ffffff;
}
.task-card__top {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}
.task-check {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 17px;
  height: 17px;
  margin-top: 1px;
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
.task-card__name {
  flex: 1;
  min-width: 0;
  font-size: 13.5px;
  font-weight: 550;
  line-height: 1.35;
  overflow-wrap: anywhere;
}
.task-card__name.is-done {
  color: var(--muted);
  text-decoration: line-through;
}
.task-card__badge {
  flex-shrink: 0;
  font-size: 11.5px;
}
.task-card__deadline {
  margin: 7px 0 0 27px;
  font-size: 12.5px;
  color: var(--muted);
}
.task-card__label {
  margin: 12px 0 0 27px;
  font-size: 11.5px;
  color: var(--muted-light);
}
.task-card__description {
  margin: 3px 0 0 27px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--ink-soft);
  white-space: pre-line;
  overflow-wrap: anywhere;
}
.task-card__actions {
  display: flex;
  justify-content: flex-end;
  gap: 14px;
  margin-top: 10px;
}

.drawer-two-col {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 28px;
  padding-top: 24px;
  margin-top: 20px;
  border-top: 1px solid var(--line);
}
.drawer-section--flat {
  padding: 0;
  min-width: 0;
}
.drawer-section--flat .drawer-section__head {
  margin-bottom: 10px;
}
.drawer-description {
  font-size: 13px;
  line-height: 1.6;
  color: var(--ink-soft);
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.note-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.note-item__title {
  font-size: 13px;
  font-weight: 600;
}
.note-item__text {
  margin-top: 4px;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--muted);
  white-space: pre-line;
  overflow-wrap: anywhere;
}
.note-item__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 7px;
}
.note-item__date {
  font-size: 11.5px;
  color: var(--muted-light);
}
.note-item__actions {
  display: inline-flex;
  gap: 12px;
}
.note-item__actions .btn-link {
  font-size: 12px;
}

.drawer-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 32px;
  border-top: 1px solid var(--line);
  background: #ffffff;
  flex-shrink: 0;
}
.drawer-footer__note {
  font-size: 12px;
  color: var(--muted-light);
}

.drawer-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  height: 100%;
  color: var(--muted);
  font-size: 13px;
}

@media (max-width: 640px) {
  .drawer-top {
    padding: 14px 14px 10px 18px;
  }
  .drawer-body {
    padding: 4px 18px 22px;
  }
  .drawer-title {
    font-size: 24px;
  }
  .drawer-info {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 18px 16px;
  }
  .drawer-two-col {
    grid-template-columns: 1fr;
    gap: 22px;
  }
  .drawer-footer {
    padding: 12px 18px;
  }
  .drawer-footer__note {
    display: none;
  }
  .drawer-footer .btn {
    width: 100%;
  }
  .contact-row {
    flex-direction: column;
    gap: 10px;
  }
  .contact-row__actions {
    flex-direction: row;
    gap: 16px;
  }
  .drawer-top__external {
    font-size: 12px;
  }
}
</style>
