<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { Loader2, Trash2 } from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { getApiError } from '@/api/http'
import { fetchAllCards } from '@/api/cards'
import { createTask, deleteTask, updateTask } from '@/api/tasks'
import { useUiStore } from '@/stores/ui'
import { combineLocalDateTime, splitLocalDateTime } from '@/utils/date'

const props = defineProps({
  open: { type: Boolean, default: false },
  task: { type: Object, default: null },
  fixedCardId: { type: [Number, String], default: null },
})
const emit = defineEmits(['close', 'saved', 'deleted'])

const ui = useUiStore()
const formId = 'task-form'
const isEdit = computed(() => Boolean(props.task?.id))
const isCardFixed = computed(() => props.fixedCardId !== null && props.fixedCardId !== undefined && props.fixedCardId !== '')

const form = reactive({
  name: '',
  description: '',
  card_id: null,
  dueDate: '',
  dueTime: '',
})
const cards = ref([])
const loadingCards = ref(false)
const errors = ref({})
const serverError = ref('')
const saving = ref(false)
const confirmOpen = ref(false)
const deleting = ref(false)
const nameInput = ref(null)

const fixedCard = computed(() => {
  if (!isCardFixed.value) return null
  const id = Number(props.fixedCardId)
  return cards.value.find((card) => card.id === id) || null
})

const title = computed(() => (isEdit.value ? 'Редактировать задачу' : 'Новая задача'))
const subtitle = computed(() =>
  isEdit.value
    ? 'Изменения сразу отразятся в списке задач и в карточке вакансии.'
    : 'Вакансию можно не выбирать — запись сохранится самостоятельно.',
)

async function loadCards() {
  loadingCards.value = true
  try {
    cards.value = await fetchAllCards()
  } catch {
    cards.value = []
  } finally {
    loadingCards.value = false
  }
}

function resetForm() {
  const task = props.task
  errors.value = {}
  serverError.value = ''
  confirmOpen.value = false
  if (task?.id) {
    form.name = task.name || ''
    form.description = task.description || ''
    const { date, time } = splitLocalDateTime(task.due_at)
    form.dueDate = date
    form.dueTime = time
    form.card_id = task.card_id ?? (isCardFixed.value ? Number(props.fixedCardId) : null)
  } else {
    form.name = ''
    form.description = ''
    form.dueDate = ''
    form.dueTime = ''
    form.card_id = isCardFixed.value ? Number(props.fixedCardId) : null
  }
  if (props.open) {
    loadCards()
    if (!task?.id) nextTick(() => nameInput.value?.focus())
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) resetForm()
  },
  { immediate: true },
)

function onDueDateChange() {
  if (form.dueDate && !form.dueTime) form.dueTime = '18:00'
  if (!form.dueDate) form.dueTime = ''
  clearError('due')
}

function clearError(field) {
  if (errors.value[field]) errors.value = { ...errors.value, [field]: '' }
  if (serverError.value) serverError.value = ''
}

function validate() {
  const next = {}
  if (!form.name.trim()) next.name = 'Укажите название задачи'
  if (form.dueDate && !form.dueTime) next.due = 'Укажите время или очистите дату'
  errors.value = next
  return Object.keys(next).length === 0
}

async function submit() {
  serverError.value = ''
  if (!validate()) {
    serverError.value = 'Проверьте выделенные поля и попробуйте снова.'
    return
  }
  saving.value = true
  try {
    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
      due_at: combineLocalDateTime(form.dueDate, form.dueTime),
      card_id: form.card_id ? Number(form.card_id) : null,
    }
    if (isEdit.value) {
      const updated = await updateTask(props.task.id, payload)
      ui.success('Задача сохранена')
      emit('saved', updated)
    } else {
      const created = await createTask(payload)
      ui.success('Задача создана')
      emit('saved', created)
    }
    emit('close')
  } catch (error) {
    serverError.value = getApiError(error).message
  } finally {
    saving.value = false
  }
}

async function confirmDelete() {
  if (!props.task?.id || deleting.value) return
  deleting.value = true
  try {
    await deleteTask(props.task.id)
    ui.success('Задача удалена')
    confirmOpen.value = false
    emit('deleted', props.task.id)
    emit('close')
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    deleting.value = false
  }
}

function requestClose() {
  if (saving.value || deleting.value) return
  emit('close')
}
</script>

<template>
  <BaseModal
    :open="open"
    :title="title"
    :subtitle="subtitle"
    size="md"
    :close-on-backdrop="!saving && !deleting"
    @close="requestClose"
  >
    <form :id="formId" class="form-grid" novalidate @submit.prevent="submit">
      <div class="field">
        <label class="field__label" for="task-name">
          Название задачи <span class="req">*</span>
        </label>
        <input
          id="task-name"
          ref="nameInput"
          v-model="form.name"
          class="input"
          :class="{ 'is-invalid': errors.name }"
          type="text"
          placeholder="Обновить портфолио"
          maxlength="200"
          autocomplete="off"
          @input="clearError('name')"
        />
        <div v-if="errors.name" class="field__error">{{ errors.name }}</div>
      </div>

      <div class="field">
        <label class="field__label" for="task-card">Вакансия · необязательно</label>
        <select
          v-if="!isCardFixed"
          id="task-card"
          v-model="form.card_id"
          class="select"
          :disabled="loadingCards"
        >
          <option :value="null">Без привязки к вакансии</option>
          <option v-for="card in cards" :key="card.id" :value="card.id">
            {{ card.company_name }} · {{ card.title }}{{ card.is_archived ? ' (в архиве)' : '' }}
          </option>
        </select>
        <div v-else class="input input--readonly">
          <template v-if="fixedCard">
            {{ fixedCard.company_name }} · {{ fixedCard.title }}
            <span v-if="fixedCard.is_archived" class="muted">(в архиве)</span>
          </template>
          <template v-else>Текущая вакансия</template>
        </div>
        <div class="field__hint">
          Выберите вакансию при необходимости. Связь можно изменить позже.
        </div>
      </div>

      <div class="form-row form-row--2">
        <div class="field">
          <label class="field__label" for="task-due-date">Дата дедлайна</label>
          <input
            id="task-due-date"
            v-model="form.dueDate"
            class="input"
            :class="{ 'is-invalid': errors.due }"
            type="date"
            @change="onDueDateChange"
            @input="clearError('due')"
          />
        </div>
        <div class="field">
          <label class="field__label" for="task-due-time">Время</label>
          <input
            id="task-due-time"
            v-model="form.dueTime"
            class="input"
            :class="{ 'is-invalid': errors.due }"
            type="time"
            :disabled="!form.dueDate"
            @input="clearError('due')"
          />
          <div class="field__hint">По вашему часовому поясу</div>
        </div>
      </div>
      <div v-if="errors.due" class="field__error field__error--offset">{{ errors.due }}</div>

      <div class="field">
        <label class="field__label" for="task-description">Описание</label>
        <textarea
          id="task-description"
          v-model="form.description"
          class="textarea"
          rows="5"
          placeholder="Добавьте детали, ссылки и материалы, которые пригодятся при выполнении задачи."
          maxlength="5000"
        ></textarea>
      </div>

      <div class="task-status-box">
        <div class="task-status-box__row">
          <span class="field__label">Статус:</span>
          <span class="badge tone-surface tone-green">{{ task?.status_name || 'Активная' }}</span>
        </div>
        <p class="form-note">
          После наступления дедлайна активная задача отмечается как просроченная. За 24 часа и в
          момент срока появится уведомление.
        </p>
      </div>

      <div v-if="serverError" class="form-error-box" role="alert">
        <strong>Не удалось сохранить задачу</strong>
        <span>{{ serverError }}</span>
      </div>
    </form>

    <template #footer>
      <div class="form-foot">
        <div class="form-foot__left">
          <button
            v-if="isEdit"
            type="button"
            class="btn-link btn-link--danger"
            :disabled="saving"
            @click="confirmOpen = true"
          >
            <Trash2 :size="15" aria-hidden="true" />
            Удалить задачу
          </button>
        </div>
        <div class="form-foot__right">
          <button type="button" class="btn btn-secondary" :disabled="saving" @click="requestClose">
            Отмена
          </button>
          <button type="submit" class="btn btn-primary" :form="formId" :disabled="saving">
            <Loader2 v-if="saving" :size="16" class="spin" aria-hidden="true" />
            <span v-if="saving">Сохраняем…</span>
            <span v-else>{{ isEdit ? 'Сохранить' : 'Создать задачу' }}</span>
          </button>
        </div>
      </div>
    </template>
  </BaseModal>

  <ConfirmDialog
    :open="confirmOpen"
    title="Удалить задачу?"
    :item-name="task?.name || ''"
    message="Задача будет удалена вместе с напоминаниями. Это действие нельзя отменить."
    confirm-label="Удалить"
    cancel-label="Отмена"
    :loading="deleting"
    @cancel="confirmOpen = false"
    @confirm="confirmDelete"
  />
</template>

<style scoped>
.input--readonly {
  display: flex;
  align-items: center;
  background: var(--bg-subtle);
  color: var(--ink-soft);
  cursor: default;
}
.field__error--offset {
  margin-top: -10px;
}
.task-status-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-subtle);
}
.task-status-box__row {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
