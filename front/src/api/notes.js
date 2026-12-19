import api from '@/api/http'

export async function listNotes(params = {}) {
  const { data } = await api.get('/notes', { params })
  return data
}

export async function createNote(payload) {
  const { data } = await api.post('/notes', payload)
  return data
}

export async function updateNote(noteId, payload) {
  const { data } = await api.patch(`/notes/${noteId}`, payload)
  return data
}

export async function deleteNote(noteId) {
  await api.delete(`/notes/${noteId}`)
}
