import { useEffect, useState } from 'react'
import { Loader2, Play } from 'lucide-react'
import { executionsApi } from '../api/client'
import { CategoryBadge, MethodBadge, StatusBadge } from '../components/MethodBadge'

export function ExecutionPage({ spec, onToast }) {
  const [includeDestructive, setIncludeDestructive] = useState(false)
  const [keyword, setKeyword] = useState('')
  const [runData, setRunData] = useState(null)
  const [running, setRunning] = useState(false)

  const pollRun = async (runId) => {
    const timer = setInterval(async () => {
      try {
        const { data } = await executionsApi.getRun(runId)
        setRunData(data)
        if (data.status !== 'RUNNING' && data.status !== 'PENDING') {
          clearInterval(timer)
          setRunning(false)
        }
      } catch {
        clearInterval(timer)
        setRunning(false)
      }
    }, 1000)
  }

  useEffect(() => {
    executionsApi
      .history()
      .then(({ data }) => {
        const latest = data.items?.[0]
        if (latest) {
          executionsApi.getRun(latest.id).then((res) => setRunData(res.data)).catch(() => {})
        }
      })
      .catch(() => {})
  }, [])

  const handleRun = async () => {
    setRunning(true)
    try {
      const { data } = await executionsApi.run({
        spec_id: spec?.id || null,
        include_destructive: includeDestructive,
        keyword: keyword.trim() || null,
      })
      setRunData({ status: 'RUNNING', results: [] })
      pollRun(data.run_id)
    } catch (err) {
      setRunning(false)
      onToast?.(err.message, 'error')
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-5 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
        <div>
          <h1 className="text-lg font-bold text-slate-900">Test Execution</h1>
          <p className="text-xs text-slate-500">
            Exécute réellement la suite pytest contre l&apos;API cible configurée.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <input
            type="text"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="Filtre -k (test ou endpoint)"
            className="rounded-md border border-slate-200 px-3 py-1.5 text-xs outline-none focus:border-indigo-500"
          />
          <label className="flex items-center gap-1.5 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={includeDestructive}
              onChange={(e) => setIncludeDestructive(e.target.checked)}
            />
            Inclure DELETE
          </label>
          <button
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {running ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            {running ? 'Exécution en cours...' : 'Lancer les tests'}
          </button>
        </div>
      </div>

      {runData && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white p-4 text-xs">
            <StatusBadge status={runData.status} />
            <span>
              <strong>{runData.passed || 0}</strong> PASSED
            </span>
            <span className="text-rose-600">
              <strong>{runData.failed || 0}</strong> FAILED
            </span>
            <span className="text-amber-600">
              <strong>{runData.skipped || 0}</strong> SKIPPED
            </span>
            <span className="text-slate-500">Durée : {runData.duration_ms || 0} ms</span>
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xs">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Test</th>
                  <th className="px-4 py-2.5">Endpoint</th>
                  <th className="px-4 py-2.5">Catégorie</th>
                  <th className="px-4 py-2.5">HTTP</th>
                  <th className="px-4 py-2.5">Latence</th>
                  <th className="px-4 py-2.5">Statut</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(runData.results || []).map((r, i) => (
                  <tr key={i} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5">
                      <div className="font-mono font-medium text-slate-800">{r.test_name}</div>
                      {r.error_message && (
                        <div className="mt-1 max-w-md truncate text-[11px] text-rose-600">
                          {r.error_message}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      {r.method && <MethodBadge method={r.method} size="xs" />}{' '}
                      <span className="font-mono text-[11px]">{r.endpoint || '—'}</span>
                    </td>
                    <td className="px-4 py-2.5">
                      {r.category ? <CategoryBadge category={r.category} /> : '—'}
                    </td>
                    <td className="px-4 py-2.5 font-mono">{r.status_code ?? '—'}</td>
                    <td className="px-4 py-2.5 text-slate-500">
                      {r.response_time_ms != null ? `${r.response_time_ms} ms` : '—'}
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={r.outcome} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
