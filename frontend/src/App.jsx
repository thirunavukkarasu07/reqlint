import { useEffect, useState } from 'react'
import UploadPage from './UploadPage.jsx'
import ResultsPage from './ResultsPage.jsx'
import DashboardPage from './DashboardPage.jsx'

function useHash() {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const f = () => setHash(window.location.hash)
    window.addEventListener('hashchange', f)
    return () => window.removeEventListener('hashchange', f)
  }, [])
  return hash
}

export default function App() {
  const hash = useHash()
  const m = hash.match(/^#\/doc\/(\d+)/)
  return (
    <>
      <header className="top">
        <a href="#/" className="brand">ReqLint</a>
        <span className="tag">Find weak requirements before they become bugs</span>
        <a href="#/dashboard" className="navlink">Dashboard</a>
      </header>
      <main>{m ? <ResultsPage id={Number(m[1])} /> : hash === '#/dashboard' ? <DashboardPage /> : <UploadPage />}</main>
    </>
  )
}
