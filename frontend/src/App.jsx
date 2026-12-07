import { useEffect, useState } from 'react'
import { TopNavbar } from './components/TopNavbar'
import { WorkspacePage } from './pages/WorkspacePage'
import { ImportPage } from './pages/ImportPage'
import { DashboardPage } from './pages/DashboardPage'
import { ExplorerPage } from './pages/ExplorerPage'
import { GeneratorPage } from './pages/GeneratorPage'
import { TestSuitesPage } from './pages/TestSuitesPage'
import { ExecutionPage } from './pages/ExecutionPage'
import { HistoryPage } from './pages/HistoryPage'
import { ReportsPage } from './pages/ReportsPage'
import { QualityScorePage } from './pages/QualityScorePage'
import { SettingsPage } from './pages/SettingsPage'
import { specsApi } from './api/client'

export default function App() {
  const [activePage, setActivePage] = useState('workspace')
  const [provider, setProvider] = useState('auto')
  const [backendConnected, setBackendConnected] = useState(false)
  const [spec, setSpec] = useState(null)
  const [selectedRunId, setSelectedRunId] = useState(null)
  const [toast, setToast] = useState(null)
  const [theme, setTheme] = useState(() => localStorage.getItem('ati-theme') || 'light')

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('ati-theme', theme)
  }, [theme])

  const toggleTheme = () => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))

  const showToast = (message, type = 'info') => {
    setToast({ message, type })
    setTimeout(() => setToast(null), 4000)
  }

  useEffect(() => {
    const check = async () => {
      try {
        await specsApi.health()
        setBackendConnected(true)
        const { data } = await specsApi.getCurrent().catch(() => ({ data: null }))
        if (data) setSpec(data)
      } catch {
        setBackendConnected(false)
      }
    }
    check()
  }, [])

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <TopNavbar
        activePage={activePage}
        onNavigate={setActivePage}
        provider={provider}
        onProviderChange={setProvider}
        backendConnected={backendConnected}
        theme={theme}
        onToggleTheme={toggleTheme}
      />

      {toast && (
        <div
          className={`fixed right-4 bottom-4 z-50 rounded-lg border px-4 py-2.5 text-xs font-medium shadow-lg ${
            toast.type === 'error'
              ? 'border-rose-200 bg-rose-50 text-rose-800'
              : 'border-emerald-200 bg-emerald-50 text-emerald-800'
          }`}
        >
          {toast.message}
        </div>
      )}

      <main>
        {activePage === 'workspace' && (
          <WorkspacePage
            spec={spec}
            provider={provider}
            onOpenImport={() => setActivePage('import')}
            onToast={showToast}
          />
        )}
        {activePage === 'dashboard' && <DashboardPage />}
        {activePage === 'import' && (
          <ImportPage
            onSpecLoaded={(loaded) => setSpec(loaded)}
            onNavigateWorkspace={() => setActivePage('workspace')}
          />
        )}
        {activePage === 'explorer' && (
          <ExplorerPage spec={spec} onOpenInWorkspace={() => setActivePage('workspace')} />
        )}
        {activePage === 'generator' && (
          <GeneratorPage spec={spec} provider={provider} onToast={showToast} />
        )}
        {activePage === 'suites' && <TestSuitesPage spec={spec} onToast={showToast} />}
        {activePage === 'execution' && <ExecutionPage spec={spec} onToast={showToast} />}
        {activePage === 'history' && (
          <HistoryPage
            onSelectRun={(id) => {
              setSelectedRunId(id)
              setActivePage('reports')
            }}
          />
        )}
        {activePage === 'reports' && <ReportsPage selectedRunId={selectedRunId} />}
        {activePage === 'quality' && <QualityScorePage spec={spec} />}
        {activePage === 'settings' && <SettingsPage onToast={showToast} />}
      </main>
    </div>
  )
}
