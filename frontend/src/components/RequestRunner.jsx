import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Clock, Lock, Play, Send } from 'lucide-react'
import { MethodBadge } from './MethodBadge'
import { specsApi } from '../api/client'

export function RequestRunner({ spec, endpoint }) {
  const [pathParams, setPathParams] = useState({})
  const [queryParams, setQueryParams] = useState({})
  const [headersText, setHeadersText] = useState('{\n  "Accept": "application/json"\n}')
  const [bodyText, setBodyText] = useState('')
  const [activeTab, setActiveTab] = useState('params')
  const [respTab, setRespTab] = useState('body')
  const [sending, setSending] = useState(false)
  const [response, setResponse] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!endpoint) return
    const pInit = {}
    const qInit = {}
    for (const p of endpoint.parameters || []) {
      if (p.location === 'path') pInit[p.name] = p.example ?? ''
      if (p.location === 'query') qInit[p.name] = p.example ?? ''
    }
    setPathParams(pInit)
    setQueryParams(qInit)

    if (endpoint.request_body?.properties) {
      const sample = {}
      for (const [k, prop] of Object.entries(endpoint.request_body.properties)) {
        if (prop.example !== undefined) sample[k] = prop.example
        else if (prop.type === 'integer' || prop.type === 'number') sample[k] = 0
        else if (prop.type === 'boolean') sample[k] = true
        else if (prop.type === 'array') sample[k] = []
        else if (prop.type === 'object') sample[k] = {}
        else sample[k] = ''
      }
      setBodyText(JSON.stringify(sample, null, 2))
    } else {
      setBodyText('')
    }
    setResponse(null)
    setError(null)
  }, [endpoint])

  if (!endpoint) {
    return (
      <div className="flex h-full flex-col items-center justify-center bg-slate-50/50 p-8 text-center">
        <Send className="mb-3 h-10 w-10 text-slate-300" />
        <h3 className="text-sm font-semibold text-slate-700">Sélectionnez un endpoint</h3>
        <p className="mt-1 max-w-sm text-xs text-slate-500">
          Cliquez sur un endpoint dans la barre latérale gauche pour inspecter ses paramètres, son
          schéma et envoyer une requête HTTP en direct.
        </p>
      </div>
    )
  }

  const handleSend = async () => {
    setSending(true)
    setError(null)
    try {
      let parsedHeaders = {}
      if (headersText.trim()) parsedHeaders = JSON.parse(headersText)
      let parsedBody = null
      if (bodyText.trim()) parsedBody = JSON.parse(bodyText)

      const { data } = await specsApi.sendRequest({
        base_url: spec.base_url || 'http://localhost:8080',
        method: endpoint.method,
        path: endpoint.path,
        path_params: pathParams,
        query_params: queryParams,
        headers: parsedHeaders,
        body: parsedBody,
        use_auth: endpoint.is_authenticated,
        expected_schemas: endpoint.responses || {},
      })
      setResponse(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="flex h-full flex-col overflow-y-auto bg-white">
      {/* Header */}
      <div className="border-b border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <MethodBadge method={endpoint.method} />
            <code className="text-sm font-semibold text-slate-900">{endpoint.path}</code>
            {endpoint.is_authenticated && (
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-700">
                <Lock className="h-3 w-3" /> Auth requise
              </span>
            )}
          </div>

          <button
            onClick={handleSend}
            disabled={sending}
            className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {sending ? 'Envoi...' : 'Send Request'}
          </button>
        </div>

        {(endpoint.summary || endpoint.description) && (
          <p className="mt-2 text-xs text-slate-600">
            {endpoint.summary} {endpoint.description && `— ${endpoint.description}`}
          </p>
        )}
      </div>

      {/* Request Config Tabs */}
      <div className="border-b border-slate-200">
        <div className="flex gap-4 border-b border-slate-100 px-4">
          {[
            { id: 'params', label: `Paramètres (${endpoint.parameters?.length || 0})` },
            { id: 'body', label: 'Request Body' },
            { id: 'headers', label: 'Headers' },
            { id: 'responses', label: `Réponses (${Object.keys(endpoint.responses || {}).length})` },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`border-b-2 py-2.5 text-xs font-medium transition-colors ${
                activeTab === tab.id
                  ? 'border-indigo-600 text-indigo-700'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="p-4">
          {activeTab === 'params' && (
            <div className="space-y-3">
              {(!endpoint.parameters || endpoint.parameters.length === 0) && (
                <p className="text-xs text-slate-400">Aucun paramètre Path ou Query.</p>
              )}
              {(endpoint.parameters || []).map((p) => {
                const state = p.location === 'path' ? pathParams : queryParams
                const setter = p.location === 'path' ? setPathParams : setQueryParams
                return (
                  <div key={`${p.location}-${p.name}`} className="grid grid-cols-12 items-center gap-2">
                    <div className="col-span-4">
                      <span className="font-mono text-xs font-medium text-slate-800">{p.name}</span>
                      <span className="ml-1.5 rounded bg-slate-100 px-1 py-0.5 text-[10px] text-slate-500">
                        {p.location}
                      </span>
                      {p.required && <span className="ml-1 text-xs text-rose-500">*</span>}
                    </div>
                    <div className="col-span-3 text-[11px] text-slate-500">
                      {p.param_type}
                      {p.format ? ` (${p.format})` : ''}
                    </div>
                    <div className="col-span-5">
                      <input
                        type="text"
                        value={state[p.name] ?? ''}
                        onChange={(e) => setter((prev) => ({ ...prev, [p.name]: e.target.value }))}
                        placeholder={`Valeur ${p.name}...`}
                        className="w-full rounded border border-slate-200 px-2.5 py-1 font-mono text-xs outline-none focus:border-indigo-500"
                      />
                    </div>
                  </div>
                )
              })}
            </div>
          )}

          {activeTab === 'body' && (
            <div>
              {endpoint.request_body ? (
                <>
                  <div className="mb-2 flex items-center justify-between text-[11px] text-slate-500">
                    <span>Content-Type : {endpoint.request_body.content_type}</span>
                    {endpoint.request_body.required_fields?.length > 0 && (
                      <span>Requis : {endpoint.request_body.required_fields.join(', ')}</span>
                    )}
                  </div>
                  <textarea
                    rows={8}
                    value={bodyText}
                    onChange={(e) => setBodyText(e.target.value)}
                    className="w-full rounded-md border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-800 outline-none focus:border-indigo-500 focus:bg-white"
                  />
                </>
              ) : (
                <p className="text-xs text-slate-400">Cet endpoint n'attend pas de Request Body.</p>
              )}
            </div>
          )}

          {activeTab === 'headers' && (
            <textarea
              rows={5}
              value={headersText}
              onChange={(e) => setHeadersText(e.target.value)}
              className="w-full rounded-md border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-800 outline-none focus:border-indigo-500 focus:bg-white"
            />
          )}

          {activeTab === 'responses' && (
            <div className="space-y-2">
              {Object.entries(endpoint.responses || {}).map(([code, info]) => (
                <div key={code} className="rounded-md border border-slate-200 bg-slate-50 p-2.5">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-white">
                      {code}
                    </span>
                    <span className="text-xs text-slate-700">{info.description || '—'}</span>
                  </div>
                  {info.schema_details && Object.keys(info.schema_details).length > 0 && (
                    <pre className="mt-2 max-h-40 overflow-auto rounded bg-white p-2 text-[11px] text-slate-700">
                      {JSON.stringify(info.schema_details, null, 2)}
                    </pre>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Response Viewer */}
      <div className="flex-1 p-4">
        <div className="mb-2 flex items-center justify-between">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">Réponse HTTP</h4>
          {response && (
            <div className="flex items-center gap-2">
              <span
                className={`rounded-full px-2 py-0.5 font-mono text-xs font-bold ${
                  response.status_code < 300
                    ? 'bg-emerald-50 text-emerald-700'
                    : response.status_code < 500
                    ? 'bg-amber-50 text-amber-700'
                    : 'bg-rose-50 text-rose-700'
                }`}
              >
                HTTP {response.status_code}
              </span>
              <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                <Clock className="h-3 w-3" /> {response.response_time_ms} ms
              </span>
              {response.schema_valid === true && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                  <CheckCircle2 className="h-3 w-3" /> Schema Valid
                </span>
              )}
              {response.schema_valid === false && (
                <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700">
                  <AlertCircle className="h-3 w-3" /> Schema Invalid
                </span>
              )}
            </div>
          )}
        </div>

        {error && (
          <div className="rounded-md border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            {error}
          </div>
        )}

        {!response && !error && (
          <div className="rounded-md border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-400">
            Cliquez sur <strong>Send Request</strong> pour exécuter la requête et valider le schéma.
          </div>
        )}

        {response && (
          <div className="rounded-md border border-slate-200">
            <div className="flex gap-3 border-b border-slate-200 bg-slate-50 px-3 py-1.5 text-xs">
              {['body', 'headers', 'schema'].map((t) => (
                <button
                  key={t}
                  onClick={() => setRespTab(t)}
                  className={`font-medium ${
                    respTab === t ? 'text-indigo-700' : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  {t === 'body' ? 'Body' : t === 'headers' ? 'Headers' : 'Validation Schéma'}
                </button>
              ))}
            </div>
            <div className="p-3">
              {respTab === 'body' && (
                <pre className="max-h-72 overflow-auto text-xs text-slate-800">
                  {typeof response.body === 'string'
                    ? response.body
                    : JSON.stringify(response.body, null, 2)}
                </pre>
              )}
              {respTab === 'headers' && (
                <pre className="max-h-72 overflow-auto text-xs text-slate-700">
                  {JSON.stringify(response.headers, null, 2)}
                </pre>
              )}
              {respTab === 'schema' && (
                <div className="text-xs">
                  {response.schema_valid === null && (
                    <p className="text-slate-500">Aucun schéma OpenAPI documenté pour ce code HTTP.</p>
                  )}
                  {response.schema_valid === true && (
                    <p className="font-medium text-emerald-700">
                      La réponse est 100 % conforme au schéma OpenAPI.
                    </p>
                  )}
                  {response.schema_valid === false && (
                    <ul className="list-disc space-y-1 pl-4 text-rose-700">
                      {(response.schema_errors || []).map((err, i) => (
                        <li key={i}>{err}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
