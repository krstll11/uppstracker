<script setup>
import BaseModal from '@/components/ui/BaseModal.vue'

defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: 'Подтвердите действие' },
  itemName: { type: String, default: '' },
  message: { type: String, default: '' },
  confirmLabel: { type: String, default: 'Удалить' },
  cancelLabel: { type: String, default: 'Отмена' },
  danger: { type: Boolean, default: true },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['confirm', 'cancel'])
</script>

<template>
  <BaseModal
    :open="open"
    :title="title"
    size="sm"
    :z-index="220"
    :close-on-backdrop="!loading"
    @close="emit('cancel')"
  >
    <div class="confirm-body">
      <p v-if="itemName" class="confirm-name">{{ itemName }}</p>
      <p v-if="message" class="confirm-message">{{ message }}</p>
    </div>
    <template #footer>
      <div class="confirm-actions">
        <button type="button" class="btn btn-secondary" :disabled="loading" @click="emit('cancel')">
          {{ cancelLabel }}
        </button>
        <button
          type="button"
          class="btn"
          :class="danger ? 'btn-danger-soft' : 'btn-primary'"
          :disabled="loading"
          @click="emit('confirm')"
        >
          <span v-if="loading" class="loading-inline">Подождите…</span>
          <template v-else>{{ confirmLabel }}</template>
        </button>
      </div>
    </template>
  </BaseModal>
</template>

<style scoped>
.confirm-body {
  padding-top: 4px;
}
.confirm-name {
  font-size: 13.5px;
  font-weight: 650;
  color: var(--ink);
}
.confirm-message {
  margin-top: 10px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--muted);
  white-space: pre-line;
}
.confirm-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  width: 100%;
}
</style>
