import { createApp } from 'vue'
import { createPinia } from 'pinia'
import '@fontsource-variable/inter'
import '@/styles/main.css'
import App from '@/App.vue'
import router from '@/router'
import { useAuthStore } from '@/stores/auth'

async function bootstrap() {
  const app = createApp(App)
  const pinia = createPinia()
  app.use(pinia)
  app.use(router)

  const auth = useAuthStore(pinia)
  if (auth.token) {
    try {
      await auth.fetchMe()
    } catch {
      auth.clear()
    }
  }

  await router.isReady()
  app.mount('#app')
}

bootstrap()
