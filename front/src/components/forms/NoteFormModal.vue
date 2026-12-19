<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { Loader2, Trash2 } from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { getApiError } from '@/api/http'
import { fetchAllCards } from '@/api/cards'
import { createNote, deleteNote, updateNote } from '@/api/notes'
import { useUiStore } from '@/stores/ui'

const props = defineProps({
  open: { type: Boolean, default: false },
  note: { type: Object, default: null },
  fixedCardId: { type: [Number, String], default: null },
})
const emit = defineEmits(['close', 'saved', 'deleted'])

const ui = useUiStore()
const formId = 'note-form'
const isEdit = computed(() => Boolean(props.note?.id))
const hasFixedCard = computed(
  () => props.fixedCardId !== null && props.fixedCardId !== undefined && props.fixedCardId !== '',
)

const form = reactive({
  title: '',
  description: '',
  card_id: null,
})
const cards = ref([])
const loadingCards = ref(false)
const errors = ref({})
const serverError = ref('')
const saving = ref(false)
const confirmOpen = ref(false)
const deleting = ref(false)
const titleInput = ref(null)

const title = computed(() => (isEdit.value ? 'Редактировать заметку' : 'Новая заметка'))
const subtitle = computed(() =>
  isEdit.value
    ? 'Изменения сразу отразятся в списке заметок и в карточке вакансии.'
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
  const note = props.note
  errors.value = {}
  serverError.value = ''
  confirmOpen.value = false
  if (note?.id) {
    form.title = note.title || ''
    form.description = note.description || ''
    form.card_id = note.card_id ?? (hasFixedCard.value ? Number(props.fixedCardId) : null)
  } else {
    form.title = ''
    form.description = ''
    form.card_id = hasFixedCard.value ? Number(props.fixedCardId) : null
  }
  if (props.open) {
    if (!hasFixedCard.value) loadCards()
    if (!note?.id) nextTick(() => titleInput.value?.focus())
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) resetForm()
  },
  { immediate: true },
)

function clearError(field) {
  if (errors.value[field]) errors.value = { ...errors.value, [field]: '' }
  if (serverError.value) serverError.value = ''
}

function validate() {
  const next = {}
  if (!form.title.trim()) next.title = 'Укажите заголовок заметки'
  if (!form.description.trim()) next.description = 'Введите текст заметки'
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
    const basePayload = {
      title: form.title.trim(),
      description: form.description.trim(),
    }
    if (isEdit.value) {
      const payload = { ...basePayload }
      if (!hasFixedCard.value) {
        payload.card_id = form.card_id ? Number(form.card_id) : null
      }
      const updated = await updateNote(props.note.id, payload)
      ui.success('Заметка сохранена')
      emit('saved', updated)
    } else {
      const created = await createNote({
        ...basePayload,
        card_id: form.card_id ? Number(form.card_id) : null,
      })
      ui.success('Заметка создана')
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
  if (!props.note?.id || deleting.value) return
  deleting.value = true
  try {
    await deleteNote(props.note.id)
    ui.success('Заметка удалена')
    confirmOpen.value = false
    emit('deleted', props.note.id)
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
        <label class="field__label" for="note-title">
          Заголовок <span class="req">*</span>
        </label>
        <input
          id="note-title"
          ref="titleInput"
          v-model="form.title"
          class="input"
          :class="{ 'is-invalid': errors.title }"
          type="text"
          placeholder="Подготовка к интервью"
          maxlength="200"
          autocomplete="off"
          @input="clearError('title')"
        />
        <div v-if="errors.title" class="field__error">{{ errors.title }}</div>
      </div>

      <div class="field">
        <label class="field__label" for="note-description">
          Текст заметки <span class="req">*</span>
        </label>
        <textarea
          id="note-description"
          v-model="form.description"
          class="textarea"
          :class="{ 'is-invalid': errors.description }"
          rows="8"
          placeholder="Подготовить рассказ о двух проектах: задача, моя роль, решение и результат."
          maxlength="10000"
          @input="clearError('description')"
        ></textarea>
        <div v-if="errors.description" class="field__error">{{ errors.description }}</div>
      </div>

      <div v-if="!hasFixedCard" class="field">
        <label class="field__label" for="note-card">Вакансия · необязательно</label>
        <select id="note-card" v-model="form.card_id" class="select" :disabled="loadingCards">
          <option :value="null">Без привязки к вакансии</option>
          <option v-for="card in cards" :key="card.id" :value="card.id">
            {{ card.company_name }} · {{ card.title }}{{ card.is_archived ? ' (в архиве)' : '' }}
          </option>
        </select>
        <button
          v-if="isEdit && form.card_id"
          type="button"
          class="btn-link note-unlink"
          @click="form.card_id = null"
        >
          Отвязать от вакансии
        </button>
      </div>

      <p class="form-note">Заметка появится в общем списке заметок.</p>

      <div v-if="serverError" class="form-error-box" role="alert">
        <strong>Не удалось сохранить заметку</strong>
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
            Удалить заметку
          </button>
        </div>
        <div class="form-foot__right">
          <button type="button" class="btn btn-secondary" :disabled="saving" @click="requestClose">
            Отмена
          </button>
          <button type="submit" class="btn btn-primary" :form="formId" :disabled="saving">
            <Loader2 v-if="saving" :size="16" class="spin" aria-hidden="true" />
            <span v-if="saving">Сохраняем…</span>
            <span v-else>{{ isEdit ? 'Сохранить' : 'Создать заметку' }}</span>
          </button>
        </div>
      </div>
    </template>
  </BaseModal>

  <ConfirmDialog
    :open="confirmOpen"
    title="Удалить заметку?"
    :item-name="note?.title || ''"
    message="Заметка будет удалена из общего списка и карточки вакансии. Сама вакансия сохранится. Это действие нельзя отменить."
    confirm-label="Удалить"
    cancel-label="Отмена"
    :loading="deleting"
    @cancel="confirmOpen = false"
    @confirm="confirmDelete"
  />
</template>

<style scoped>
.note-unlink {
  align-self: flex-start;
  margin-top: 2px;
}
</style>
