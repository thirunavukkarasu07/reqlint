import { useEffect, useState } from 'react'
import { uploadAndAnalyze, getHistory } from './api.js'

export default function UploadPage() {
  const [file, setFile] = useState(null)
  const [text, setText] = useState('')
  const [mode, setMode] = useState('rules')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [history, setHistory] = useState([])
  const [ai, setAi] = useState(null)

  useEffect(() => { fetch('/api/health').then(r => r.json()).then(h => setAi(h.ai)).catch(() => {}) }, [])
  useEffect(() => { getHistory().then(setHistory).catch(() => {}) }, [])

  async function go() {
    setError(''); setBusy(true)
    try {
      const id = await uploadAndAnalyze({ file, text, mode })
      window.location.hash = `#/doc/${id}`
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const ready = file || text.trim()
  return (
    <div className="upload">
      <h1>Check your requirements document</h1>
      <p className="sub">Upload an SRS (.docx, .pdf, .txt) or paste the requirements. ReqLint flags vague, untestable or compound requirements and suggests fixes.</p>

      <label className={'drop' + (file ? ' has' : '')}>
        <input type="file" accept=".docx,.pdf,.txt" onChange={e => { setFile(e.target.files[0] || null); setText('') }} />
        {file ? <strong>{file.name}</strong> : <span>Click to choose a file</span>}
      </label>
      <div className="or">or paste text</div>
      <textarea rows={8} value={text} disabled={!!file} placeholder={'REQ-1 The system shall be user-friendly.\nREQ-2 ...'}
        onChange={e => setText(e.target.value)} />

      <div className="row">
        <label>Mode&nbsp;
          <select value={mode} onChange={e => setMode(e.target.value)}>
            <option value="rules">Rules only (offline)</option>
            <option value="hybrid">Rules + AI{ai && !ai.configured ? ' (AI not set up)' : ''}</option>
          </select>
        </label>
        {ai && <span className="muted">{ai.configured ? `AI: ${ai.provider} ${ai.model}` : 'AI not set up - results use rules only'}</span>}
        {file && <button className="link" onClick={() => setFile(null)}>Clear file</button>}
        <button className="primary" disabled={!ready || busy} onClick={go}>{busy ? 'Analysing…' : 'Analyse'}</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}

      {history.length > 0 && (
        <section className="history">
          <h2>Previous documents</h2>
          <ul>{history.map(h => (
            <li key={h.id}><a href={`#/doc/${h.id}`}>{h.name}</a>
              <span className="muted">{h.score ?? '–'}/100 · {new Date(h.uploaded_at).toLocaleDateString()}</span></li>
          ))}</ul>
        </section>
      )}
    </div>
  )
}
