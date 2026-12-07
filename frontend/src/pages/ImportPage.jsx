import { useState } from 'react'
import { CheckCircle2, FileJson, Globe, Loader2, Upload } from 'lucide-react'
import { specsApi } from '../api/client'

export function ImportPage({ onSpecLoaded, onNavigateWorkspace }) {
  const [url, setUrl] = useState('http://localhost:8080/v3/api-docs')
  const [baseUrl, setBaseUrl] = useState('')
  const [file, setFile] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const handleImportUrl = async (e) => {
    e.preventDefault()
    if (!url.trim()) return
    setLoading(true)
    setError(null)
    try {
      const { data } = await specsApi.importUrl({
        openapi_url: url.trim(),
        base_url: baseUrl.trim() || null,
      })
      setResult(data)
      onSpecLoaded?.(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleImportFile = async (e) => {
    e.preventDefault()
    if (!file) return
    setLoading(true)
    setError(null)
    try {
      const fd = new FormData()
      fd.append('file', file)
      if (baseUrl.trim()) fd.append('base_url', baseUrl.trim())
      const { data } = await specsApi.importFile(fd)
      setResult(data)
      onSpecLoaded?.(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Importation OpenAPI / Swagger</h1>
        <p className="mt-1 text-sm text-slate-500">
          Importez une spécification OpenAPI 3.x ou Swagger 2.0 (JSON ou YAML) depuis une URL ou un
          fichier local.
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Import URL */}
        <form
          onSubmit={handleImportUrl}
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs"
        >
          <div className="mb-4 flex items-center gap-2">
            <Globe className="h-5 w-5 text-indigo-600" />
            <h2 className="text-sm font-bold text-slate-900">Importer depuis une URL</h2>
          </div>

          <label className="block text-xs font-medium text-slate-700">URL OpenAPI / Swagger</label>
          <input
            type="url"
            required
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://petstore.swagger.io/v2/swagger.json"
            className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
          />

          <div className="mt-2 flex flex-wrap gap-1.5">
            {[
              { label: 'Inno (Local)', u: 'http://localhost:8080/v3/api-docs' },
              { label: 'Petstore v2', u: 'https://petstore.swagger.io/v2/swagger.json' },
              { label: 'Petstore v3', u: 'https://petstore3.swagger.io/api/v3/openapi.json' },
            ].map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => setUrl(p.u)}
                className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600 hover:bg-slate-100"
              >
                {p.label}
              </button>
            ))}
          </div>

          <label className="mt-4 block text-xs font-medium text-slate-700">
            Base URL (optionnel)
          </label>
          <input
            type="text"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="http://localhost:8080"
            className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
          />

          <button
            type="submit"
            disabled={loading}
            className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-md bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Globe className="h-4 w-4" />}
            Analyser l&apos;URL
          </button>
        </form>

        {/* Import File */}
        <form
          onSubmit={handleImportFile}
          className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-2xs"
        >
          <div>
            <div className="mb-4 flex items-center gap-2">
              <FileJson className="h-5 w-5 text-indigo-600" />
              <h2 className="text-sm font-bold text-slate-900">Importer un fichier JSON / YAML</h2>
            </div>

            <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-200 bg-slate-50 p-6 text-center hover:border-indigo-300 hover:bg-indigo-50/30">
              <Upload className="mb-2 h-7 w-7 text-slate-400" />
              <span className="text-xs font-medium text-slate-700">
                {file ? file.name : 'Choisir un fichier .json, .yaml ou .yml'}
              </span>
              <input
                type="file"
                accept=".json,.yaml,.yml"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>
          </div>

          <button
            type="submit"
            disabled={!file || loading}
            className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-md border border-slate-200 bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
          >
            <Upload className="h-4 w-4" />
            Importer et analyser le fichier
          </button>
        </form>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-xs text-rose-700">
          <strong>Erreur d&apos;importation :</strong> {error}
        </div>
      )}

      {result && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-5 w-5 text-emerald-600" />
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  {result.title} (v{result.version})
                </h3>
                <p className="text-xs text-slate-600">
                  {result.endpoints?.length || 0} endpoints extraits • Base URL :{' '}
                  {result.base_url || '—'}
                </p>
              </div>
            </div>
            <button
              onClick={onNavigateWorkspace}
              className="rounded-md bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
            >
              Ouvrir dans le Workspace
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
