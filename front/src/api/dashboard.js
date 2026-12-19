import api from '@/api/http'

export async function getDashboard(period = 'all') {
  const { data } = await api.get('/dashboard', { params: { period } })
  return data
}
