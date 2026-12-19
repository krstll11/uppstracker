<script setup>
import { computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Bell, Check, CheckCheck, Loader2, X } from 'lucide-vue-next'
import { getApiError } from '@/api/http'
import { useNotificationsStore } from '@/stores/notifications'
import { useUiStore } from '@/stores/ui'
import { formatDateShort, formatMoment } from '@/utils/date'

const props = defineProps({
  open: { type: Boolean, default: false },
})
const emit = defineEmits(['close'])

const router = useRouter()
const notifications = useNotificationsStore()
const ui = useUiStore()

const tabs = computed(() => [
  { key: 'unread', label: `Новые · ${notifications.counts.unread || 0}` },
  { key: 'read', label: 'Прочитанные' },
])

watch(
  () => props.open,
  async (isOpen) => {
    if (!isOpen) return
    try {
      await notifications.fetchList(notifications.activeStatus || 'unread')
    } catch (error) {
      ui.error(getApiError(error).message)
    }
  },
)

async function selectTab(status) {
  if (notifications.activeStatus === status) return
  try {
    await notifications.setActiveStatus(status)
  } catch (error) {
    ui.error(getApiError(error).message)
  }
}

async function onItemClick(item) {
  try {
    if (!item.is_read) {
      await notifications.markRead(item.id)
    }
  } catch (error) {
    ui.error(getApiError(error).message)
    return
  }
  emit('close')
  if (item.kind === 'task') {
    await router.push({ path: '/tasks', query: { open: String(item.target_id) } })
  } else {
    await router.push({ path: '/vacancies', query: { card: String(item.target_id) } })
  }
}

async function markAll() {
  try {
    await notifications.markAllRead()
    ui.success('Все уведомления отмечены как прочитанные')
  } catch (error) {
    ui.error(getApiError(error).message)
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="open" class="notif-layer" @mousedown.self="emit('close')">
        <section class="notif-panel" role="dialog" aria-label="Уведомления">
          <header class="notif-head">
            <h2 class="notif-title">Уведомления</h2>
            <button type="button" class="icon-btn" aria-label="Закрыть уведомления" @click="emit('close')">
              <X :size="20" />
            </button>
          </header>

          <div class="notif-tabs" role="tablist">
            <button
              v-for="tab in tabs"
              :key="tab.key"
              type="button"
              role="tab"
              class="notif-tab"
              :class="{ 'is-active': notifications.activeStatus === tab.key }"
              :aria-selected="notifications.activeStatus === tab.key"
              @click="selectTab(tab.key)"
            >
              {{ tab.label }}
            </button>
          </div>

          <div class="notif-body">
            <div v-if="notifications.loading" class="notif-loading">
              <Loader2 :size="18" class="spin" aria-hidden="true" />
              <span>Загружаем уведомления…</span>
            </div>

            <template v-else>
              <div v-if="notifications.activeStatus === 'read' && notifications.items.length" class="notif-readall">
                <button type="button" class="btn-link" @click="markAll">
                  <CheckCheck :size="15" aria-hidden="true" />
                  Отметить все прочитанными
                </button>
              </div>

              <div v-if="!notifications.items.length" class="notif-empty">
                <Bell :size="22" aria-hidden="true" />
                <p>Пока нет уведомлений</p>
                <span>
                  Здесь появятся напоминания о сроках задач и событиях по вакансиям — за 24 часа
                  и в момент наступления срока.
                </span>
              </div>

              <div v-else-if="notifications.activeStatus === 'unread'" class="notif-list">
                <button
                  v-for="item in notifications.items"
                  :key="item.id"
                  type="button"
                  class="notif-item notif-item--unread"
                  :class="item.stage === 'due' ? 'tone-red' : 'tone-orange'"
                  @click="onItemClick(item)"
                >
                  <span class="notif-item__time">{{ formatMoment(item.due_at || item.remind_at) }}</span>
                  <span class="notif-item__title">{{ item.title }}</span>
                  <span class="notif-item__context">{{ item.context }}</span>
                  <span class="notif-item__hint">{{ item.message }}</span>
                </button>
              </div>

              <div v-else class="notif-list notif-list--read">
                <button
                  v-for="item in notifications.items"
                  :key="item.id"
                  type="button"
                  class="notif-item notif-item--read"
                  @click="onItemClick(item)"
                >
                  <span class="notif-item__row">
                    <Check :size="16" class="notif-check" aria-hidden="true" />
                    <span class="notif-item__title">{{ item.title }}</span>
                  </span>
                  <span class="notif-item__read-meta">
                    {{ formatDateShort(item.remind_at) }} · {{ item.context }} · {{ item.message }}
                  </span>
                </button>
              </div>
            </template>
          </div>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.notif-layer {
  position: fixed;
  inset: 0;
  z-index: 85;
}
.notif-panel {
  position: fixed;
  top: 64px;
  right: 24px;
  display: flex;
  flex-direction: column;
  width: min(440px, calc(100vw - 32px));
  max-height: calc(100vh - 84px);
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #ffffff;
  box-shadow: var(--shadow-pop);
  animation: modalIn 0.16s ease both;
  overflow: hidden;
}
.notif-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 22px 4px;
}
.notif-title {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.015em;
}
.notif-tabs {
  display: flex;
  gap: 26px;
  padding: 8px 22px 0;
  border-bottom: 1px solid var(--line);
}
.notif-tab {
  position: relative;
  padding: 8px 0 11px;
  border: 0;
  background: none;
  color: var(--muted);
  font-size: 13px;
  font-weight: 550;
  white-space: nowrap;
}
.notif-tab:hover {
  color: var(--ink);
}
.notif-tab.is-active {
  color: var(--ink);
}
.notif-tab.is-active::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2px;
  border-radius: 2px;
  background: var(--ink);
}
.notif-body {
  padding: 14px 16px 16px;
  overflow-y: auto;
}
.notif-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 36px 0;
  color: var(--muted);
  font-size: 13px;
}
.notif-readall {
  display: flex;
  justify-content: flex-end;
  padding: 0 4px 8px;
}
.notif-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 36px 24px 40px;
  text-align: center;
  color: var(--muted);
}
.notif-empty p {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}
.notif-empty span {
  font-size: 12.5px;
  line-height: 1.5;
}
.notif-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.notif-list--read {
  gap: 0;
}
.notif-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  width: 100%;
  border: 0;
  text-align: left;
  transition:
    transform 0.12s ease,
    box-shadow 0.12s ease,
    background-color 0.15s ease;
}
.notif-item--unread {
  padding: 13px 16px 14px;
  border-radius: 10px;
  background: var(--tone-bg);
  color: var(--ink);
}
.notif-item--unread:hover {
  box-shadow: 0 2px 10px rgba(24, 24, 24, 0.07);
  transform: translateY(-1px);
}
.notif-item__time {
  font-size: 12px;
  font-weight: 500;
  color: var(--tone-text);
}
.notif-item__title {
  margin-top: 2px;
  font-size: 14px;
  font-weight: 650;
  line-height: 1.3;
  color: var(--ink);
}
.notif-item__context {
  font-size: 12.5px;
  color: var(--muted);
}
.notif-item__hint {
  margin-top: 3px;
  font-size: 12px;
  color: var(--tone-text);
}
.notif-item--read {
  gap: 4px;
  padding: 11px 6px;
  border-radius: 8px;
  background: transparent;
}
.notif-item--read + .notif-item--read {
  border-top: 1px solid #f2f0ec;
}
.notif-item--read:hover {
  background: var(--bg-subtle);
}
.notif-item__row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}
.notif-check {
  margin-top: 2px;
  color: var(--ink-soft);
}
.notif-item__read-meta {
  padding-left: 24px;
  font-size: 12px;
  line-height: 1.4;
  color: var(--muted);
}
@media (max-width: 640px) {
  .notif-panel {
    top: 58px;
    right: 10px;
    left: 10px;
    width: auto;
    max-height: calc(100vh - 70px);
  }
}
</style>
