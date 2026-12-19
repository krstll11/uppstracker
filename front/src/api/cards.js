import api from '@/api/http'

export async function listCards(params = {}) {
  const { data } = await api.get('/cards', { params })
  return data
}

export async function fetchAllCards() {
  const [active, archived] = await Promise.all([
    listCards({ archived: false }),
    listCards({ archived: true }),
  ])
  return [
    ...active.map((card) => ({ ...card, is_archived: false })),
    ...archived.map((card) => ({ ...card, is_archived: true })),
  ]
}

export async function getCard(cardId) {
  const { data } = await api.get(`/cards/${cardId}`)
  return data
}

export async function createCard(payload) {
  const { data } = await api.post('/cards', payload)
  return data
}

export async function updateCard(cardId, payload) {
  const { data } = await api.patch(`/cards/${cardId}`, payload)
  return data
}

export async function deleteCard(cardId) {
  await api.delete(`/cards/${cardId}`)
}

export async function moveCard(cardId, payload) {
  const { data } = await api.post(`/cards/${cardId}/move`, payload)
  return data
}

export async function archiveCard(cardId) {
  const { data } = await api.post(`/cards/${cardId}/archive`)
  return data
}

export async function restoreCard(cardId) {
  const { data } = await api.post(`/cards/${cardId}/restore`)
  return data
}

export async function linkContactToCard(cardId, contactId) {
  const { data } = await api.post(`/cards/${cardId}/contacts`, { contact_id: contactId })
  return data
}

export async function unlinkContactFromCard(cardId, contactId) {
  const { data } = await api.delete(`/cards/${cardId}/contacts/${contactId}`)
  return data
}
