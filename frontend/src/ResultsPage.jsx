import { useEffect, useMemo, useState } from 'react'
import { Doughnut } from 'react-chartjs-2'
import { Chart as ChartJS, ArcElement, Tooltip, Legend } from 'chart.js'
import { getResults, setDefectStatus, reportUrl } from './api.js'

ChartJS.register(ArcElement, Tooltip, Legend)

const LABELS = {
  vague_term: 'Vague term', weak_modal: 'Weak modal', open_ended: 'Open-ended', no_measurable_value: 'No measurable value',
  compound: 'Compound', passive_no_actor: 'Passive, no actor', ambiguous_pronoun: 'Ambiguous pronoun',
  comparative_no_baseline: 'No baseline', conflict: 'Conflict', not_testable: 'Not testable',
  absolute_claim: 'Absolute claim', placeholder: 'Placeholder', escape_clause: 'Escape clause', over_long: 'Over-long',
}
const scoreClass = s => (s >= 80 ? 'good' : s >= 50 ? 'mid' : 'bad')

function Highlighted({ req, selected, onPick }) {
  const live = req.defects.filter(d => d.status !== 'dismissed')
  const whole = live.filter(d => d.span[0] === 0 && d.span[1] === req.text.length)
  const defects = live.filter(d => !whole.includes(d)).sort((a, b) => a.span[0] - b.span[0])
  const parts = []
  let pos = 0
  defects.forEach(d => {
    if (d.span[0] < pos) return
    parts.push(req.text.slice(pos, d.span[0]))
    parts.push(
      <mark key={d.id} className={(selected === d.id ? 'sel ' : '') + (d.status === 'accepted' ? 'done' : '')}
        onClick={() => onPick(d.id)} tabIndex={0} onKeyDown={e => e.key === 'Enter' && onPick(d.id)}>
        {req.text.slice(d.span[0], d.span[1])}
      </mark>)
    pos = d.span[1]
  })
  parts.push(req.text.slice(pos))
  return (
    <>
      <p className="reqtext">{parts}</p>
      {whole.length > 0 && (
        <div className="chips">
          {whole.map(d => (
            <button key={d.id} className={'chip warn' + (selected === d.id ? ' sel' : '')} onClick={() => onPick(d.id)}>
              {LABELS[d.type] || d.type}
            </button>
          ))}
        </div>
      )}
      {req.rewrite && <p className="rewrite"><b>Suggested rewrite:</b> {req.rewrite}</p>}
    </>
  )
}

export default function ResultsPage({ id }) {
  const [doc, setDoc] = useState(null)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)
  const [filter, setFilter] = useState('all')

  useEffect(() => {
    getResults(id).then(setDoc).catch(e => setError(e.message))
  }, [id])

  const all = useMemo(() => (doc ? doc.requirements.flatMap(r => r.defects.map(d => ({ ...d, req: r }))) : []), [doc])
  const sel = all.find(d => d.id === selected)

  const counts = useMemo(() => {
    const c = {}
    all.filter(d => d.status !== 'dismissed').forEach(d => { c[d.type] = (c[d.type] || 0) + 1 })
    return c
  }, [all])

  async function mark(d, status) {
    await setDefectStatus(d.id, status)
    setDoc(prev => ({
      ...prev,
      requirements: prev.requirements.map(r => ({ ...r, defects: r.defects.map(x => (x.id === d.id ? { ...x, status } : x)) })),
    }))
  }

  if (error) return <p className="error" role="alert">{error} <a href="#/">Back</a></p>
  if (!doc) return <p className="muted">Loading…</p>

  const visible = doc.requirements.filter(r => filter === 'all' || r.defects.some(d => d.status !== 'dismissed'))
  const types = Object.keys(counts)

  return (
    <div className="results">
      <div className="summary">
        <div className={'score ' + scoreClass(doc.score)}><span>{doc.score}</span><small>/100</small></div>
        <div>
          <h1>{doc.name}</h1>
          {doc.notes?.map((n, i) => <p key={i} className="note" role="status">{n}</p>)}
          <p className="muted">{doc.requirements.length} requirements · {all.filter(d => d.status !== 'dismissed').length} issues · mode: {doc.mode}</p>
          <p><a className="btn" href={reportUrl(doc.id)}>Download PDF report</a></p>
          <div className="chips">
            {types.map(t => <span className="chip" key={t}>{LABELS[t] || t}: {counts[t]}</span>)}
          </div>
        </div>
        {types.length > 0 && (
          <div className="chart"><Doughnut
            data={{ labels: types.map(t => LABELS[t] || t), datasets: [{ data: types.map(t => counts[t]),
              backgroundColor: ['#f59e0b', '#ef4444', '#3b82f6', '#10b981', '#8b5cf6', '#ec4899', '#14b8a6', '#6366f1'] }] }}
            options={{ plugins: { legend: { display: false } }, cutout: '60%' }} /></div>
        )}
      </div>

      <div className="layout">
        <section className="list">
          <div className="row">
            <button className={filter === 'all' ? 'tab on' : 'tab'} onClick={() => setFilter('all')}>All</button>
            <button className={filter === 'issues' ? 'tab on' : 'tab'} onClick={() => setFilter('issues')}>With issues</button>
          </div>
          {visible.map(r => (
            <article key={r.id} className="req">
              <header><b>{r.label}</b><span className={'pill ' + scoreClass(r.score)}>{r.score}</span></header>
              <Highlighted req={r} selected={selected} onPick={setSelected} />
            </article>
          ))}
        </section>

        <aside className="panel">
          {sel ? (
            <>
              <h3>{LABELS[sel.type] || sel.type}</h3>
              <p className="quote">“{sel.text}”</p>
              <p>{sel.message}</p>
              {sel.suggestion && <p className="tip"><b>Suggestion:</b> {sel.suggestion}</p>}
              <p className="muted">Quality: {sel.characteristic} · found by {sel.source}</p>
              <div className="row">
                <button className="primary" onClick={() => mark(sel, 'accepted')}>Mark fixed</button>
                <button onClick={() => { mark(sel, 'dismissed'); setSelected(null) }}>Dismiss</button>
              </div>
              {sel.status !== 'open' && <p className="muted">Status: {sel.status}</p>}
            </>
          ) : <p className="muted">Click a highlighted word to see what is wrong and how to fix it.</p>}
        </aside>
      </div>
    </div>
  )
}
