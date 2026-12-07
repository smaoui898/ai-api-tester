import { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, ShieldCheck } from 'lucide-react'
import { reportsApi } from '../api/client'

export function QualityScorePage({ spec }) {
  const [scoreData, setScoreData] = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!spec?.id) return
    setLoading(true)
    reportsApi
      .qualityScore(spec.id)
      .then(({ data }) => setScoreData(data))
      .finally(() => setLoading(false))
  }, [spec?.id])

  if (!spec) {
    return (
      <div className="p-10 text-center text-xs text-slate-400">
        Importez une spécification OpenAPI pour évaluer son API Quality Score.
      </div>
    )
  }

  if (loading || !scoreData) {
    return <div className="p-8 text-center text-xs text-slate-500">Calcul du score...</div>
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-2xs">
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-50 text-2xl font-extrabold text-indigo-700 ring-1 ring-indigo-200">
            {scoreData.overall_score}
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">
              API Quality Score — {spec.title}
            </h1>
            <p className="text-xs text-slate-500">
              Évaluation déterministe basée sur des règles OpenAPI (indépendante de l&apos;IA).
            </p>
          </div>
        </div>
        <ShieldCheck className="h-8 w-8 text-indigo-600" />
      </div>

      {/* Category Breakdown */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {(scoreData.categories || []).map((cat) => (
          <div key={cat.name} className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-800">{cat.name}</span>
              <span className="font-mono text-xs font-bold text-indigo-600">
                {cat.score}/{cat.max_score}
              </span>
            </div>
            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-indigo-600"
                style={{ width: `${Math.round((cat.score / cat.max_score) * 100)}%` }}
              />
            </div>
            <p className="mt-2 text-[11px] text-slate-500">{cat.summary}</p>
          </div>
        ))}
      </div>

      {/* Issues & Suggestions */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
        <h2 className="mb-3 text-sm font-bold text-slate-900">
          Problèmes détectés &amp; Suggestions ({scoreData.issues?.length || 0})
        </h2>
        {(!scoreData.issues || scoreData.issues.length === 0) ? (
          <div className="flex items-center gap-2 text-xs text-emerald-700">
            <CheckCircle2 className="h-4 w-4" /> Aucun problème structurel majeur détecté.
          </div>
        ) : (
          <div className="space-y-2.5">
            {scoreData.issues.map((issue, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-amber-200 bg-amber-50/50 p-3 text-xs"
              >
                <div className="flex items-center gap-2 font-semibold text-amber-900">
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
                  [{issue.category}] {issue.message}
                </div>
                <p className="mt-1 text-[11px] text-slate-600">
                  <strong>Suggestion :</strong> {issue.suggestion}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
