<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Loader2 } from 'lucide-vue-next'
import { getApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { errorBoxFromApi } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const mode = ref(route.query.mode === 'register' ? 'register' : 'login')
const name = ref('')
const email = ref('')
const password = ref('')
const loading = ref(false)
const serverError = ref(null)
const fieldErrors = ref({})
const nameInput = ref(null)

const isRegister = computed(() => mode.value === 'register')

const title = computed(() => (isRegister.value ? 'Начните новую главу' : 'С возвращением'))
const subtitle = computed(() =>
  isRegister.value
    ? 'Создайте личное пространство для поиска работы.'
    : 'Продолжите поиск с того места, где остановились.',
)

watch(
  () => route.query.mode,
  (value) => {
    const nextMode = value === 'register' ? 'register' : 'login'
    if (nextMode !== mode.value) {
      mode.value = nextMode
      serverError.value = null
      fieldErrors.value = {}
    }
  },
)

async function setMode(nextMode) {
  if (mode.value === nextMode || loading.value) return
  mode.value = nextMode
  serverError.value = null
  fieldErrors.value = {}
  await router.replace({
    query: { ...route.query, mode: nextMode === 'register' ? 'register' : undefined },
  })
  if (nextMode === 'register') {
    await nextTick()
    nameInput.value?.focus()
  }
}

function validate() {
  const errors = {}
  const cleanName = name.value.trim()
  const cleanEmail = email.value.trim()
  if (isRegister.value && !cleanName) {
    errors.name = 'Укажите имя'
  } else if (isRegister.value && cleanName.length > 100) {
    errors.name = 'Имя не должно превышать 100 символов'
  }
  if (!cleanEmail) {
    errors.email = 'Укажите email'
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
    errors.email = 'Введите email в формате name@example.com'
  }
  if (!password.value) {
    errors.password = 'Введите пароль'
  } else if (isRegister.value && password.value.length < 8) {
    errors.password = 'Пароль должен содержать не менее 8 символов'
  } else if (isRegister.value && new TextEncoder().encode(password.value).length > 72) {
    errors.password = 'Пароль не должен превышать 72 байта'
  }
  fieldErrors.value = errors
  return Object.keys(errors).length === 0
}

function clearFieldError(field) {
  if (fieldErrors.value[field]) {
    fieldErrors.value = { ...fieldErrors.value, [field]: '' }
  }
  if (serverError.value) serverError.value = null
}

async function onSubmit() {
  if (loading.value) return
  serverError.value = null
  if (!validate()) {
    serverError.value = {
      title: 'Проверьте форму',
      message: 'Заполните обязательные поля корректно и попробуйте снова.',
    }
    return
  }

  loading.value = true
  try {
    if (isRegister.value) {
      await auth.register({
        name: name.value.trim(),
        email: email.value.trim(),
        password: password.value,
      })
    } else {
      await auth.login({ email: email.value.trim(), password: password.value })
    }
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    const target = redirect.startsWith('/') && !redirect.startsWith('//') ? redirect : '/vacancies'
    await router.push(target)
  } catch (error) {
    serverError.value = errorBoxFromApi(getApiError(error))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <aside class="auth-aside">
      <div class="auth-aside__brand">JobFlow</div>

      <div class="auth-aside__center">
        <h1 class="auth-hero">Место для<br />следующего шага.</h1>
        <p class="auth-hero__lead">
          Все вакансии, разговоры и дедлайны —<br />
          в одном спокойном пространстве.
        </p>

        <div class="auth-features">
          <div class="auth-features__caption">МОЙ ПОИСК РАБОТЫ</div>
          <div class="auth-feature">
            <span class="auth-feature__num">01</span>
            <div>
              <div class="auth-feature__title">Сохранить интересное</div>
              <div class="auth-feature__text">Записывайте условия, ссылки и контакты.</div>
            </div>
          </div>
          <div class="auth-feature">
            <span class="auth-feature__num">02</span>
            <div>
              <div class="auth-feature__title">Не потерять следующий шаг</div>
              <div class="auth-feature__text">Держите задачи и сроки перед глазами.</div>
            </div>
          </div>
          <div class="auth-feature">
            <span class="auth-feature__num">03</span>
            <div>
              <div class="auth-feature__title">Увидеть свой прогресс</div>
              <div class="auth-feature__text">Отслеживайте отклики и конверсию.</div>
            </div>
          </div>
        </div>
      </div>

      <div class="auth-aside__footer">Меньше вкладок. Больше возможностей.</div>
    </aside>

    <main class="auth-main">
      <div class="auth-panel">
        <div class="auth-mobile-brand">JobFlow</div>
        <h2 class="auth-title">{{ title }}</h2>
        <p class="auth-subtitle">{{ subtitle }}</p>

        <div class="auth-switch" role="tablist" aria-label="Вход или регистрация">
          <button
            type="button"
            role="tab"
            class="auth-switch__btn"
            :class="{ 'is-active': !isRegister }"
            :aria-selected="!isRegister"
            @click="setMode('login')"
          >
            Вход
          </button>
          <button
            type="button"
            role="tab"
            class="auth-switch__btn"
            :class="{ 'is-active': isRegister }"
            :aria-selected="isRegister"
            @click="setMode('register')"
          >
            Регистрация
          </button>
        </div>

        <form class="auth-form" novalidate @submit.prevent="onSubmit">
          <div v-if="isRegister" class="field">
            <label class="field__label" for="auth-name">Имя</label>
            <input
              id="auth-name"
              ref="nameInput"
              v-model="name"
              class="input"
              :class="{ 'is-invalid': fieldErrors.name }"
              type="text"
              name="name"
              autocomplete="name"
              placeholder="Игорь Сечин"
              maxlength="100"
              @input="clearFieldError('name')"
            />
            <div v-if="fieldErrors.name" class="field__error">{{ fieldErrors.name }}</div>
          </div>

          <div class="field">
            <label class="field__label" for="auth-email">Email</label>
            <input
              id="auth-email"
              v-model="email"
              class="input"
              :class="{ 'is-invalid': fieldErrors.email }"
              type="email"
              name="email"
              autocomplete="email"
              placeholder="name_surname@example.com"
              maxlength="255"
              @input="clearFieldError('email')"
            />
            <div v-if="fieldErrors.email" class="field__error">{{ fieldErrors.email }}</div>
          </div>

          <div class="field">
            <label class="field__label" for="auth-password">Пароль</label>
            <input
              id="auth-password"
              v-model="password"
              class="input"
              :class="{ 'is-invalid': fieldErrors.password }"
              type="password"
              name="password"
              :autocomplete="isRegister ? 'new-password' : 'current-password'"
              placeholder="••••••••••••"
              maxlength="128"
              @input="clearFieldError('password')"
            />
            <div v-if="fieldErrors.password" class="field__error">{{ fieldErrors.password }}</div>
            <div v-else class="field__hint">
              {{ isRegister ? 'Не менее 8 символов' : 'Ваши данные видны только вам.' }}
            </div>
          </div>

          <button type="submit" class="btn btn-primary btn-block auth-submit" :disabled="loading">
            <Loader2 v-if="loading" :size="17" class="spin" aria-hidden="true" />
            <span v-if="loading">Подождите…</span>
            <span v-else>{{ isRegister ? 'Создать аккаунт' : 'Войти' }}</span>
          </button>
        </form>

        <p class="auth-terms">
          <template v-if="isRegister">
            Нажимая «Создать аккаунт», вы принимаете условия использования и политику
            конфиденциальности.
          </template>
          <template v-else>Данные вашего поиска хранятся только в вашем аккаунте.</template>
        </p>

        <div v-if="serverError" class="form-error-box auth-error" role="alert">
          <strong>{{ serverError.title }}</strong>
          <span>{{ serverError.message }}</span>
        </div>
      </div>
    </main>
  </div>
</template>

<style scoped>
.auth-page {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  min-height: 100vh;
  background: #ffffff;
}

.auth-aside {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  padding: 38px 60px 40px;
  background: var(--bg-sidebar);
}

.auth-aside__brand {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.auth-aside__center {
  display: flex;
  flex-direction: column;
  justify-content: center;
  flex: 1;
  width: 100%;
  max-width: 600px;
  padding: 36px 0;
}

.auth-hero {
  font-size: clamp(34px, 3.3vw, 42px);
  line-height: 1.14;
  font-weight: 750;
  letter-spacing: -0.03em;
  color: var(--ink);
}

.auth-hero__lead {
  margin-top: 28px;
  font-size: clamp(18px, 1.7vw, 22px);
  line-height: 1.35;
  font-weight: 500;
  color: #7b7b7b;
  letter-spacing: -0.01em;
}

.auth-features {
  margin-top: 56px;
  padding: 26px 28px 24px;
  border: 1px solid #e9e7e2;
  border-radius: 14px;
  background: #ffffff;
}
.auth-features__caption {
  font-size: 11.5px;
  font-weight: 550;
  letter-spacing: 0.05em;
  color: #8d8d8d;
}
.auth-feature {
  display: flex;
  gap: 26px;
  padding: 17px 0 16px;
}
.auth-feature + .auth-feature {
  border-top: 1px solid #f1efeb;
}
.auth-feature__num {
  width: 22px;
  padding-top: 2px;
  font-size: 11.5px;
  font-weight: 550;
  color: #9a9a9a;
}
.auth-feature__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}
.auth-feature__text {
  margin-top: 4px;
  font-size: 12.5px;
  color: var(--muted);
}

.auth-aside__footer {
  font-size: 13px;
  color: var(--muted);
}

.auth-main {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px 40px;
  background: #ffffff;
}
.auth-panel {
  width: 100%;
  max-width: 420px;
}
.auth-mobile-brand {
  display: none;
  margin-bottom: 24px;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.02em;
}
.auth-title {
  font-size: 32px;
  line-height: 1.15;
  font-weight: 750;
  letter-spacing: -0.025em;
}
.auth-subtitle {
  margin-top: 12px;
  font-size: 14px;
  color: var(--muted);
}
.auth-switch {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  margin-top: 30px;
  padding: 4px;
  border-radius: 10px;
  background: #f7f6f4;
}
.auth-switch__btn {
  min-height: 38px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--muted);
  font-size: 13px;
  font-weight: 550;
  transition:
    background-color 0.15s ease,
    color 0.15s ease,
    box-shadow 0.15s ease;
}
.auth-switch__btn:hover {
  color: var(--ink);
}
.auth-switch__btn.is-active {
  background: #ffffff;
  color: var(--ink);
  box-shadow: 0 1px 3px rgba(25, 25, 25, 0.08);
}
.auth-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
  margin-top: 28px;
}
.auth-form .input {
  min-height: 44px;
}
.auth-submit {
  min-height: 44px;
  margin-top: 8px;
  font-size: 14px;
}
.auth-terms {
  margin-top: 18px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--muted);
}
.auth-error {
  margin-top: 28px;
}

@media (max-width: 1024px) {
  .auth-aside {
    padding: 32px 36px;
  }
  .auth-features {
    margin-top: 36px;
  }
}

@media (max-width: 820px) {
  .auth-page {
    grid-template-columns: 1fr;
  }
  .auth-aside {
    display: none;
  }
  .auth-main {
    align-items: flex-start;
    padding: 28px 20px 40px;
  }
  .auth-panel {
    max-width: 440px;
    margin: 0 auto;
  }
  .auth-mobile-brand {
    display: block;
  }
  .auth-title {
    font-size: 28px;
  }
}
</style>
