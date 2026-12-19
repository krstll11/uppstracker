<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { Loader2, Trash2 } from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { getApiError } from '@/api/http'
import { fetchAllCards, linkContactToCard } from '@/api/cards'
import { createContact, deleteContact, listContacts, updateContact } from '@/api/contacts'
import { useUiStore } from '@/stores/ui'
import { CONTACT_TYPES } from '@/utils/constants'
import { contactLine } from '@/utils/format'

const props = defineProps({
  open: { type: Boolean, default: false },
  contact: { type: Object, default: null },
  fixedCardId: { type: [Number, String], default: null },
  allowLinkExisting: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'saved', 'deleted'])

const ui = useUiStore()
const formId = 'contact-form'
const isEdit = computed(() => Boolean(props.contact?.id))
const hasFixedCard = computed(
  () => props.fixedCardId !== null && props.fixedCardId !== undefined && props.fixedCardId !== '',
)

const form = reactive({
  name: '',
  company: '',
  position: '',
  contact_type: 'telegram',
  contact_value: '',
  card_id: null,
})
const errors = ref({})
const serverError = ref('')
const saving = ref(false)
const confirmOpen = ref(false)
const deleting = ref(false)
const nameInput = ref(null)

const existingContacts = ref([])
const existingChoice = ref('new')
const cards = ref([])
const loadingOptions = ref(false)

const isLinkMode = computed(
  () => !isEdit.value && props.allowLinkExisting && existingChoice.value !== 'new',
)
const selectedExisting = computed(() =>
  existingContacts.value.find((item) => String(item.id) === String(existingChoice.value)),
)
const title = computed(() => (isEdit.value ? 'Редактировать контакт' : 'Новый контакт'))
const subtitle = computed(() => {
  if (isEdit.value) return 'Изменения отобразятся в общем списке и в карточке вакансии.'
  if (hasFixedCard.value) return 'Контакт появится в общем списке контактов и в карточке вакансии.'
  return 'Контакт можно сразу привязать к вакансии или сохранить отдельно.'
})

async function loadOptions() {
  loadingOptions.value = true
  try {
    const tasks = []
    if (props.allowLinkExisting && !isEdit.value) {
      tasks.push(
        listContacts().then((data) => {
          existingContacts.value = [...data].sort((a, b) => a.name.localeCompare(b.name, 'ru'))
        }),
      )
    }
    if (!hasFixedCard.value) {
      tasks.push(
        fetchAllCards().then((data) => {
          cards.value = data
        }),
      )
    }
    await Promise.all(tasks)
  } catch {
    // Справочники необязательны для сохранения контакта — ошибку покажет основная форма
  } finally {
    loadingOptions.value = false
  }
}

function resetForm() {
  const contact = props.contact
  errors.value = {}
  serverError.value = ''
  confirmOpen.value = false
  existingChoice.value = 'new'
  existingContacts.value = []
  cards.value = []
  if (contact?.id) {
    form.name = contact.name || ''
    form.company = contact.company || ''
    form.position = contact.position || ''
    form.contact_type = contact.contact_type || 'telegram'
    form.contact_value = contact.contact_value || ''
    form.card_id = contact.cards?.[0]?.id ?? null
  } else {
    form.name = ''
    form.company = ''
    form.position = ''
    form.contact_type = 'telegram'
    form.contact_value = ''
    form.card_id = hasFixedCard.value ? Number(props.fixedCardId) : null
  }
  if (props.open) {
    loadOptions()
    if (!contact?.id) nextTick(() => nameInput.value?.focus())
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) resetForm()
  },
  { immediate: true },
)

watch(existingChoice, () => {
  serverError.value = ''
  errors.value = {}
})

function clearError(field) {
  if (errors.value[field]) errors.value = { ...errors.value, [field]: '' }
  if (serverError.value) serverError.value = ''
}

function validate() {
  const next = {}
  if (!form.name.trim()) next.name = 'Укажите имя контакта'
  if (!form.contact_value.trim()) next.contact_value = 'Укажите контактные данные'
  errors.value = next
  return Object.keys(next).length === 0
}

async function submit() {
  serverError.value = ''
  if (isLinkMode.value) {
    if (!selectedExisting.value) {
      existingChoice.value = 'new'
      return
    }
    saving.value = true
    try {
      await linkContactToCard(Number(props.fixedCardId), selectedExisting.value.id)
      ui.success('Контакт привязан к вакансии')
      emit('saved')
      emit('close')
    } catch (error) {
      serverError.value = getApiError(error).message
    } finally {
      saving.value = false
    }
    return
  }

  if (!validate()) {
    serverError.value = 'Проверьте выделенные поля и попробуйте снова.'
    return
  }

  saving.value = true
  try {
    const basePayload = {
      name: form.name.trim(),
      company: form.company.trim() || null,
      position: form.position.trim() || null,
      contact_type: form.contact_type,
      contact_value: form.contact_value.trim(),
    }
    if (isEdit.value) {
      const payload = { ...basePayload }
      if (!hasFixedCard.value) {
        payload.card_id = form.card_id ? Number(form.card_id) : null
      }
      const updated = await updateContact(props.contact.id, payload)
      ui.success('Контакт сохранён')
      emit('saved', updated)
    } else {
      const payload = {
        ...basePayload,
        card_id: hasFixedCard.value
          ? Number(props.fixedCardId)
          : form.card_id
            ? Number(form.card_id)
            : null,
      }
      const created = await createContact(payload)
      ui.success('Контакт добавлен')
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
  if (!props.contact?.id || deleting.value) return
  deleting.value = true
  try {
    await deleteContact(props.contact.id)
    ui.success('Контакт удалён')
    confirmOpen.value = false
    emit('deleted', props.contact.id)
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
      <div v-if="allowLinkExisting && !isEdit" class="link-existing">
        <label class="field__label" for="contact-existing">Добавить к вакансии</label>
        <select id="contact-existing" v-model="existingChoice" class="select" :disabled="saving || loadingOptions">
          <option value="new">— Новый контакт —</option>
          <option v-for="item in existingContacts" :key="item.id" :value="String(item.id)">
            {{ item.name }}{{ item.company ? ` · ${item.company}` : '' }}
          </option>
        </select>
        <div class="field__hint">
          Выберите существующий контакт, чтобы привязать его к этой вакансии, или создайте новый.
        </div>
      </div>

      <div v-if="isLinkMode" class="link-preview">
        <template v-if="selectedExisting">
          <div class="link-preview__name">{{ selectedExisting.name }}</div>
          <div v-if="selectedExisting.company || selectedExisting.position" class="link-preview__meta">
            {{ [selectedExisting.company, selectedExisting.position].filter(Boolean).join(' · ') }}
          </div>
          <div class="link-preview__contact">{{ contactLine(selectedExisting) }}</div>
          <p class="form-note">
            Контакт уже есть в общем списке — мы просто привяжем его к этой вакансии.
          </p>
        </template>
      </div>

      <template v-else>
        <div class="field">
          <label class="field__label" for="contact-name">
            Имя <span class="req">*</span>
          </label>
          <input
            id="contact-name"
            ref="nameInput"
            v-model="form.name"
            class="input"
            :class="{ 'is-invalid': errors.name }"
            type="text"
            placeholder="Анна Смирнова"
            maxlength="150"
            autocomplete="off"
            @input="clearError('name')"
          />
          <div v-if="errors.name" class="field__error">{{ errors.name }}</div>
        </div>

        <div class="form-row form-row--2">
          <div class="field">
            <label class="field__label" for="contact-company">Компания</label>
            <input
              id="contact-company"
              v-model="form.company"
              class="input"
              type="text"
              placeholder="Яндекс"
              maxlength="200"
              autocomplete="off"
            />
          </div>
          <div class="field">
            <label class="field__label" for="contact-position">Должность</label>
            <input
              id="contact-position"
              v-model="form.position"
              class="input"
              type="text"
              placeholder="HR"
              maxlength="200"
              autocomplete="off"
            />
          </div>
        </div>

        <div class="form-row form-row--2">
          <div class="field">
            <label class="field__label" for="contact-type">Канал связи</label>
            <select id="contact-type" v-model="form.contact_type" class="select">
              <option v-for="item in CONTACT_TYPES" :key="item.value" :value="item.value">
                {{ item.label }}
              </option>
            </select>
          </div>
          <div class="field">
            <label class="field__label" for="contact-value">
              Контакт <span class="req">*</span>
            </label>
            <input
              id="contact-value"
              v-model="form.contact_value"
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

        <div v-if="!hasFixedCard" class="field">
          <label class="field__label" for="contact-card">Вакансия · необязательно</label>
          <select
            id="contact-card"
            v-model="form.card_id"
            class="select"
            :disabled="loadingOptions"
          >
            <option :value="null">Без привязки к вакансии</option>
            <option v-for="card in cards" :key="card.id" :value="card.id">
              {{ card.company_name }} · {{ card.title }}{{ card.is_archived ? ' (в архиве)' : '' }}
            </option>
          </select>
          <button
            v-if="isEdit && form.card_id"
            type="button"
            class="btn-link contact-unlink"
            @click="form.card_id = null"
          >
            Отвязать от вакансии
          </button>
        </div>

        <p class="form-note">
          <template v-if="isEdit">
            Изменения отобразятся в общем списке и в карточке вакансии.
          </template>
          <template v-else>
            Контакт появится в общем списке контактов, даже если вакансия не выбрана.
          </template>
        </p>
      </template>

      <div v-if="serverError" class="form-error-box" role="alert">
        <strong>Не удалось сохранить контакт</strong>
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
            Удалить контакт
          </button>
        </div>
        <div class="form-foot__right">
          <button type="button" class="btn btn-secondary" :disabled="saving" @click="requestClose">
            Отмена
          </button>
          <button type="submit" class="btn btn-primary" :form="formId" :disabled="saving">
            <Loader2 v-if="saving" :size="16" class="spin" aria-hidden="true" />
            <span v-if="saving">Сохраняем…</span>
            <span v-else-if="isLinkMode">Привязать контакт</span>
            <span v-else>{{ isEdit ? 'Сохранить' : 'Добавить контакт' }}</span>
          </button>
        </div>
      </div>
    </template>
  </BaseModal>

  <ConfirmDialog
    :open="confirmOpen"
    title="Удалить контакт?"
    :item-name="contact?.name || ''"
    message="Контакт будет удалён из общего списка и связанных вакансий. Сами вакансии сохранятся. Это действие нельзя отменить."
    confirm-label="Удалить"
    cancel-label="Отмена"
    :loading="deleting"
    @cancel="confirmOpen = false"
    @confirm="confirmDelete"
  />
</template>

<style scoped>
.link-existing {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-subtle);
}
.link-existing .select {
  background-color: #ffffff;
}
.link-preview {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 18px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-subtle);
}
.link-preview__name {
  font-size: 16px;
  font-weight: 650;
}
.link-preview__meta {
  font-size: 13px;
  color: var(--muted);
}
.link-preview__contact {
  margin-top: 6px;
  font-size: 13px;
  color: var(--blue);
}
.link-preview .form-note {
  margin-top: 10px;
}
.contact-unlink {
  align-self: flex-start;
  margin-top: 2px;
}
</style>
