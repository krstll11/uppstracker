import { defineStore } from 'pinia'
import * as notificationsApi from '@/api/notifications'

export const useNotificationsStore = defineStore('notifications', {
  state: () => ({
    unreadCount: 0,
    counts: { unread: 0, read: 0 },
    items: [],
    activeStatus: 'unread',
    loading: false,
    loaded: false,
  }),
  actions: {
    async refreshCount() {
      try {
        const data = await notificationsApi.getUnreadCount()
        this.unreadCount = data.count || 0
        return this.unreadCount
      } catch {
        return this.unreadCount
      }
    },
    async fetchList(status = this.activeStatus) {
      this.loading = true
      try {
        const data = await notificationsApi.listNotifications(status)
        this.activeStatus = status
        this.items = data.items || []
        this.counts = data.counts || { unread: 0, read: 0 }
        this.unreadCount = this.counts.unread || 0
        this.loaded = true
        return data
      } finally {
        this.loading = false
      }
    },
    async markRead(notificationId) {
      const updated = await notificationsApi.markNotificationRead(notificationId)
      await Promise.all([this.refreshCount(), this.fetchList(this.activeStatus)])
      return updated
    },
    async markAllRead() {
      await notificationsApi.markAllNotificationsRead()
      await Promise.all([this.refreshCount(), this.fetchList(this.activeStatus)])
    },
    async setActiveStatus(status) {
      if (this.activeStatus === status && this.loaded) return
      await this.fetchList(status)
    },
    reset() {
      this.unreadCount = 0
      this.counts = { unread: 0, read: 0 }
      this.items = []
      this.activeStatus = 'unread'
      this.loading = false
      this.loaded = false
    },
  },
})
