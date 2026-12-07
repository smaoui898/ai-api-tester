const METHOD_STYLES = {
  GET: 'bg-sky-50 text-sky-700 border-sky-200',
  POST: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  PUT: 'bg-amber-50 text-amber-700 border-amber-200',
  PATCH: 'bg-violet-50 text-violet-700 border-violet-200',
  DELETE: 'bg-rose-50 text-rose-700 border-rose-200',
}

export function MethodBadge({ method = 'GET', size = 'sm' }) {
  const m = method.toUpperCase()
  const cls = METHOD_STYLES[m] || 'bg-slate-100 text-slate-700 border-slate-200'
  const sizing = size === 'xs' ? 'px-1.5 py-0.5 text-[10px]' : 'px-2 py-0.5 text-xs'
  return (
    <span className={`inline-flex items-center justify-center rounded border font-mono font-semibold ${sizing} ${cls}`}>
      {m}
    </span>
  )
}

const CATEGORY_STYLES = {
  positive: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  boundary: 'bg-amber-50 text-amber-700 border-amber-200',
  negative: 'bg-rose-50 text-rose-700 border-rose-200',
  security: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  schema: 'bg-cyan-50 text-cyan-700 border-cyan-200',
}

const CATEGORY_LABELS = {
  positive: 'Happy Path',
  boundary: 'Boundary',
  negative: 'Negative',
  security: 'Auth',
  schema: 'Schema',
}

export function CategoryBadge({ category }) {
  const cls = CATEGORY_STYLES[category] || 'bg-slate-100 text-slate-700 border-slate-200'
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${cls}`}>
      {CATEGORY_LABELS[category] || category}
    </span>
  )
}

export function StatusBadge({ status }) {
  const s = (status || '').toUpperCase()
  const map = {
    PASSED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    FAILED: 'bg-rose-50 text-rose-700 border-rose-200',
    SKIPPED: 'bg-amber-50 text-amber-700 border-amber-200',
    ERROR: 'bg-red-100 text-red-800 border-red-300',
    RUNNING: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    PENDING: 'bg-slate-100 text-slate-600 border-slate-200',
  }
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold ${map[s] || map.PENDING}`}>
      {s || 'PENDING'}
    </span>
  )
}
