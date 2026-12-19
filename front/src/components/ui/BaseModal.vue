<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { lockBodyScroll, unlockBodyScroll } from '@/utils/scrollLock'

const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  size: { type: String, default: 'md' }, // sm | md | lg | xl
  zIndex: { type: Number, default: 100 },
  closeOnBackdrop: { type: Boolean, default: true },
})

const emit = defineEmits(['close'])

const layerRef = ref(null)
let locked = false

function lock() {
  if (!locked) {
    locked = true
    lockBodyScroll()
  }
}

function release() {
  if (locked) {
    locked = false
    unlockBodyScroll()
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) lock()
    else release()
  },
  { immediate: true },
)

function onKeydown(event) {
  if (event.key !== 'Escape' || !props.open) return
  const layers = document.querySelectorAll('[data-modal-layer]')
  const topLayer = layers[layers.length - 1]
  if (topLayer && layerRef.value === topLayer) {
    event.stopPropagation()
    emit('close')
  }
}

window.addEventListener('keydown', onKeydown)

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  release()
})

function onBackdrop() {
  if (props.closeOnBackdrop) emit('close')
}
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div
        v-if="open"
        ref="layerRef"
        class="modal-layer"
        :style="{ zIndex }"
        data-modal-layer
        @mousedown.self="onBackdrop"
      >
        <div
          class="modal-panel"
          :class="`modal-panel--${size}`"
          role="dialog"
          aria-modal="true"
          :aria-label="title"
        >
          <header class="modal-head">
            <div>
              <h2 class="modal-title">{{ title }}</h2>
              <p v-if="subtitle" class="modal-subtitle">{{ subtitle }}</p>
            </div>
            <button type="button" class="icon-btn modal-close" aria-label="Закрыть" @click="emit('close')">
              <X :size="20" />
            </button>
          </header>
          <div class="modal-body">
            <slot />
          </div>
          <footer v-if="$slots.footer" class="modal-foot">
            <slot name="footer" />
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
