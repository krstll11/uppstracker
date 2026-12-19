<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import {
  BarChart3,
  Bell,
  Briefcase,
  Contact,
  HelpCircle,
  ListChecks,
  LogOut,
  Menu,
  StickyNote,
  User,
} from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import NotificationsPopover from '@/components/NotificationsPopover.vue'
import { useAuthStore } from '@/stores/auth'
import { useNotificationsStore } from '@/stores/notifications'
import { useWorkspaceStore } from '@/stores/workspace'
import { formatMonthYear } from '@/utils/date'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const workspace = useWorkspaceStore()
const notifications = useNotificationsStore()

const sidebarOpen = ref(false)
const notificationsOpen = ref(false)
const helpOpen = ref(false)
let pollTimer = null

const navItems = [
  { label: 'Вакансии', to: '/vacancies', icon: Briefcase, names: ['vacancies', 'archive'] },
  { label: 'Аналитика', to: '/analytics', icon: BarChart3, names: ['analytics'] },
  { label: 'Задачи', to: '/tasks', icon: ListChecks, names: ['tasks'] },
  { label: 'Контакты', to: '/contacts', icon: Contact, names: ['contacts'] },
  { label: 'Заметки', to: '/notes', icon: StickyNote, names: ['notes'] },
]

const crumb = computed(() => route.meta.crumb || '')
const monthLabel = computed(() => formatMonthYear(new Date()))
const badgeCount = computed(() =>
  notifications.unreadCount > 99 ? '99+' : String(notifications.unreadCount),
)

function isNavActive(item) {
  return item.names.includes(route.name)
}

async function loadWorkspace() {
  try {
    await workspace.ensureLoaded()
  } catch {
    // Ошибку от API покажет соответствующая страница; сайдбар использует значение по умолчанию
  }
}

function toggleNotifications() {
  notificationsOpen.value = !notificationsOpen.value
}

async function onLogout() {
  sidebarOpen.value = false
  auth.logout()
  workspace.reset()
  notifications.reset()
  await router.push('/login')
}

watch(
  () => route.fullPath,
  () => {
    sidebarOpen.value = false
    notificationsOpen.value = false
  },
)

onMounted(async () => {
  await loadWorkspace()
  notifications.refreshCount()
  pollTimer = window.setInterval(() => {
    notifications.refreshCount()
  }, 60_000)
})

onBeforeUnmount(() => {
  if (pollTimer) window.clearInterval(pollTimer)
})
</script>

<template>
  <div class="app-shell">
    <div
      v-if="sidebarOpen"
      class="sidebar-overlay"
      aria-hidden="true"
      @click="sidebarOpen = false"
    ></div>

    <aside class="sidebar" :class="{ 'is-open': sidebarOpen }">
      <div class="sidebar__top">
        <RouterLink to="/vacancies" class="sidebar__brand" @click="sidebarOpen = false">
          JobFlow
        </RouterLink>
        <div class="sidebar__caption">Личное пространство</div>

        <nav class="sidebar__nav" aria-label="Основная навигация">
          <RouterLink
            v-for="item in navItems"
            :key="item.to"
            :to="item.to"
            class="nav-item"
            :class="{ 'is-active': isNavActive(item) }"
            @click="sidebarOpen = false"
          >
            <component :is="item.icon" :size="17" :stroke-width="1.8" aria-hidden="true" />
            <span>{{ item.label }}</span>
          </RouterLink>
        </nav>

        <div class="sidebar__search">
          <div class="sidebar__caption sidebar__caption--small">МОЙ ПОИСК</div>
          <div class="sidebar__board-name">{{ workspace.boardName }}</div>
          <div class="sidebar__month">{{ monthLabel }}</div>
        </div>
      </div>

      <div class="sidebar__bottom">
        <div class="sidebar__promo">
          <strong>Маленький шаг —<br />большая перемена.</strong>
          <p>Сохраняйте вакансии,<br />остальное — в JobFlow.</p>
        </div>

        <button type="button" class="sidebar__link" @click="helpOpen = true">
          <HelpCircle :size="17" :stroke-width="1.8" aria-hidden="true" />
          <span>Помощь</span>
        </button>

        <RouterLink to="/profile" class="sidebar__user" @click="sidebarOpen = false">
          <span class="sidebar__user-row">
            <User :size="17" :stroke-width="1.8" aria-hidden="true" />
            <span class="sidebar__user-name">{{ auth.displayName }}</span>
          </span>
          <span class="sidebar__user-link">Личный кабинет</span>
        </RouterLink>

        <button type="button" class="sidebar__link sidebar__logout" @click="onLogout">
          <LogOut :size="16" :stroke-width="1.8" aria-hidden="true" />
          <span>Выйти</span>
        </button>
      </div>
    </aside>

    <div class="app-main">
      <header class="topbar">
        <button
          type="button"
          class="icon-btn topbar__menu"
          aria-label="Открыть меню"
          @click="sidebarOpen = true"
        >
          <Menu :size="20" />
        </button>

        <nav class="breadcrumbs" aria-label="Хлебные крошки">
          <span>Мой поиск</span>
          <span class="breadcrumbs__sep">/</span>
          <span class="breadcrumbs__current">{{ crumb }}</span>
        </nav>

        <div class="topbar__actions">
          <button
            type="button"
            class="icon-btn topbar__bell"
            :class="{ 'is-active': notificationsOpen }"
            aria-label="Уведомления"
            :aria-expanded="notificationsOpen"
            @click="toggleNotifications"
          >
            <Bell :size="19" :stroke-width="1.8" />
            <span v-if="notifications.unreadCount > 0" class="bell-badge">
              {{ badgeCount }}
            </span>
          </button>
          <button type="button" class="icon-btn" aria-label="Помощь" @click="helpOpen = true">
            <HelpCircle :size="19" :stroke-width="1.8" />
          </button>
        </div>
      </header>

      <main class="app-content">
        <RouterView />
      </main>
    </div>

    <NotificationsPopover :open="notificationsOpen" @close="notificationsOpen = false" />

    <BaseModal
      :open="helpOpen"
      title="Как пользоваться JobFlow"
      subtitle="Короткая шпаргалка по основным пунктам меню"
      size="md"
      @close="helpOpen = false"
    >
      <div class="help-grid">
        <div>
          <strong>Вакансии и Kanban</strong>
          <p>
            Добавляйте найденные вакансии вручную. Перетаскивайте карточки между колонками или
            меняйте этап в карточке вакансии. Архивные вакансии можно восстановить на прежнем
            этапе.
          </p>
        </div>
        <div>
          <strong>Отклики</strong>
          <p>
            Факт отправки отклика фиксируется датой в поле «Отклик отправлен». При перемещении в
            колонку «Отклик отправлен» дата ставится автоматически, если она ещё не указана, и
            сохраняется при дальнейшей смене этапа.
          </p>
        </div>
        <div>
          <strong>Задачи и уведомления</strong>
          <p>
            Задачи можно связывать с вакансиями. За 24 часа до срока и в момент срока появляется
            уведомление в колокольчике — оно откроет нужную задачу или вакансию.
          </p>
        </div>
        <div>
          <strong>Контакты и заметки</strong>
          <p>
            Контакты и заметки можно привязать к вакансии. После удаления вакансии они не
            пропадают — просто остаются без привязки.
          </p>
        </div>
        <div>
          <strong>Аналитика</strong>
          <p>
            Период «Неделя» — последние 7 дней, «Месяц» — последние 30 дней, «Всё время» — без
            ограничений по дате создания.
          </p>
        </div>
      </div>
    </BaseModal>
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  background: #ffffff;
}

.sidebar {
  position: fixed;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 40;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  width: var(--sidebar-width);
  padding: 22px 12px 18px;
  background: var(--bg-sidebar);
  border-right: 1px solid #efede8;
  overflow-y: auto;
}

.sidebar__top {
  min-height: 0;
}

.sidebar__brand {
  display: inline-block;
  margin-left: 14px;
  color: var(--ink);
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.02em;
  text-decoration: none;
}
.sidebar__brand:hover {
  text-decoration: none;
}

.sidebar__caption {
  margin: 20px 14px 10px;
  font-size: 12px;
  line-height: 1.35;
  color: #8e8e8e;
}
.sidebar__caption--small {
  margin: 0 0 8px;
  font-size: 11px;
  font-weight: 550;
  letter-spacing: 0.04em;
}

.sidebar__nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 40px;
  padding: 0 14px;
  border-radius: 8px;
  color: #5c5c5c;
  font-size: 13.5px;
  font-weight: 500;
  text-decoration: none;
  transition:
    background-color 0.15s ease,
    color 0.15s ease;
}
.nav-item:hover {
  background: #efede8;
  color: var(--ink);
  text-decoration: none;
}
.nav-item.is-active {
  background: #e9e7e2;
  color: var(--ink);
  font-weight: 600;
}

.sidebar__search {
  margin: 32px 14px 0;
}
.sidebar__board-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.sidebar__month {
  margin-top: 4px;
  font-size: 12px;
  color: var(--muted);
}

.sidebar__bottom {
  margin-top: 24px;
  padding-top: 10px;
}
.sidebar__promo {
  margin: 0 14px 22px;
}
.sidebar__promo strong {
  font-size: 14px;
  font-weight: 650;
  line-height: 1.35;
  color: var(--ink);
}
.sidebar__promo p {
  margin-top: 10px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--muted);
}

.sidebar__link {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 38px;
  padding: 0 14px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #5c5c5c;
  font-size: 13px;
  font-weight: 500;
  text-align: left;
  text-decoration: none;
}
.sidebar__link:hover {
  background: #efede8;
  color: var(--ink);
  text-decoration: none;
}

.sidebar__user {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 6px;
  padding: 8px 14px;
  border-radius: 8px;
  color: var(--ink);
  text-decoration: none;
}
.sidebar__user:hover {
  background: #efede8;
  text-decoration: none;
}
.sidebar__user-row {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.sidebar__user-name {
  font-size: 13px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sidebar__user-link {
  padding-left: 26px;
  font-size: 12px;
  color: var(--blue);
}
.sidebar__logout {
  margin-top: 4px;
  color: #777777;
}

.sidebar-overlay {
  display: none;
}

.app-main {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 100vh;
  margin-left: var(--sidebar-width);
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: var(--topbar-height);
  padding: 0 30px 0 var(--page-pad-x);
  border-bottom: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(8px);
}

.topbar__menu {
  display: none;
  margin-right: 8px;
}

.breadcrumbs {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: 13px;
  color: var(--muted);
  white-space: nowrap;
}
.breadcrumbs__sep {
  color: #b5b5b5;
}
.breadcrumbs__current {
  color: var(--ink);
  font-weight: 550;
  overflow: hidden;
  text-overflow: ellipsis;
}

.topbar__actions {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-left: auto;
}
.topbar__bell {
  position: relative;
}
.topbar__bell.is-active {
  background: var(--bg-hover);
  color: var(--ink);
}
.bell-badge {
  position: absolute;
  top: 1px;
  right: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  border-radius: 999px;
  background: #c24135;
  color: #ffffff;
  font-size: 10px;
  font-weight: 700;
  line-height: 1;
}

.app-content {
  flex: 1;
  min-width: 0;
  padding: var(--page-pad-y) var(--page-pad-x) 56px;
}

.help-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px 24px;
}
.help-grid strong {
  display: block;
  margin-bottom: 5px;
  font-size: 13.5px;
  font-weight: 650;
}
.help-grid p {
  font-size: 13px;
  line-height: 1.5;
  color: var(--muted);
}

@media (max-width: 1024px) {
  .sidebar {
    transform: translateX(-100%);
    transition: transform 0.2s ease;
    box-shadow: 12px 0 36px rgba(24, 24, 24, 0.14);
  }
  .sidebar.is-open {
    transform: translateX(0);
  }
  .sidebar-overlay {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 35;
    background: rgba(24, 24, 24, 0.34);
  }
  .app-main {
    margin-left: 0;
  }
  .topbar {
    padding: 0 20px;
  }
  .topbar__menu {
    display: inline-flex;
  }
}

@media (max-width: 640px) {
  .topbar {
    height: 56px;
    padding: 0 12px;
  }
  .breadcrumbs span:first-child,
  .breadcrumbs__sep {
    display: none;
  }
  .app-content {
    padding-bottom: 40px;
  }
  .help-grid {
    grid-template-columns: 1fr;
  }
}
</style>
