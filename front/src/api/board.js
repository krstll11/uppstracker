import api from '@/api/http'

export async function getBoard() {
  const { data } = await api.get('/board')
  return data
}
