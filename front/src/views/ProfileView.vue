<script setup>
import { computed, ref, watch } from 'vue'
import { Loader2 } from 'lucide-vue-next'
import { getApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const ui = useUiStore()

const name = ref(auth.user?.name || '')
const saving = ref(false)
const errorMessage = ref('')
const fieldError = ref('')

const email = computed(() => auth.user?.email || '')

watch(
  () => auth.user?.name,
  (value) => {
    if (value !== undefined && !saving.value) name.value = value || ''
  },
)

function clearErrors() {
  fieldError.value = ''
  errorMessage.value = ''
}

async function save() {
  clearErrors()
  const clean = name.value.trim()
  if (!clean) {
    fieldError.value = 'Имя не может быть пустым'
    return
  }
  if (clean.length > 100) {
    fieldError.value = 'Имя не должно превышать 100 символов'
    return
  }
  saving.value = true
  try {
    await auth.updateName(clean)
    name.value = clean
    ui.success('Изменения сохранены')
  } catch (error) {
    errorMessage.value = getApiError(error).message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="profile-page">
    <div class="page-head">
      <div class="page-head__text">
        <h1 class="page-title">Личный кабинет</h1>
        <p class="page-subtitle">Управляйте своими личными данными и данными для входа.</p>
      </div>
    </div>

    <div class="profile-grid">
      <section class="surface profile-card">
        <h2 class="profile-card__title">Личные данные</h2>

        <form class="profile-form" novalidate @submit.prevent="save">
          <div class="field">
            <label class="field__label" for="profile-name">Имя</label>
            <input
              id="profile-name"
              v-model="name"
              class="input"
              :class="{ 'is-invalid': fieldError }"
              type="text"
              name="name"
              autocomplete="name"
              maxlength="100"
              @input="clearErrors"
            />
            <div v-if="fieldError" class="field__error">{{ fieldError }}</div>
          </div>

          <div class="field">
            <label class="field__label" for="profile-email">Email</label>
            <input
              id="profile-email"
              class="input profile-email"
              type="email"
              :value="email"
              readonly
              aria-readonly="true"
            />
          </div>

          <div class="profile-hints">
            <p>Имя отображается в боковом меню.</p>
            <p>Email используется для входа и не изменяется в профиле.</p>
          </div>

          <div v-if="errorMessage" class="form-error-box" role="alert">
            <strong>Не удалось сохранить изменения</strong>
            <span>{{ errorMessage }}</span>
          </div>

          <button type="submit" class="btn btn-primary profile-submit" :disabled="saving">
            <Loader2 v-if="saving" :size="16" class="spin" aria-hidden="true" />
            <span v-if="saving">Сохраняем…</span>
            <span v-else>Сохранить изменения</span>
          </button>
        </form>
      </section>

      <aside class="profile-info">
        <h2 class="profile-info__title">Ваше пространство</h2>
        <p>
          Вакансии, задачи, контакты и заметки сохраняются в вашем аккаунте и доступны только вам.
        </p>
        <p>Профиль доступен из бокового меню на каждом рабочем экране.</p>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.profile-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr);
  gap: 28px;
  align-items: start;
}
.profile-card {
  padding: 26px 28px 28px;
  border-radius: 12px;
}
.profile-card__title {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.015em;
}
.profile-form {
  display: flex;
  flex-direction: column;
  gap: 20px;
  margin-top: 26px;
}
.profile-email {
  background: #faf9f7;
  color: var(--ink-soft);
  cursor: default;
}
.profile-email:hover {
  border-color: var(--line-strong);
}
.profile-email:focus {
  border-color: var(--line-strong);
  box-shadow: none;
}
.profile-hints {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 2px;
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--muted);
}
.profile-submit {
  align-self: flex-start;
  margin-top: 14px;
  min-width: 240px;
}
.profile-info {
  padding: 26px 28px 28px;
  border-radius: 12px;
  background: #f8f7f4;
}
.profile-info__title {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.015em;
}
.profile-info p {
  margin-top: 16px;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--muted);
}

@media (max-width: 1024px) {
  .profile-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .profile-card,
  .profile-info {
    padding: 20px 18px;
  }
  .profile-submit {
    width: 100%;
    min-width: 0;
  }
}
</style>
