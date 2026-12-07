import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 180000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const detail =
      error?.response?.data?.detail ||
      error?.response?.data?.message ||
      error?.message ||
      'Erreur réseau inconnue'
    return Promise.reject(new Error(typeof detail === 'string' ? detail : JSON.stringify(detail)))
  }
)

export const specsApi = {
  health: () => api.get('/health'),
  getCurrent: () => api.get('/specs/current'),
  list: () => api.get('/specs'),
  importUrl: (payload) => api.post('/specs/import-url', payload),
  importFile: (formData) =>
    api.post('/specs/import-file', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
  sendRequest: (payload) => api.post('/specs/proxy-request', payload),
}

export const scenariosApi = {
  list: (specId, endpointKey) =>
    api.get('/scenarios', { params: { spec_id: specId, endpoint_key: endpointKey } }),
  generate: (payload) => api.post('/scenarios/generate', payload),
  update: (id, payload) => api.put(`/scenarios/${id}`, payload),
  remove: (id) => api.delete(`/scenarios/${id}`),
  toggleSelect: (id, selected) => api.patch(`/scenarios/${id}/select`, { selected }),
}

export const suitesApi = {
  generate: (payload) => api.post('/suites/generate', payload),
  list: () => api.get('/suites'),
  getFile: (filename) => api.get(`/suites/files/${encodeURIComponent(filename)}`),
  downloadZipUrl: () => '/api/v1/suites/download',
}

export const executionsApi = {
  run: (payload) => api.post('/executions/run', payload),
  getRun: (runId) => api.get(`/executions/${runId}`),
  history: () => api.get('/executions'),
}

export const reportsApi = {
  latest: () => api.get('/reports/latest'),
  byRun: (runId) => api.get(`/reports/${runId}`),
  qualityScore: (specId) => api.get('/quality-score', { params: { spec_id: specId } }),
  exportUrl: (runId, format) => `/api/v1/reports/${runId}/export?fmt=${format}`,
}

export const settingsApi = {
  get: () => api.get('/settings'),
  update: (payload) => api.put('/settings', payload),
  testProvider: (provider) => api.post(`/settings/test-provider`, { provider }),
}

export default api
