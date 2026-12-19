import api from '@/api/http'

export async function listContacts(params = {}) {
  const { data } = await api.get('/contacts', { params })
  return data
}

export async function createContact(payload) {
  const { data } = await api.post('/contacts', payload)
  return data
}

export async function updateContact(contactId, payload) {
  const { data } = await api.patch(`/contacts/${contactId}`, payload)
  return data
}

export async function deleteContact(contactId) {
  await api.delete(`/contacts/${contactId}`)
}
