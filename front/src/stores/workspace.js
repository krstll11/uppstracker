import { defineStore } from 'pinia'
import { getBoard } from '@/api/board'

export const useWorkspaceStore = defineStore('workspace', {
  state: () => ({
    board: null,
    loading: false,
    loaded: false,
  }),
  getters: {
    columns: (state) => [...(state.board?.columns || [])].sort((a, b) => a.position - b.position),
    boardName: (state) => state.board?.name || 'Мой поиск работы',
    archiveColumnId: (state) => {
      const columns = state.board?.columns || []
      return columns.length ? Math.max(...columns.map((item) => item.id)) : null
    },
  },
  actions: {
    async ensureLoaded(force = false) {
      if (this.loaded && !force) return this.board
      this.loading = true
      try {
        this.board = await getBoard()
        this.loaded = true
        return this.board
      } finally {
        this.loading = false
      }
    },
    reset() {
      this.board = null
      this.loaded = false
      this.loading = false
    },
  },
})
