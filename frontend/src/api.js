const BASE = '/api'

async function req(path, opts) {
  const r = await fetch(BASE + path, opts)
  if (!r.ok) {
    let msg = 'Something went wrong.'
    try { msg = (await r.json()).detail || msg } catch { /* ignore */ }
    throw new Error(msg)
  }
  return r.json()
}

export async function uploadAndAnalyze({ file, text, mode }) {
  const fd = new FormData()
  if (file) fd.append('file', file)
  else fd.append('text', text)
  const doc = await req('/documents', { method: 'POST', body: fd })
  await req(`/documents/${doc.id}/analyze`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode }),
  })
  return doc.id
}
export const getStats = () => req('/stats')
export const reportUrl = id => `${BASE}/documents/${id}/report.pdf`
export const getResults = id => req(`/documents/${id}/results`)
export const getHistory = () => req('/documents')
export const setDefectStatus = (id, status) =>
  req(`/defects/${id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status }) })
