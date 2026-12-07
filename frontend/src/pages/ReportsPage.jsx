import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import { reportsApi, suitesApi } from '../api/client'
import { MethodBadge } from '../components/MethodBadge'

export function ReportsPage({ selectedRunId }) {
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    const req = selectedRunId ? reportsApi.byRun(selectedRunId) : reportsApi.latest()
    req
      .then(({ data }) => setReport(data))
      .catch(() => setReport(null))
      .finally(() => setLoading(false))
  }, [selectedRunId])

  if (loading) return <div className="p-8 text-center text-xs text-slate-500">Chargement...</div>
  if (!report) {
    return (
      <div className="p-10 text-center text-xs text-slate-400">
        Aucun rapport disponible. Exécutez d&apos;abord une suite de tests.
      </div>
    )
  }

  const runId = report.run_id || 'latest'

  return (
    <div className="mx-auto max-w-7xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Reports — {report.api_title}</h1>
          <p className="text-xs text-slate-500">
            Couverture : {report.endpoint_coverage_pct}% • Valid Test Rate :{' '}
            {report.valid_tests_pct}% • Conformité : {report.contract_compliance_pct}%
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {['json', 'html', 'pdf'].map((fmt) => (
            <a
              key={fmt}
              href={reportsApi.exportUrl(runId, fmt)}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold uppercase text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" />
              {fmt}
            </a>
          ))}
          <a
            href={suitesApi.downloadZipUrl()}
            className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Download className="h-3.5 w-3.5" />
            Pytest (.zip)
          </a>
        </div>
      </div>

      {/* Discrepancies */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
        <h2 className="mb-3 text-sm font-bold text-slate-800">
          Écarts HTTP &amp; Schémas ({report.discrepancies?.length || 0})
        </h2>
        {(!report.discrepancies || report.discrepancies.length === 0) ? (
          <p className="text-xs text-emerald-600">Aucun écart détecté avec le contrat OpenAPI.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-3 py-2">Endpoint</th>
                  <th className="px-3 py-2">Test</th>
                  <th className="px-3 py-2">Type</th>
                  <th className="px-3 py-2">Détails</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.discrepancies.map((d, i) => (
                  <tr key={i}>
                    <td className="px-3 py-2 font-mono">
                      {d.method} {d.endpoint}
                    </td>
                    <td className="px-3 py-2 font-mono">{d.test_name}</td>
                    <td className="px-3 py-2 text-rose-600">{d.issue_type}</td>
                    <td className="px-3 py-2 text-slate-600">{d.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Endpoint Coverage */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
        <h2 className="mb-3 text-sm font-bold text-slate-800">Couverture par Endpoint</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Méthode</th>
                <th className="px-3 py-2">Endpoint</th>
                <th className="px-3 py-2">Statut</th>
                <th className="px-3 py-2">Tests</th>
                <th className="px-3 py-2">Catégories</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(report.endpoint_coverage || []).map((ep, i) => (
                <tr key={i}>
                  <td className="px-3 py-2">
                    <MethodBadge method={ep.method} size="xs" />
                  </td>
                  <td className="px-3 py-2 font-mono">{ep.path}</td>
                  <td className="px-3 py-2">
                    {ep.tested ? (
                      <span className="font-semibold text-emerald-600">Testé</span>
                    ) : (
                      <span className="text-slate-400">Non testé</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    {ep.tests_total} ({ep.tests_passed} OK / {ep.tests_failed} KO)
                  </td>
                  <td className="px-3 py-2 text-slate-500">
                    {(ep.categories_covered || []).join(', ') || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
