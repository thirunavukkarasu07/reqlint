import { useEffect, useState } from 'react'
import { Bar, Line } from 'react-chartjs-2'
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, PointElement, LineElement, Tooltip, Legend } from 'chart.js'
import { getStats } from './api.js'

ChartJS.register(CategoryScale, LinearScale, BarElement, PointElement, LineElement, Tooltip, Legend)

export default function DashboardPage() {
  const [s, setS] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { getStats().then(setS).catch(e => setError(e.message)) }, [])
  if (error) return <p className="error" role="alert">{error}</p>
  if (!s) return <p className="muted">Loading…</p>
  if (!s.total_documents) return <p className="muted">No analysed documents yet. <a href="#/">Upload one</a>.</p>
  const types = Object.keys(s.defects_by_type)
  const avg = Math.round(s.documents.reduce((a, d) => a + d.score, 0) / s.documents.length)
  return (
    <div className="dash">
      <h1>Dashboard</h1>
      <div className="cards">
        <div className="card"><b>{s.total_documents}</b><span>documents</span></div>
        <div className="card"><b>{avg}</b><span>average score</span></div>
        <div className="card"><b>{s.total_defects}</b><span>open issues</span></div>
      </div>
      <h2>Score per document</h2>
      <div className="plot"><Line data={{ labels: s.documents.map(d => d.name),
        datasets: [{ label: 'Score', data: s.documents.map(d => d.score), borderColor: '#2563eb', tension: 0.2 }] }}
        options={{ scales: { y: { min: 0, max: 100 } }, plugins: { legend: { display: false } }, maintainAspectRatio: false }} /></div>
      <h2>Most common issues</h2>
      <div className="plot"><Bar data={{ labels: types.map(t => t.replaceAll('_', ' ')),
        datasets: [{ label: 'Issues', data: types.map(t => s.defects_by_type[t]), backgroundColor: '#f59e0b' }] }}
        options={{ plugins: { legend: { display: false } }, maintainAspectRatio: false }} /></div>
    </div>
  )
}
