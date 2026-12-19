<script setup>
import { onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { ArrowLeft, Loader2 } from 'lucide-vue-next'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { getApiError } from '@/api/http'
import { deleteCard, listCards, restoreCard } from '@/api/cards'
import { useUiStore } from '@/stores/ui'
import { formatDate } from '@/utils/date'
import { formatSalary } from '@/utils/format'

const ui = useUiStore()

const cards = ref([])
const loading = ref(true)
const loadError = ref('')
const restoringId = ref(null)
const confirm = reactive({ open: false, card: null, loading: false })

async function loadArchive(silent = false) {
  if (!silent) loading.value = true
  loadError.value = ''
  try {
    cards.value = await listCards({ archived: true })
  } catch (error) {
    loadError.value = getApiError(error).message
    if (!silent) ui.error(loadError.value)
  } finally {
    loading.value = false
  }
}

async function onRestore(card) {
  if (restoringId.value) return
  restoringId.value = card.id
  try {
    await restoreCard(card.id)
    ui.success('Вакансия возвращена на доску')
    await loadArchive(true)
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    restoringId.value = null
  }
}

function askDelete(card) {
  confirm.card = card
  confirm.open = true
}

async function confirmDelete() {
  if (!confirm.card || confirm.loading) return
  confirm.loading = true
  try {
    await deleteCard(confirm.card.id)
    ui.success('Вакансия удалена')
    confirm.open = false
    confirm.card = null
    await loadArchive(true)
  } catch (error) {
    ui.error(getApiError(error).message)
  } finally {
    confirm.loading = false
  }
}

function metaLine(card) {
  const parts = []
  const salary = formatSalary(card.salary)
  if (salary) parts.push(salary)
  const contact = card.contacts?.[0]
  if (contact) parts.push(`HR · ${contact.contact_value}`)
  return parts.join('  ·  ')
}

onMounted(() => loadArchive())
</script>

<template>
  <div class="archive-page">
    <div class="page-head">
      <div class="page-head__text">
        <h1 class="page-title">Архив вакансий</h1>
        <p class="page-subtitle">
          Вакансии, которые вы убрали с доски. Архив не считается отказом работодателя.
        </p>
      </div>
    </div>

    <RouterLink to="/vacancies" class="back-link">
      <ArrowLeft :size="16" aria-hidden="true" />
      На доску вакансий
    </RouterLink>

    <div v-if="loading" class="loading-panel">
      <Loader2 :size="20" class="spin" aria-hidden="true" />
      <span>Загружаем архив…</span>
    </div>

    <div v-else-if="loadError" class="surface empty-state">
      <div class="empty-state__title">Не удалось загрузить архив</div>
      <p class="empty-state__text">{{ loadError }}</p>
      <button type="button" class="btn btn-secondary btn-sm" @click="loadArchive()">Повторить</button>
    </div>

    <div v-else-if="!cards.length" class="surface empty-state">
      <div class="empty-state__title">В архиве пока пусто</div>
      <p class="empty-state__text">
        Сюда попадают вакансии, которые вы убрали с активной доски. Их можно восстановить на
        прежнем этапе или удалить окончательно.
      </p>
      <RouterLink to="/vacancies" class="btn btn-secondary btn-sm">Перейти к вакансиям</RouterLink>
    </div>

    <template v-else>
      <div class="archive-list">
        <article v-for="card in cards" :key="card.id" class="archive-card surface">
          <div class="archive-card__main">
            <div class="archive-card__company">{{ card.company_name }}</div>
            <h2 class="archive-card__title">{{ card.title }}</h2>
            <div v-if="metaLine(card)" class="archive-card__meta">{{ metaLine(card) }}</div>
            <div class="archive-card__applied">
              {{ card.applied_at ? `Отклик отправлен: ${formatDate(card.applied_at)}` : 'Отклик не отправлен' }}
            </div>
            <div class="archive-card__date">
              Архивировано {{ formatDate(card.archived_at || card.updated_at) }}
            </div>
          </div>

          <div class="archive-card__actions">
            <button
              type="button"
              class="btn btn-secondary btn-block"
              :disabled="restoringId === card.id"
              @click="onRestore(card)"
            >
              <Loader2 v-if="restoringId === card.id" :size="15" class="spin" aria-hidden="true" />
              Восстановить
            </button>
            <button type="button" class="btn btn-danger-soft btn-block" @click="askDelete(card)">
              Удалить вакансию
            </button>
          </div>
        </article>
      </div>

      <p class="archive-note">
        После восстановления вакансия вернётся на доску. Её предыдущий этап сохранится.
      </p>
    </template>

    <ConfirmDialog
      :open="confirm.open"
      title="Удалить вакансию?"
      :item-name="confirm.card ? `${confirm.card.company_name} · ${confirm.card.title}` : ''"
      message="Вакансия будет удалена окончательно. Задачи, контакты и заметки останутся в общих списках без привязки к ней. Отменить это действие нельзя."
      confirm-label="Удалить"
      cancel-label="Оставить вакансию"
      :loading="confirm.loading"
      @cancel="confirm.open = false"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.back-link {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 2px 0 24px;
  color: var(--blue);
  font-size: 13px;
  font-weight: 550;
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
.archive-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.archive-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 28px;
  padding: 20px 24px 20px 28px;
  border-radius: 12px;
}
.archive-card__main {
  min-width: 0;
}
.archive-card__company {
  font-size: 12px;
  color: var(--muted);
}
.archive-card__title {
  margin-top: 5px;
  font-size: 18px;
  line-height: 1.3;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.archive-card__meta {
  margin-top: 8px;
  font-size: 13px;
  color: var(--ink-soft);
}
.archive-card__applied {
  margin-top: 10px;
  font-size: 12.5px;
  color: var(--ink-soft);
}
.archive-card__date {
  margin-top: 6px;
  font-size: 12px;
  color: var(--muted);
}
.archive-card__actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: 184px;
  flex-shrink: 0;
}
.archive-note {
  margin-top: 26px;
  font-size: 13px;
  color: var(--muted);
}

@media (max-width: 640px) {
  .archive-card {
    flex-direction: column;
    align-items: stretch;
    gap: 18px;
    padding: 18px 16px;
  }
  .archive-card__actions {
    width: 100%;
  }
  .back-link {
    margin-bottom: 16px;
  }
}
</style>
