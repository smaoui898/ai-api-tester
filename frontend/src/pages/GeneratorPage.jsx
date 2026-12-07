import { useEffect, useState } from 'react'
import { Loader2, Sparkles, Trash2 } from 'lucide-react'
import { scenariosApi } from '../api/client'
import { CategoryBadge, MethodBadge } from '../components/MethodBadge'

export function GeneratorPage({ spec, provider, onToast }) {
  const [limit, setLimit] = useState(5)
  const [pathFilter, setPathFilter] = useState('')
  const [scenarios, setScenarios] = useState([])
  const [loading, setLoading] = useState(false)
  const [generating, setGenerating] = useState(false)

  const loadAll = async () => {
    if (!spec?.id) return
    setLoading(true)
    try {
      const { data } = await scenariosApi.list(spec.id)
      setScenarios(data.items || [])
    } catch (err) {
      onToast?.(err.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [spec?.id])

  const handleGenerate = async () => {
    if (!spec?.id) return
    setGenerating(true)
    try {
      await scenariosApi.generate({
        spec_id: spec.id,
        limit: Number(limit),
        path_filter: pathFilter.trim() || null,
        provider,
      })
      await loadAll()
      onToast?.('Scénarios générés avec succès.', 'success')
    } catch (err) {
      onToast?.(err.message, 'error')
    } finally {
      setGenerating(false)
    }
  }

  const handleDelete = async (id) => {
    try {
      await scenariosApi.remove(id)
      setScenarios((prev) => prev.filter((s) => s.id !== id))
    } catch (err) {
      onToast?.(err.message, 'error')
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-5 p-6">
      <div className="flex flex-wrap items-end justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
        <div>
          <h1 className="text-lg font-bold text-slate-900">AI Test Generator</h1>
          <p className="text-xs text-slate-500">
            Générez des scénarios Happy Path, Boundary, Negative et Security (mode IA ou
            déterministe).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={pathFilter}
            onChange={(e) => setPathFilter(e.target.value)}
            placeholder="Filtre path (ex: /api/societes)"
            className="rounded-md border border-slate-200 px-3 py-1.5 text-xs outline-none focus:border-indigo-500"
          />
          <input
            type="number"
            min={0}
            value={limit}
            onChange={(e) => setLimit(e.target.value)}
            title="0 = tous les endpoints"
            className="w-20 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs outline-none"
          />
          <button
            onClick={handleGenerate}
            disabled={!spec?.id || generating}
            className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {generating ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" />
            )}
            Générer ({limit === 0 || limit === '0' ? 'Tous' : `Max ${limit}`})
          </button>
        </div>
      </div>

      {loading ? (
        <div className="p-8 text-center text-xs text-slate-500">Chargement des scénarios...</div>
      ) : scenarios.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-200 bg-white p-10 text-center text-xs text-slate-400">
          Aucun scénario enregistré pour cette spécification.
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xs">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Endpoint</th>
                <th className="px-4 py-2.5">Nom</th>
                <th className="px-4 py-2.5">Catégorie</th>
                <th className="px-4 py-2.5">Attendu</th>
                <th className="px-4 py-2.5">Description</th>
                <th className="px-4 py-2.5">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {scenarios.map((sc) => (
                <tr key={sc.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-2">
                      <MethodBadge method={sc.method} size="xs" />
                      <span className="font-mono text-[11px]">{sc.path}</span>
                    </div>
                  </td>
                  <td className="px-4 py-2.5 font-mono font-medium text-slate-800">{sc.name}</td>
                  <td className="px-4 py-2.5">
                    <CategoryBadge category={sc.category} />
                  </td>
                  <td className="px-4 py-2.5 font-mono">HTTP {sc.expected_status}</td>
                  <td className="max-w-xs truncate px-4 py-2.5 text-slate-500">{sc.description}</td>
                  <td className="px-4 py-2.5">
                    <button
                      onClick={() => handleDelete(sc.id)}
                      className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
