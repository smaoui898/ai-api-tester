import { useEffect, useState } from 'react'
import { History } from 'lucide-react'
import { executionsApi } from '../api/client'
import { StatusBadge } from '../components/MethodBadge'

export function HistoryPage({ onSelectRun }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    executionsApi
      .history()
      .then(({ data }) => setItems(data.items || []))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Execution History</h1>
        <p className="text-xs text-slate-500">Historique complet des campagnes de tests exécutées.</p>
      </div>

      {loading ? (
        <div className="p-8 text-center text-xs text-slate-500">Chargement...</div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-200 bg-white p-10 text-center text-xs text-slate-400">
          <History className="mx-auto mb-2 h-8 w-8 text-slate-300" />
          Aucune exécution enregistrée.
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xs">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Date</th>
                <th className="px-4 py-2.5">API</th>
                <th className="px-4 py-2.5">Statut</th>
                <th className="px-4 py-2.5">Tests</th>
                <th className="px-4 py-2.5">Réussites</th>
                <th className="px-4 py-2.5">Échecs</th>
                <th className="px-4 py-2.5">Durée</th>
                <th className="px-4 py-2.5">Couverture</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((item) => (
                <tr
                  key={item.id}
                  onClick={() => onSelectRun?.(item.id)}
                  className="cursor-pointer hover:bg-slate-50"
                >
                  <td className="px-4 py-2.5 text-slate-600">{item.created_at}</td>
                  <td className="px-4 py-2.5 font-semibold text-slate-800">{item.api_title}</td>
                  <td className="px-4 py-2.5">
                    <StatusBadge status={item.status} />
                  </td>
                  <td className="px-4 py-2.5">{item.total_tests}</td>
                  <td className="px-4 py-2.5 font-semibold text-emerald-600">{item.passed}</td>
                  <td className="px-4 py-2.5 font-semibold text-rose-600">{item.failed}</td>
                  <td className="px-4 py-2.5 text-slate-500">{item.duration_ms} ms</td>
                  <td className="px-4 py-2.5 font-mono">{item.coverage_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
