import { useEffect, useState } from 'react'
import { SidebarSpecs } from '../components/SidebarSpecs'
import { RequestRunner } from '../components/RequestRunner'
import { ScenariosPanel } from '../components/ScenariosPanel'
import { executionsApi, scenariosApi, suitesApi } from '../api/client'

export function WorkspacePage({ spec, provider, onOpenImport, onToast }) {
  const [selectedEndpoint, setSelectedEndpoint] = useState(null)
  const [scenarios, setScenarios] = useState([])
  const [generating, setGenerating] = useState(false)
  const [running, setRunning] = useState(false)

  useEffect(() => {
    if (spec?.endpoints?.length && !selectedEndpoint) {
      setSelectedEndpoint(spec.endpoints[0])
    }
  }, [spec])

  const loadScenarios = async (ep) => {
    if (!spec?.id || !ep) {
      setScenarios([])
      return
    }
    try {
      const key = `${ep.method} ${ep.path}`
      const { data } = await scenariosApi.list(spec.id, key)
      setScenarios(data.items || [])
    } catch {
      setScenarios([])
    }
  }

  useEffect(() => {
    loadScenarios(selectedEndpoint)
  }, [spec?.id, selectedEndpoint])

  const handleGenerate = async () => {
    if (!spec?.id || !selectedEndpoint) return
    setGenerating(true)
    try {
      await scenariosApi.generate({
        spec_id: spec.id,
        endpoints: [`${selectedEndpoint.method} ${selectedEndpoint.path}`],
        provider,
      })
      await loadScenarios(selectedEndpoint)
      onToast?.('Scénarios générés avec succès.', 'success')
    } catch (err) {
      onToast?.(err.message, 'error')
    } finally {
      setGenerating(false)
    }
  }

  const handleToggleSelect = async (id, selected) => {
    try {
      await scenariosApi.toggleSelect(id, selected)
      setScenarios((prev) => prev.map((s) => (s.id === id ? { ...s, selected } : s)))
    } catch (err) {
      onToast?.(err.message, 'error')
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

  const handleRunEndpoint = async () => {
    if (!spec?.id || !selectedEndpoint) return
    setRunning(true)
    try {
      await suitesApi.generate({ spec_id: spec.id })
      const { data } = await executionsApi.run({
        spec_id: spec.id,
        endpoint_filter: `${selectedEndpoint.method} ${selectedEndpoint.path}`,
      })
      onToast?.(`Exécution lancée (Run #${data.run_id}).`, 'success')
    } catch (err) {
      onToast?.(err.message, 'error')
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="grid h-[calc(100vh-88px)] grid-cols-1 lg:grid-cols-12">
      <div className="h-full overflow-hidden lg:col-span-3">
        <SidebarSpecs
          spec={spec}
          selectedEndpoint={selectedEndpoint}
          onSelectEndpoint={setSelectedEndpoint}
          onOpenImport={onOpenImport}
        />
      </div>

      <div className="h-full overflow-hidden lg:col-span-5">
        <RequestRunner spec={spec} endpoint={selectedEndpoint} />
      </div>

      <div className="h-full overflow-hidden lg:col-span-4">
        <ScenariosPanel
          endpoint={selectedEndpoint}
          scenarios={scenarios}
          generating={generating}
          running={running}
          onGenerate={handleGenerate}
          onToggleSelect={handleToggleSelect}
          onDelete={handleDelete}
          onRunEndpoint={handleRunEndpoint}
        />
      </div>
    </div>
  )
}
