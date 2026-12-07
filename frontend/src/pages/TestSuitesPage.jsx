import { useEffect, useState } from 'react'
import { Download, FileCode2, RefreshCw } from 'lucide-react'
import { suitesApi } from '../api/client'

export function TestSuitesPage({ spec, onToast }) {
  const [files, setFiles] = useState([])
  const [selectedFile, setSelectedFile] = useState(null)
  const [code, setCode] = useState('')
  const [generating, setGenerating] = useState(false)

  const loadFiles = async () => {
    try {
      const { data } = await suitesApi.list()
      const list = data.files || []
      setFiles(list)
      if (list.length && !selectedFile) {
        openFile(list[0].name)
      }
    } catch (err) {
      onToast?.(err.message, 'error')
    }
  }

  useEffect(() => {
    loadFiles()
  }, [])

  const openFile = async (name) => {
    setSelectedFile(name)
    try {
      const { data } = await suitesApi.getFile(name)
      setCode(data.content || '')
    } catch (err) {
      setCode(`# Erreur : ${err.message}`)
    }
  }

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      await suitesApi.generate({ spec_id: spec?.id || null })
      await loadFiles()
      onToast?.('Suite pytest générée avec succès.', 'success')
    } catch (err) {
      onToast?.(err.message, 'error')
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Test Suites (Pytest)</h1>
          <p className="text-xs text-slate-500">
            Fichiers Python générés de manière déterministe depuis vos scénarios.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleGenerate}
            disabled={generating}
            className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${generating ? 'animate-spin' : ''}`} />
            Générer la suite
          </button>
          <a
            href={suitesApi.downloadZipUrl()}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" />
            Télécharger (.zip)
          </a>
        </div>
      </div>

      <div className="grid h-[70vh] grid-cols-1 overflow-hidden rounded-xl border border-slate-200 bg-white lg:grid-cols-12">
        <div className="border-r border-slate-200 bg-slate-50 p-3 lg:col-span-3">
          <div className="mb-2 text-[11px] font-bold uppercase text-slate-500">
            generated_tests/ ({files.length})
          </div>
          <div className="space-y-1">
            {files.map((f) => (
              <button
                key={f.name}
                onClick={() => openFile(f.name)}
                className={`flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-left text-xs ${
                  selectedFile === f.name
                    ? 'bg-indigo-50 font-semibold text-indigo-700'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                <span className="flex items-center gap-1.5 truncate font-mono">
                  <FileCode2 className="h-3.5 w-3.5 shrink-0" />
                  {f.name}
                </span>
                <span className="text-[10px] text-slate-400">{f.size_bytes}o</span>
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-auto bg-slate-900 p-4 lg:col-span-9">
          <pre className="text-xs leading-relaxed text-slate-100">
            {code || '# Sélectionnez un fichier pour afficher son code pytest.'}
          </pre>
        </div>
      </div>
    </div>
  )
}
