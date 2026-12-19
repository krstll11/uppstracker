import { defineStore } from 'pinia'

let nextId = 1

export const useUiStore = defineStore('ui', {
  state: () => ({
    toasts: [],
  }),
  actions: {
    push(message, type = 'success', timeout = 3600) {
      if (!message) return
      const id = nextId++
      this.toasts.push({ id, message, type })
      window.setTimeout(() => this.remove(id), timeout)
    },
    success(message) {
      this.push(message, 'success')
    },
    error(message) {
      this.push(message, 'error', 5000)
    },
    info(message) {
      this.push(message, 'info')
    },
    remove(id) {
      this.toasts = this.toasts.filter((toast) => toast.id !== id)
    },
  },
})
