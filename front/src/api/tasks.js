import api from '@/api/http'

export async function listTasks(params = {}) {
  const { data } = await api.get('/tasks', { params })
  return data
}

export async function getTask(taskId) {
  const { data } = await api.get(`/tasks/${taskId}`)
  return data
}

export async function createTask(payload) {
  const { data } = await api.post('/tasks', payload)
  return data
}

export async function updateTask(taskId, payload) {
  const { data } = await api.patch(`/tasks/${taskId}`, payload)
  return data
}

export async function deleteTask(taskId) {
  await api.delete(`/tasks/${taskId}`)
}

export async function completeTask(taskId) {
  const { data } = await api.post(`/tasks/${taskId}/complete`)
  return data
}

export async function reopenTask(taskId) {
  const { data } = await api.post(`/tasks/${taskId}/reopen`)
  return data
}
