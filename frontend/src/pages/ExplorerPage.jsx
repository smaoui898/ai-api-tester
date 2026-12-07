import { useMemo, useState } from 'react'
import { Lock, Search } from 'lucide-react'
import { MethodBadge } from '../components/MethodBadge'

export function ExplorerPage({ spec, onOpenInWorkspace }) {
  const [query, setQuery] = useState('')
  const [methodFilter, setMethodFilter] = useState('ALL')

  const filtered = useMemo(() => {
    if (!spec?.endpoints) return []
    const q = query.trim().toLowerCase()
    return spec.endpoints.filter((ep) => {
      if (methodFilter !== 'ALL' && ep.method !== methodFilter) return false
      if (!q) return true
      return (
        ep.path.toLowerCase().includes(q) ||
        (ep.summary || '').toLowerCase().includes(q) ||
        (ep.tags || []).some((t) => t.toLowerCase().includes(q))
      )
    })
  }, [spec, query, methodFilter])

  if (!spec) {
    return (
      <div className="p-10 text-center text-sm text-slate-500">
        Importez d&apos;abord une spécification OpenAPI.
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Endpoint Explorer</h1>
          <p className="text-xs text-slate-500">
            {filtered.length} endpoint(s) affichés sur {spec.endpoints.length}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="absolute top-2 left-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Rechercher path, tag, résumé..."
              className="rounded-md border border-slate-200 bg-white py-1.5 pr-3 pl-8 text-xs outline-none focus:border-indigo-500"
            />
          </div>
          <select
            value={methodFilter}
            onChange={(e) => setMethodFilter(e.target.value)}
            className="rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs outline-none"
          >
            {['ALL', 'GET', 'POST', 'PUT', 'PATCH', 'DELETE'].map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xs">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-2.5">Méthode</th>
              <th className="px-4 py-2.5">Path</th>
              <th className="px-4 py-2.5">Tags</th>
              <th className="px-4 py-2.5">Paramètres</th>
              <th className="px-4 py-2.5">Statuts</th>
              <th className="px-4 py-2.5">Auth</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.map((ep) => (
              <tr
                key={`${ep.method}-${ep.path}`}
                onClick={onOpenInWorkspace}
                className="cursor-pointer hover:bg-slate-50"
              >
                <td className="px-4 py-2.5">
                  <MethodBadge method={ep.method} size="xs" />
                </td>
                <td className="px-4 py-2.5 font-mono font-medium text-slate-800">{ep.path}</td>
                <td className="px-4 py-2.5 text-slate-500">{(ep.tags || []).join(', ') || '—'}</td>
                <td className="px-4 py-2.5 text-slate-500">{ep.parameters?.length || 0}</td>
                <td className="px-4 py-2.5 font-mono text-slate-600">
                  {(ep.expected_statuses || []).join(', ') || '—'}
                </td>
                <td className="px-4 py-2.5">
                  {ep.is_authenticated ? (
                    <Lock className="h-3.5 w-3.5 text-amber-600" />
                  ) : (
                    <span className="text-slate-400">Public</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
