import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import AppLayout from '@/layouts/AppLayout.vue'
import AuthView from '@/views/AuthView.vue'
import VacanciesView from '@/views/VacanciesView.vue'
import AnalyticsView from '@/views/AnalyticsView.vue'
import ArchiveView from '@/views/ArchiveView.vue'
import TasksView from '@/views/TasksView.vue'
import ContactsView from '@/views/ContactsView.vue'
import NotesView from '@/views/NotesView.vue'
import ProfileView from '@/views/ProfileView.vue'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: AuthView,
    meta: { public: true, guestOnly: true, title: 'Вход' },
  },
  {
    path: '/',
    component: AppLayout,
    children: [
      { path: '', redirect: '/vacancies' },
      {
        path: 'vacancies',
        name: 'vacancies',
        component: VacanciesView,
        meta: { title: 'Вакансии', crumb: 'Вакансии' },
      },
      {
        path: 'analytics',
        name: 'analytics',
        component: AnalyticsView,
        meta: { title: 'Аналитика', crumb: 'Аналитика' },
      },
      {
        path: 'archive',
        name: 'archive',
        component: ArchiveView,
        meta: { title: 'Архив вакансий', crumb: 'Архив вакансий' },
      },
      {
        path: 'tasks',
        name: 'tasks',
        component: TasksView,
        meta: { title: 'Задачи', crumb: 'Задачи' },
      },
      {
        path: 'contacts',
        name: 'contacts',
        component: ContactsView,
        meta: { title: 'Контакты', crumb: 'Контакты' },
      },
      {
        path: 'notes',
        name: 'notes',
        component: NotesView,
        meta: { title: 'Заметки', crumb: 'Заметки' },
      },
      {
        path: 'profile',
        name: 'profile',
        component: ProfileView,
        meta: { title: 'Личный кабинет', crumb: 'Личный кабинет' },
      },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/vacancies' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior() {
    return { top: 0 }
  },
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.meta.public) {
    if (to.meta.guestOnly && auth.isAuthenticated) {
      return { name: 'vacancies' }
    }
    return true
  }
  if (!auth.isAuthenticated) {
    const redirect = to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : {}
    return { name: 'login', query: redirect }
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} — JobFlow` : 'JobFlow'
})

export default router
