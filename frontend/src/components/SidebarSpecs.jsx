import { useMemo, useState } from 'react'
import { ChevronDown, ChevronRight, FolderOpen, Search, Upload } from 'lucide-react'
import { MethodBadge } from './MethodBadge'

export function SidebarSpecs({ spec, selectedEndpoint, onSelectEndpoint, onOpenImport }) {
  const [search, setSearch] = useState('')
  const [collapsedTags, setCollapsedTags] = useState({})

  const grouped = useMemo(() => {
    if (!spec?.endpoints) return []
    const q = search.trim().toLowerCase()
    const byTag = {}
    for (const ep of spec.endpoints) {
      if (
        q &&
        !ep.path.toLowerCase().includes(q) &&
        !ep.method.toLowerCase().includes(q) &&
        !(ep.summary || '').toLowerCase().includes(q)
      ) {
        continue
      }
      const tags = ep.tags?.length ? ep.tags : ['Default']
      for (const tag of tags) {
        if (!byTag[tag]) byTag[tag] = []
        byTag[tag].push(ep)
      }
    }
    return Object.entries(byTag).sort(([a], [b]) => a.localeCompare(b))
  }, [spec, search])

  const totalTags = useMemo(() => {
    if (!spec?.endpoints) return 0
    const s = new Set()
    spec.endpoints.forEach((e) => (e.tags?.length ? e.tags : ['Default']).forEach((t) => s.add(t)))
    return s.size
  }, [spec])

  const toggleTag = (tag) => setCollapsedTags((prev) => ({ ...prev, [tag]: !prev[tag] }))

  if (!spec) {
    return (
      <aside className="flex h-full flex-col items-center justify-center border-r border-slate-200 bg-white p-6 text-center">
        <FolderOpen className="mb-3 h-10 w-10 text-slate-300" />
        <p className="text-sm font-semibold text-slate-700">Aucune spécification chargée</p>
        <p className="mt-1 text-xs text-slate-500">
          Importez un fichier OpenAPI JSON/YAML ou une URL Swagger.
        </p>
        <button
          onClick={onOpenImport}
          className="mt-4 inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
        >
          <Upload className="h-3.5 w-3.5" />
          Importer OpenAPI
        </button>
      </aside>
    )
  }

  return (
    <aside className="flex h-full flex-col border-r border-slate-200 bg-white">
      {/* Spec Metadata */}
      <div className="border-b border-slate-200 p-3.5">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-slate-900">{spec.title}</h2>
            <p className="text-[11px] text-slate-500">
              v{spec.version} • {spec.base_url || 'URL non définie'}
            </p>
          </div>
          <button
            onClick={onOpenImport}
            title="Importer une autre spec"
            className="rounded border border-slate-200 p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
          >
            <Upload className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="mt-2.5 grid grid-cols-2 gap-2">
          <div className="rounded border border-slate-100 bg-slate-50 px-2 py-1">
            <div className="text-[10px] text-slate-500">Endpoints</div>
            <div className="text-xs font-bold text-slate-800">{spec.endpoints?.length || 0}</div>
          </div>
          <div className="rounded border border-slate-100 bg-slate-50 px-2 py-1">
            <div className="text-[10px] text-slate-500">Tags</div>
            <div className="text-xs font-bold text-slate-800">{totalTags}</div>
          </div>
        </div>

        {/* Search */}
        <div className="relative mt-2.5">
          <Search className="absolute top-2 left-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filtrer les endpoints..."
            className="w-full rounded-md border border-slate-200 bg-slate-50 py-1.5 pr-2.5 pl-8 text-xs text-slate-800 outline-none focus:border-indigo-500 focus:bg-white"
          />
        </div>
      </div>

      {/* Grouped Endpoints */}
      <div className="flex-1 overflow-y-auto p-2">
        {grouped.map(([tag, endpoints]) => {
          const collapsed = !!collapsedTags[tag]
          return (
            <div key={tag} className="mb-2">
              <button
                onClick={() => toggleTag(tag)}
                className="flex w-full items-center justify-between rounded px-2 py-1 text-left text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                <span className="flex items-center gap-1">
                  {collapsed ? (
                    <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
                  )}
                  {tag}
                </span>
                <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500">
                  {endpoints.length}
                </span>
              </button>

              {!collapsed && (
                <div className="mt-0.5 space-y-0.5 pl-2">
                  {endpoints.map((ep) => {
                    const isSelected =
                      selectedEndpoint?.method === ep.method && selectedEndpoint?.path === ep.path
                    return (
                      <button
                        key={`${ep.method}-${ep.path}`}
                        onClick={() => onSelectEndpoint(ep)}
                        className={`flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-xs transition-colors ${
                          isSelected
                            ? 'bg-indigo-50 font-medium text-indigo-800 ring-1 ring-indigo-200'
                            : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                        }`}
                      >
                        <MethodBadge method={ep.method} size="xs" />
                        <span className="truncate font-mono text-[11px]">{ep.path}</span>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </aside>
  )
}
