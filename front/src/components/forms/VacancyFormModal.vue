<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { Loader2, Trash2 } from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { getApiError } from '@/api/http'
import { createCard, deleteCard, updateCard } from '@/api/cards'
import { useUiStore } from '@/stores/ui'
import { fromLocalInput, toLocalInput } from '@/utils/date'
import { WORK_FORMATS } from '@/utils/constants'

const props = defineProps({
  open: { type: Boolean, default: false },
  card: { type: Object, default: null },
  columns: { type: Array, default: () => [] },
  defaultColumnId: { type: [Number, String], default: null },
})
const emit = defineEmits(['close', 'saved', 'deleted'])

const ui = useUiStore()
const formId = 'vacancy-form'
const isEdit = computed(() => Boolean(props.card?.id))

const form = reactive({
  title: '',
  company_name: '',
  column_id: null,
  salary: '',
  work_format: '',
  url: '',
  due_at: '',
  description: '',
  applied: false,
  applied_at: '',
})
const contact = reactive({ name: '', contact_type: 'telegram', contact_value: '' })
const errors = ref({})
const serverError = ref('')
const saving = ref(false)
const confirmOpen = ref(false)
const deleting = ref(false)
const titleInput = ref(null)

function formatSalaryInput(value) {
  if (value === null || value === undefined || value === '') return ''
  const number = Number(value)
  if (!Number.isFinite(number)) return ''
  return new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 })
    .format(number)
    .replace(/\u00A0/g, ' ')
}

function resetForm() {
  const card = props.card
  errors.value = {}
  serverError.value = ''
  confirmOpen.value = false
  if (card?.id) {
    form.title = card.title || ''
    form.company_name = card.company_name || ''
    form.column_id = card.column_id ?? props.columns[0]?.id ?? null
    form.salary = formatSalaryInput(card.salary)
    form.work_format = card.work_format || ''
    form.url = card.url || ''
    form.due_at = toLocalInput(card.due_at)
    form.description = card.description || ''
    form.applied = Boolean(card.applied_at)
    form.applied_at = toLocalInput(card.applied_at)
  } else {
    form.title = ''
    form.company_name = ''
    form.column_id = props.defaultColumnId ?? props.columns[0]?.id ?? null
    form.salary = ''
    form.work_format = ''
    form.url = ''
    form.due_at = ''
    form.description = ''
    form.applied = false
    form.applied_at = ''
  }
  contact.name = ''
  contact.contact_type = 'telegram'
  contact.contact_value = ''

  if (props.open && !card?.id) {
    nextTick(() => titleInput.value?.focus())
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) resetForm()
  },
  { immediate: true },
)

watch(
  () => props.columns,
  (columns) => {
    if (props.open && !form.column_id && columns.length) {
      form.column_id = props.defaultColumnId ?? columns[0]?.id ?? null
    }
  },
)

function onSalaryInput(event) {
  const digits = event.target.value.replace(/\D/g, '').slice(0, 10)
  form.salary = digits.replace(/\B(?=(\d{3})+(?!\d))/g, ' ')
}

function onAppliedToggle() {
  if (form.applied && !form.applied_at) {
    form.applied_at = toLocalInput(new Date())
  }
}

function clearError(field) {
  if (errors.value[field]) {
    errors.value = { ...errors.value, [field]: '' }
  }
  if (serverError.value) serverError.value = ''
}

function validate() {
  const next = {}
  if (!form.title.trim()) next.title = 'Укажите должность'
  if (!form.company_name.trim()) next.company_name = 'Укажите название компании'
  if (!form.column_id) next.column_id = 'Выберите этап поиска работы'

  const url = form.url.trim()
  if (url) {
    if (url.length > 1000) next.url = 'Ссылка слишком длинная'
    else if (!/^https?:\/\//i.test(url)) {
      next.url = 'Ссылка должна начинаться с http:// или https://'
    }
  }

  if (!isEdit.value) {
    const contactName = contact.name.trim()
    const contactValue = contact.contact_value.trim()
    if (contactName && !contactValue) next.contact_value = 'Укажите контактные данные'
    if (!contactName && contactValue) next.contact_name = 'Укажите имя рекрутера'
  }

  errors.value = next
  return Object.keys(next).length === 0
}

function buildPayload() {
  const salaryDigits = form.salary.replace(/\D/g, '')
  return {
    title: form.title.trim(),
    company_name: form.company_name.trim(),
    column_id: Number(form.column_id),
    url: form.url.trim() || null,
    salary: salaryDigits ? Number(salaryDigits) : null,
    description: form.description.trim() || null,
    due_at: fromLocalInput(form.due_at),
    applied_at: form.applied
      ? fromLocalInput(form.applied_at) || new Date().toISOString()
      : null,
    work_format: form.work_format || null,
  }
}

async function submit() {
  serverError.value = ''
  if (!validate()) {
    serverError.value = 'Проверьте выделенные поля и попробуйте снова.'
    return
  }
  saving.value = true
  try {
    const cardId = props.card?.id
    if (isEdit.value) {
      const updated = await updateCard(cardId, buildPayload())
      ui.success('Изменения сохранены')
      emit('saved', updated)
    } else {
      const payload = buildPayload()
      const contactName = contact.name.trim()
      const contactValue = contact.contact_value.trim()
      if (contactName && contactValue) {
        payload.contact = {
          name: contactName,
          contact_type: contact.contact_type,
          contact_value: contactValue,
        }
      }
      const created = await createCard(payload)
      ui.success('Вакансия добавлена')
      emit('saved', created)
    }
  } catch (error) {
    serverError.value = getApiError(error).message
  } finally {
    saving.value = false
  }
}

async function confirmDelete() {
  if (!props.card?.id || deleting.value) return
  deleting.value = true
  try {
    await deleteCard(props.card.id)
    ui.success('Вакансия удалена')
    confirmOpen.value = false
    emit('deleted', props.card.id)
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
    :title="isEdit ? 'Редактировать вакансию' : 'Новая вакансия'"
    subtitle="Сохраните контекст — он пригодится в разговоре."
    size="md"
    :close-on-backdrop="!saving && !deleting"
    @close="requestClose"
  >
    <form :id="formId" class="form-grid" novalidate @submit.prevent="submit">
      <div class="field">
        <label class="field__label" for="vacancy-title">
          Должность <span class="req">*</span>
        </label>
        <input
          id="vacancy-title"
          ref="titleInput"
          v-model="form.title"
          class="input"
          :class="{ 'is-invalid': errors.title }"
          type="text"
          placeholder="Product designer"
          maxlength="200"
          autocomplete="off"
          @input="clearError('title')"
        />
        <div v-if="errors.title" class="field__error">{{ errors.title }}</div>
      </div>

      <div class="form-row form-row--2">
        <div class="field">
          <label class="field__label" for="vacancy-company">
            Компания <span class="req">*</span>
          </label>
          <input
            id="vacancy-company"
            v-model="form.company_name"
            class="input"
            :class="{ 'is-invalid': errors.company_name }"
            type="text"
            placeholder="Яндекс"
            maxlength="200"
            autocomplete="off"
            @input="clearError('company_name')"
          />
          <div v-if="errors.company_name" class="field__error">{{ errors.company_name }}</div>
        </div>

        <div class="field">
          <label class="field__label" for="vacancy-column">Этап</label>
          <select
            id="vacancy-column"
            v-model="form.column_id"
            class="select"
            :class="{ 'is-invalid': errors.column_id }"
            @change="clearError('column_id')"
          >
            <option v-for="column in columns" :key="column.id" :value="column.id">
              {{ column.name }}
            </option>
          </select>
          <div v-if="errors.column_id" class="field__error">{{ errors.column_id }}</div>
        </div>
      </div>

      <div class="form-row form-row--2">
        <div class="field">
          <label class="field__label" for="vacancy-salary">Зарплата</label>
          <div class="input-with-suffix">
            <input
              id="vacancy-salary"
              :value="form.salary"
              class="input"
              type="text"
              inputmode="numeric"
              placeholder="180 000"
              autocomplete="off"
              @input="onSalaryInput"
            />
            <span class="input-with-suffix__suffix">₽</span>
          </div>
          <div class="field__hint">Одно значение в рублях, необязательно</div>
        </div>

        <div class="field">
          <label class="field__label" for="vacancy-format">Формат работы</label>
          <select id="vacancy-format" v-model="form.work_format" class="select">
            <option value="">Не выбран</option>
            <option v-for="item in WORK_FORMATS" :key="item.value" :value="item.value">
              {{ item.label }}
            </option>
          </select>
        </div>
      </div>

      <div class="field">
        <label class="field__label" for="vacancy-url">Ссылка на вакансию</label>
        <input
          id="vacancy-url"
          v-model="form.url"
          class="input"
          :class="{ 'is-invalid': errors.url }"
          type="url"
          placeholder="https://hh.ru/vacancy/..."
          maxlength="1000"
          autocomplete="off"
          @input="clearError('url')"
        />
        <div v-if="errors.url" class="field__error">{{ errors.url }}</div>
      </div>

      <div v-if="!isEdit" class="contact-inline">
        <div class="form-section-title">
          Контакт HR <span class="muted">· необязательно</span>
        </div>
        <div class="form-row form-row--3">
          <div class="field">
            <label class="field__label" for="vacancy-contact-name">Имя рекрутера</label>
            <input
              id="vacancy-contact-name"
              v-model="contact.name"
              class="input"
              :class="{ 'is-invalid': errors.contact_name }"
              type="text"
              placeholder="Анна Смирнова"
              maxlength="150"
              autocomplete="off"
              @input="clearError('contact_name')"
            />
            <div v-if="errors.contact_name" class="field__error">{{ errors.contact_name }}</div>
          </div>
          <div class="field">
            <label class="field__label" for="vacancy-contact-type">Канал</label>
            <select id="vacancy-contact-type" v-model="contact.contact_type" class="select">
              <option value="telegram">Telegram</option>
              <option value="email">Email</option>
              <option value="phone">Телефон</option>
              <option value="other">Другое</option>
            </select>
          </div>
          <div class="field">
            <label class="field__label" for="vacancy-contact-value">Контакт</label>
            <input
              id="vacancy-contact-value"
              v-model="contact.contact_value"
              class="input"
              :class="{ 'is-invalid': errors.contact_value }"
              type="text"
              placeholder="@anna_hr"
              maxlength="300"
              autocomplete="off"
              @input="clearError('contact_value')"
            />
            <div v-if="errors.contact_value" class="field__error">{{ errors.contact_value }}</div>
          </div>
        </div>
      </div>

      <div class="field">
        <label class="field__label" for="vacancy-due">Следующее событие</label>
        <input
          id="vacancy-due"
          v-model="form.due_at"
          class="input"
          type="datetime-local"
        />
        <div class="field__hint">
          Необязательно: собеседование, срок тестового задания или другой дедлайн. За 24 часа и в
          момент события придёт уведомление.
        </div>
      </div>

      <div class="field">
        <label class="field__label" for="vacancy-description">Описание вакансии</label>
        <textarea
          id="vacancy-description"
          v-model="form.description"
          class="textarea"
          rows="4"
          placeholder="Проектировать сценарии поиска, проверять гипотезы и работать вместе с продуктовой командой."
          maxlength="5000"
        ></textarea>
      </div>

      <div class="applied-box">
        <label class="checkbox-row">
          <input v-model="form.applied" type="checkbox" @change="onAppliedToggle" />
          <span>Отклик отправлен</span>
        </label>
        <div v-if="form.applied" class="applied-box__date">
          <label class="field__label" for="vacancy-applied-at">Дата и время отклика</label>
          <input
            id="vacancy-applied-at"
            v-model="form.applied_at"
            class="input"
            type="datetime-local"
          />
        </div>
        <p v-else class="form-note">
          Отклик ещё не отправлен. При перемещении в колонку «Отклик отправлен» дата
          зафиксируется автоматически.
        </p>
      </div>

      <div v-if="serverError" class="form-error-box" role="alert">
        <strong>Не удалось сохранить вакансию</strong>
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
            Удалить вакансию
          </button>
        </div>
        <div class="form-foot__right">
          <button type="button" class="btn btn-secondary" :disabled="saving" @click="requestClose">
            Отмена
          </button>
          <button type="submit" class="btn btn-primary" :form="formId" :disabled="saving">
            <Loader2 v-if="saving" :size="16" class="spin" aria-hidden="true" />
            <span v-if="saving">Сохраняем…</span>
            <span v-else>{{ isEdit ? 'Сохранить' : 'Добавить вакансию' }}</span>
          </button>
        </div>
      </div>
    </template>
  </BaseModal>

  <ConfirmDialog
    :open="confirmOpen"
    title="Удалить вакансию?"
    :item-name="card ? `${card.company_name} · ${card.title}` : ''"
    message="Вакансия будет удалена. Задачи, контакты и заметки останутся в общих списках без привязки к ней. Отменить это действие нельзя."
    confirm-label="Удалить"
    cancel-label="Оставить вакансию"
    :loading="deleting"
    @cancel="confirmOpen = false"
    @confirm="confirmDelete"
  />
</template>

<style scoped>
.contact-inline {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-top: 2px;
}
.applied-box {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-subtle);
}
.applied-box__date {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-width: 260px;
}
.applied-box .input {
  background: #ffffff;
}
</style>
