import { useEffect, useState } from 'react'
import { CheckCircle2, KeyRound, PlugZap, Save } from 'lucide-react'
import { settingsApi } from '../api/client'

export function SettingsPage({ onToast }) {
  const [settings, setSettings] = useState(null)
  const [apiKeys, setApiKeys] = useState({ gemini: '', openrouter: '' })
  const [saving, setSaving] = useState(false)
  const [testResult, setTestResult] = useState({})

  const load = async () => {
    try {
      const { data } = await settingsApi.get()
      setSettings(data)
    } catch (err) {
      onToast?.(err.message, 'error')
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      await settingsApi.update({
        provider_order: settings.provider_order,
        ollama_base_url: settings.ollama_base_url,
        ollama_model: settings.ollama_model,
        api_keys: apiKeys,
        auth: settings.auth,
      })
      setApiKeys({ gemini: '', openrouter: '' })
      await load()
      onToast?.('Paramètres enregistrés (clés sécurisées côté backend).', 'success')
    } catch (err) {
      onToast?.(err.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  const handleTestProvider = async (provider) => {
    setTestResult((prev) => ({ ...prev, [provider]: 'Test en cours...' }))
    try {
      const { data } = await settingsApi.testProvider(provider)
      setTestResult((prev) => ({
        ...prev,
        [provider]: data.ok ? `OK (${data.detail})` : `Échec (${data.detail})`,
      }))
    } catch (err) {
      setTestResult((prev) => ({ ...prev, [provider]: `Erreur : ${err.message}` }))
    }
  }

  if (!settings) return <div className="p-8 text-center text-xs text-slate-500">Chargement...</div>

  return (
    <form onSubmit={handleSave} className="mx-auto max-w-4xl space-y-6 p-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Settings — Fournisseurs IA &amp; Auth</h1>
        <p className="text-xs text-slate-500">
          Les clés API sont stockées dans <code>.env</code> côté backend et ne sont jamais
          renvoyées en clair.
        </p>
      </div>

      {/* Providers */}
      <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
        <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <KeyRound className="h-4 w-4 text-indigo-600" /> Fournisseurs IA &amp; Fallback
        </h2>

        <div>
          <label className="block text-xs font-medium text-slate-700">
            Ordre de priorité (séparé par des virgules)
          </label>
          <input
            type="text"
            value={(settings.provider_order || []).join(', ')}
            onChange={(e) =>
              setSettings((s) => ({
                ...s,
                provider_order: e.target.value
                  .split(',')
                  .map((v) => v.trim())
                  .filter(Boolean),
              }))
            }
            className="mt-1 w-full rounded-md border border-slate-200 px-3 py-1.5 font-mono text-xs outline-none focus:border-indigo-500"
          />
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {['gemini', 'openrouter'].map((prov) => {
            const configured = settings.configured_keys?.[prov]
            return (
              <div key={prov} className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase text-slate-800">{prov}</span>
                  <span
                    className={`text-[11px] font-medium ${
                      configured ? 'text-emerald-600' : 'text-slate-400'
                    }`}
                  >
                    {configured ? 'Clé configurée' : 'Non configurée'}
                  </span>
                </div>
                <input
                  type="password"
                  value={apiKeys[prov]}
                  onChange={(e) => setApiKeys((k) => ({ ...k, [prov]: e.target.value }))}
                  placeholder="Saisir une nouvelle clé pour remplacer..."
                  className="mt-2 w-full rounded border border-slate-200 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-indigo-500"
                />
                <div className="mt-2 flex items-center justify-between">
                  <button
                    type="button"
                    onClick={() => handleTestProvider(prov)}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-indigo-600 hover:underline"
                  >
                    <PlugZap className="h-3 w-3" /> Tester la connexion
                  </button>
                  {testResult[prov] && (
                    <span className="text-[11px] text-slate-600">{testResult[prov]}</span>
                  )}
                </div>
              </div>
            )
          })}
        </div>

        <div className="grid gap-4 rounded-lg border border-slate-200 bg-slate-50 p-3.5 md:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-700">Ollama URL (local)</label>
            <input
              type="text"
              value={settings.ollama_base_url || ''}
              onChange={(e) => setSettings((s) => ({ ...s, ollama_base_url: e.target.value }))}
              className="mt-1 w-full rounded border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Modèle Ollama</label>
            <input
              type="text"
              value={settings.ollama_model || ''}
              onChange={(e) => setSettings((s) => ({ ...s, ollama_model: e.target.value }))}
              className="mt-1 w-full rounded border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
            />
          </div>
          <button
            type="button"
            onClick={() => handleTestProvider('ollama')}
            className="inline-flex items-center gap-1 text-[11px] font-medium text-indigo-600 hover:underline"
          >
            <PlugZap className="h-3 w-3" /> Tester Ollama
          </button>
          {testResult.ollama && <span className="text-[11px] text-slate-600">{testResult.ollama}</span>}
        </div>
      </div>

      {/* Target API Auth */}
      <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
        <h2 className="text-sm font-bold text-slate-900">Authentification de l&apos;API cible</h2>
        <div className="grid gap-3 md:grid-cols-3">
          <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={!!settings.auth?.enabled}
              onChange={(e) =>
                setSettings((s) => ({ ...s, auth: { ...s.auth, enabled: e.target.checked } }))
              }
            />
            Authentification active
          </label>
          <select
            value={settings.auth?.type || 'bearer'}
            onChange={(e) =>
              setSettings((s) => ({ ...s, auth: { ...s.auth, type: e.target.value } }))
            }
            className="rounded border border-slate-200 px-2.5 py-1.5 text-xs"
          >
            <option value="bearer">Bearer / JWT</option>
            <option value="api_key">API Key</option>
            <option value="basic">Basic Auth</option>
            <option value="oauth2">OAuth2</option>
            <option value="none">Aucune</option>
          </select>
          <input
            type="text"
            value={settings.auth?.login_endpoint || ''}
            onChange={(e) =>
              setSettings((s) => ({ ...s, auth: { ...s.auth, login_endpoint: e.target.value } }))
            }
            placeholder="/api/auth/login"
            className="rounded border border-slate-200 px-2.5 py-1.5 text-xs"
          />
        </div>
      </div>

      <button
        type="submit"
        disabled={saving}
        className="inline-flex items-center gap-2 rounded-md bg-indigo-600 px-5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
      >
        {saving ? <CheckCircle2 className="h-4 w-4" /> : <Save className="h-4 w-4" />}
        Enregistrer la configuration
      </button>
    </form>
  )
}
