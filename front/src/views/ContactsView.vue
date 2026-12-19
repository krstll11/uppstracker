<script setup>
import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { Loader2, Plus, Search } from 'lucide-vue-next'
import ContactFormModal from '@/components/forms/ContactFormModal.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { getApiError } from '@/api/http'
import { deleteContact, listContacts } from '@/api/contacts'
import { useUiStore } from '@/stores/ui'
import { contactHref, contactTypeLabel, formatCount } from '@/utils/format'

const ui = useUiStore()

const contacts = ref([])
const search = ref('')
const linked = ref('all')
const loading = ref(true)
const loadError = ref('')
const modal = reactive({ open: false, contact: null })
const confirm = reactive({ open: false, contact: null, loading: false })

let searchTimer = null

const linkedOptions = [
  { value: 'all', label: 'Все контакты' },
  { value: 'linked', label: 'С вакансией' },
  { value: 'unlinked', label: 'Без привязки' },
]

async function loadContacts(silent = false) {
  if (!silent) loading.value = true
  loadError.value = ''
  try {
    contacts.value = await listContacts({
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
  searchTimer = window.setTimeout(() => loadContacts(true), 260)
}

function resetFilters() {
  search.value = ''
  linked.value = 'all'
  loadContacts(true)
}

function openCreate() {
  modal.contact = null
  modal.open = true
}

function openEdit(contact) {
  modal.contact = contact
  modal.open = true
}

async function onSaved() {
  await loadContacts(true)
}

async function onDeleted() {
  await loadContacts(true)
}

function askDelete(contact) {
  confirm.contact = contact
  confirm.open = true
}

async function confirmDelete() {
  if (!confirm.contact || confirm.loading) return
  confirm.loading = true
  try {
    await deleteContact(confirm.contact.id)
    ui.success('Контакт удалён')
    confirm.open = false
    confirm.contact = null
    await loadContacts(true)
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    confirm.loading = false
  }
}

function cardsLabel(contact) {
  const cards = contact.cards || []
  if (!cards.length) return 'Без привязки к вакансии'
  const first = `${cards[0].company_name} · ${cards[0].title}`
  return cards.length > 1 ? `${first} +${cards.length - 1}` : first
}

function cardsTitle(contact) {
  const cards = contact.cards || []
  if (!cards.length) return 'Без привязки к вакансии'
  return cards.map((card) => `${card.company_name} · ${card.title}`).join('\n')
}

watch(linked, () => loadContacts(true))

onMounted(() => loadContacts())

onBeforeUnmount(() => {
  if (searchTimer) window.clearTimeout(searchTimer)
})
</script>

<template>
  <div class="contacts-page">
    <div class="page-head">
      <div class="page-head__text">
        <h1 class="page-title">Контакты</h1>
        <p class="page-subtitle">Храните полезные контакты независимо от вакансий.</p>
      </div>
      <div class="page-head__actions">
        <button type="button" class="btn btn-primary" @click="openCreate">
          <Plus :size="16" aria-hidden="true" />
          Добавить контакт
        </button>
      </div>
    </div>

    <div class="toolbar contacts-toolbar">
      <div class="search-box">
        <Search :size="16" class="search-box__icon" aria-hidden="true" />
        <input
          v-model="search"
          class="input"
          type="search"
          placeholder="Поиск по имени или компании"
          aria-label="Поиск контактов"
          @input="onSearchInput"
        />
      </div>

      <select v-model="linked" class="select filter-select contacts-linked" aria-label="Привязка к вакансии">
        <option v-for="option in linkedOptions" :key="option.value" :value="option.value">
          {{ option.label }}
        </option>
      </select>

      <span class="toolbar__count">
        {{ formatCount(contacts.length, ['контакт', 'контакта', 'контактов']) }}
      </span>
    </div>

    <div v-if="loading" class="loading-panel">
      <Loader2 :size="20" class="spin" aria-hidden="true" />
      <span>Загружаем контакты…</span>
    </div>

    <div v-else-if="loadError" class="surface empty-state">
      <div class="empty-state__title">Не удалось загрузить контакты</div>
      <p class="empty-state__text">{{ loadError }}</p>
      <button type="button" class="btn btn-secondary btn-sm" @click="loadContacts()">Повторить</button>
    </div>

    <div v-else-if="!contacts.length" class="surface empty-state">
      <template v-if="!search.trim() && linked === 'all'">
        <div class="empty-state__title">Контактов пока нет</div>
        <p class="empty-state__text">
          Сохраните рекрутера, найм-менеджера или карьерного консультанта — контакт можно привязать
          к вакансии или оставить отдельно.
        </p>
        <button type="button" class="btn btn-secondary btn-sm" @click="openCreate">
          Добавить контакт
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

    <div v-else class="contacts-list">
      <article v-for="contact in contacts" :key="contact.id" class="contact-card surface">
        <div class="contact-card__main">
          <h2 class="contact-card__name">{{ contact.name }}</h2>
          <div v-if="contact.company || contact.position" class="contact-card__meta">
            {{ [contact.company, contact.position].filter(Boolean).join(' · ') }}
          </div>
          <a
            v-if="contactHref(contact.contact_type, contact.contact_value)"
            class="contact-card__channel"
            :href="contactHref(contact.contact_type, contact.contact_value)"
            :target="contact.contact_type === 'telegram' ? '_blank' : undefined"
            :rel="contact.contact_type === 'telegram' ? 'noopener noreferrer' : undefined"
          >
            {{ contactTypeLabel(contact.contact_type) }} · {{ contact.contact_value }}
          </a>
          <span v-else class="contact-card__channel contact-card__channel--plain">
            {{ contactTypeLabel(contact.contact_type) }} · {{ contact.contact_value }}
          </span>
        </div>

        <div class="contact-card__vacancy">
          <div class="contact-card__label">Вакансия</div>
          <div
            class="contact-card__value"
            :class="{ 'is-muted': !(contact.cards || []).length }"
            :title="cardsTitle(contact)"
          >
            {{ cardsLabel(contact) }}
          </div>
        </div>

        <div class="contact-card__actions">
          <button type="button" class="btn-link" @click="openEdit(contact)">Изменить</button>
          <button type="button" class="btn-link btn-link--danger" @click="askDelete(contact)">
            Удалить
          </button>
        </div>
      </article>
    </div>

    <ContactFormModal
      :open="modal.open"
      :contact="modal.contact"
      @close="modal.open = false"
      @saved="onSaved"
      @deleted="onDeleted"
    />

    <ConfirmDialog
      :open="confirm.open"
      title="Удалить контакт?"
      :item-name="confirm.contact?.name || ''"
      message="Контакт будет удалён из общего списка и связанных вакансий. Сами вакансии сохранятся. Это действие нельзя отменить."
      confirm-label="Удалить"
      cancel-label="Отмена"
      :loading="confirm.loading"
      @cancel="confirm.open = false"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.contacts-toolbar {
  margin-bottom: 22px;
}
.contacts-linked {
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
.contacts-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.contact-card {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr) auto;
  gap: 24px;
  align-items: start;
  padding: 22px 26px 20px;
  border-radius: 12px;
}
.contact-card__main {
  min-width: 0;
}
.contact-card__name {
  font-size: 18px;
  line-height: 1.3;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.contact-card__meta {
  margin-top: 7px;
  font-size: 13px;
  color: var(--ink-soft);
  overflow-wrap: anywhere;
}
.contact-card__channel {
  display: inline-block;
  margin-top: 13px;
  color: var(--blue);
  font-size: 13px;
  font-weight: 500;
  overflow-wrap: anywhere;
}
.contact-card__channel--plain {
  color: var(--ink-soft);
}
.contact-card__vacancy {
  min-width: 0;
  padding-top: 21px;
}
.contact-card__label {
  font-size: 11.5px;
  color: var(--muted);
}
.contact-card__value {
  margin-top: 8px;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.contact-card__value.is-muted {
  font-weight: 400;
  color: var(--muted);
}
.contact-card__actions {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 16px;
  padding-top: 2px;
  min-width: 82px;
}
.contact-card__actions .btn-link {
  font-size: 13px;
  font-weight: 550;
}

@media (max-width: 900px) {
  .contact-card {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 14px 20px;
  }
  .contact-card__main {
    grid-column: 1;
  }
  .contact-card__vacancy {
    grid-column: 1;
    padding-top: 0;
  }
  .contact-card__actions {
    grid-column: 2;
    grid-row: 1 / span 2;
  }
}

@media (max-width: 640px) {
  .contact-card {
    padding: 18px 16px;
  }
  .contact-card__name {
    font-size: 16.5px;
  }
  .contacts-toolbar {
    margin-bottom: 16px;
  }
}
</style>
