import { useState } from 'react'
import { CheckSquare, Code2, Play, Sparkles, Square, Trash2 } from 'lucide-react'
import { CategoryBadge, StatusBadge } from './MethodBadge'

export function ScenariosPanel({
  endpoint,
  scenarios,
  generating,
  onGenerate,
  onToggleSelect,
  onDelete,
  onRunEndpoint,
  running,
}) {
  const [expandedId, setExpandedId] = useState(null)

  return (
    <aside className="flex h-full flex-col border-l border-slate-200 bg-slate-50/40">
      <div className="border-b border-slate-200 bg-white p-3.5">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-700">
              Scénarios &amp; Tests IA
            </h3>
            <p className="text-[11px] text-slate-500">
              {scenarios.length} scénario(s) pour cet endpoint
            </p>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              onClick={onGenerate}
              disabled={!endpoint || generating}
              className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {generating ? 'Génération...' : 'Générer'}
            </button>
            <button
              onClick={onRunEndpoint}
              disabled={!endpoint || scenarios.length === 0 || running}
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5 text-emerald-600" />
              {running ? 'Run...' : 'Exécuter'}
            </button>
          </div>
        </div>
      </div>

      <div className="flex-1 space-y-2 overflow-y-auto p-3">
        {!endpoint && (
          <p className="py-10 text-center text-xs text-slate-400">
            Sélectionnez un endpoint pour voir ou générer ses scénarios.
          </p>
        )}

        {endpoint && scenarios.length === 0 && !generating && (
          <div className="rounded-lg border border-dashed border-slate-200 bg-white p-6 text-center">
            <Sparkles className="mx-auto mb-2 h-6 w-6 text-indigo-400" />
            <p className="text-xs font-medium text-slate-700">Aucun scénario généré</p>
            <p className="mt-1 text-[11px] text-slate-500">
              Cliquez sur <strong>Générer</strong> pour créer des tests Happy Path, Boundary,
              Negative et Auth.
            </p>
          </div>
        )}

        {scenarios.map((sc) => {
          const isOpen = expandedId === sc.id
          return (
            <div
              key={sc.id}
              className="rounded-lg border border-slate-200 bg-white p-2.5 shadow-2xs transition"
            >
              <div className="flex items-start justify-between gap-2">
                <button
                  onClick={() => onToggleSelect(sc.id, !sc.selected)}
                  className="mt-0.5 text-slate-400 hover:text-indigo-600"
                  title={sc.selected ? 'Désélectionner' : 'Sélectionner'}
                >
                  {sc.selected ? (
                    <CheckSquare className="h-4 w-4 text-indigo-600" />
                  ) : (
                    <Square className="h-4 w-4" />
                  )}
                </button>

                <button
                  onClick={() => setExpandedId(isOpen ? null : sc.id)}
                  className="flex-1 text-left"
                >
                  <div className="flex flex-wrap items-center gap-1.5">
                    <CategoryBadge category={sc.category} />
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
                      HTTP {sc.expected_status}
                    </span>
                    {sc.last_status && <StatusBadge status={sc.last_status} />}
                  </div>
                  <div className="mt-1 font-mono text-xs font-semibold text-slate-800">
                    {sc.name}
                  </div>
                  {sc.description && (
                    <p className="mt-0.5 text-[11px] text-slate-500">{sc.description}</p>
                  )}
                </button>

                <button
                  onClick={() => onDelete(sc.id)}
                  className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  title="Supprimer ce scénario"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>

              {isOpen && (
                <div className="mt-2.5 space-y-2 border-t border-slate-100 pt-2 text-[11px]">
                  <div>
                    <span className="font-semibold text-slate-600">Paramètres / Body :</span>
                    <pre className="mt-1 max-h-32 overflow-auto rounded bg-slate-50 p-2 text-slate-700">
                      {JSON.stringify(
                        {
                          path_params: sc.path_params,
                          query_params: sc.query_params,
                          body: sc.body,
                          requires_auth: sc.requires_auth,
                        },
                        null,
                        2
                      )}
                    </pre>
                  </div>
                  {sc.pytest_code && (
                    <div>
                      <span className="inline-flex items-center gap-1 font-semibold text-slate-600">
                        <Code2 className="h-3 w-3" /> Code pytest généré :
                      </span>
                      <pre className="mt-1 max-h-40 overflow-auto rounded bg-slate-900 p-2 text-slate-100">
                        {sc.pytest_code}
                      </pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </aside>
  )
}
