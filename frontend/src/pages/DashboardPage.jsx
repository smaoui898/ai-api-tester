import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Activity, CheckCircle2, Layers, ShieldCheck } from 'lucide-react'
import { executionsApi, reportsApi } from '../api/client'

export function DashboardPage() {
  const [metrics, setMetrics] = useState(null)
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      try {
        const [repRes, histRes] = await Promise.all([
          reportsApi.latest().catch(() => ({ data: null })),
          executionsApi.history().catch(() => ({ data: { items: [] } })),
        ])
        setMetrics(repRes.data)
        setHistory(histRes.data?.items || [])
      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  if (loading) {
    return <div className="p-8 text-center text-sm text-slate-500">Chargement du dashboard...</div>
  }

  if (error) {
    return <div className="p-8 text-sm text-rose-600">Erreur : {error}</div>
  }

  if (!metrics) {
    return (
      <div className="mx-auto max-w-2xl p-10 text-center">
        <Activity className="mx-auto mb-3 h-10 w-10 text-slate-300" />
        <h2 className="text-base font-bold text-slate-800">Aucune exécution enregistrée</h2>
        <p className="mt-1 text-xs text-slate-500">
          Importez une spécification OpenAPI, générez des tests et lancez une exécution pour
          afficher les métriques réelles.
        </p>
      </div>
    )
  }

  const passFailData = [
    { name: 'Passed', value: metrics.passed, color: '#10b981' },
    { name: 'Failed', value: metrics.failed, color: '#ef4444' },
    { name: 'Skipped', value: metrics.skipped, color: '#f59e0b' },
  ].filter((d) => d.value > 0)

  const categoryData = Object.entries(metrics.by_category || {}).map(([name, s]) => ({
    name,
    passed: s.passed,
    failed: s.failed,
    skipped: s.skipped,
  }))

  const coverageData = [
    { name: 'Testés', value: metrics.tested_endpoints, color: '#4f46e5' },
    { name: 'Non testés', value: metrics.untested_endpoints, color: '#e2e8f0' },
  ]

  const kpis = [
    {
      label: 'Endpoint Coverage',
      value: `${metrics.endpoint_coverage_pct}%`,
      sub: `${metrics.tested_endpoints} / ${metrics.total_openapi_endpoints} endpoints`,
      icon: Layers,
      color: 'text-indigo-600',
    },
    {
      label: 'Valid Test Rate',
      value: `${metrics.valid_tests_pct}%`,
      sub: `${metrics.passed} passed / ${metrics.total_tests} total`,
      icon: CheckCircle2,
      color: 'text-emerald-600',
    },
    {
      label: 'Schema Validation Rate',
      value: `${metrics.contract_compliance_pct}%`,
      sub: `${metrics.schema_compliant_count} / ${metrics.schemas_validated} schémas`,
      icon: ShieldCheck,
      color: 'text-sky-600',
    },
    {
      label: 'Latence moyenne',
      value: `${metrics.avg_response_time_ms} ms`,
      sub: `Max : ${metrics.max_response_time_ms} ms`,
      icon: Activity,
      color: 'text-amber-600',
    },
  ]

  return (
    <div className="mx-auto max-w-7xl space-y-6 p-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          Dashboard — {metrics.api_title} (v{metrics.api_version})
        </h1>
        <p className="text-xs text-slate-500">
          Cible : {metrics.api_base_url} • Dernier rapport : {metrics.generated_at}
        </p>
      </div>

      {/* KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpis.map((k) => {
          const Icon = k.icon
          return (
            <div key={k.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{k.label}</span>
                <Icon className={`h-4 w-4 ${k.color}`} />
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{k.value}</div>
              <div className="mt-1 text-[11px] text-slate-500">{k.sub}</div>
            </div>
          )
        })}
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <h3 className="mb-3 text-xs font-bold uppercase text-slate-600">
            Tests Passed vs Failed
          </h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={passFailData} dataKey="value" nameKey="name" innerRadius={45} outerRadius={75}>
                  {passFailData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <h3 className="mb-3 text-xs font-bold uppercase text-slate-600">
            Tests par catégorie
          </h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categoryData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="passed" stackId="a" fill="#10b981" />
                <Bar dataKey="failed" stackId="a" fill="#ef4444" />
                <Bar dataKey="skipped" stackId="a" fill="#f59e0b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <h3 className="mb-3 text-xs font-bold uppercase text-slate-600">
            Couverture des endpoints
          </h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={coverageData} dataKey="value" nameKey="name" innerRadius={45} outerRadius={75}>
                  {coverageData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* History Trend */}
      {history.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <h3 className="mb-3 text-xs font-bold uppercase text-slate-600">
            Historique des exécutions
          </h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={history.slice(0, 10).reverse()}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="created_at_short" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="passed" fill="#10b981" name="Passed" />
                <Bar dataKey="failed" fill="#ef4444" name="Failed" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  )
}
