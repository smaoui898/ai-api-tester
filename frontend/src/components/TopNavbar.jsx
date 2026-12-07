import {
  Activity,
  BarChart3,
  Bot,
  Compass,
  FileCode2,
  FolderUp,
  History,
  LayoutDashboard,
  Moon,
  Play,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Wifi,
  WifiOff,
} from 'lucide-react'

const PRIMARY_NAV = [
  { id: 'workspace', label: 'Workspace', icon: LayoutDashboard },
  { id: 'dashboard', label: 'Dashboard', icon: BarChart3 },
  { id: 'suites', label: 'Test Suites', icon: FileCode2 },
  { id: 'history', label: 'Execution History', icon: History },
  { id: 'reports', label: 'Reports', icon: Activity },
  { id: 'settings', label: 'Settings', icon: Settings },
]

const SECONDARY_NAV = [
  { id: 'import', label: 'OpenAPI Import', icon: FolderUp },
  { id: 'explorer', label: 'Endpoint Explorer', icon: Compass },
  { id: 'generator', label: 'AI Test Generator', icon: Sparkles },
  { id: 'execution', label: 'Test Execution', icon: Play },
  { id: 'quality', label: 'API Quality Score', icon: ShieldCheck },
]

export function TopNavbar({
  activePage,
  onNavigate,
  provider,
  onProviderChange,
  backendConnected,
  theme,
  onToggleTheme,
}) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
      <div className="flex h-13 items-center justify-between px-4">
        {/* Brand */}
        <div className="flex items-center gap-6">
          <button
            onClick={() => onNavigate('workspace')}
            className="flex items-center gap-2 text-left"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900">
                API Test Intelligence
              </div>
              <div className="text-[10px] font-medium text-slate-400">
                OpenAPI • AI QA • Pytest
              </div>
            </div>
          </button>

          {/* Primary Navigation */}
          <nav className="hidden items-center gap-1 lg:flex">
            {PRIMARY_NAV.map((item) => {
              const Icon = item.icon
              const active = activePage === item.id
              return (
                <button
                  key={item.id}
                  onClick={() => onNavigate(item.id)}
                  className={`flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? 'bg-indigo-50 text-indigo-700'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </button>
              )
            })}
          </nav>
        </div>

        {/* Right Controls: Theme + AI Provider + Backend status */}
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onToggleTheme}
            title={theme === 'dark' ? 'Passer en mode clair' : 'Passer en mode sombre'}
            aria-label="Changer de thème"
            className="flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 bg-slate-50 text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
          >
            {theme === 'dark' ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
          </button>

          <div className="flex items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2 py-1">
            <Bot className="h-3.5 w-3.5 text-indigo-600" />
            <select
              value={provider}
              onChange={(e) => onProviderChange(e.target.value)}
              aria-label="Fournisseur IA"
              className="bg-transparent text-xs font-medium text-slate-700 outline-none"
            >
              <option value="auto">Auto (Fallback)</option>
              <option value="gemini">Gemini</option>
              <option value="openrouter">OpenRouter</option>
              <option value="ollama">Ollama (Local)</option>
              <option value="deterministic">Sans IA (Déterministe)</option>
            </select>
          </div>

          <div
            className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
              backendConnected
                ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                : 'border-rose-200 bg-rose-50 text-rose-700'
            }`}
          >
            {backendConnected ? (
              <>
                <Wifi className="h-3 w-3" />
                <span>Backend connecté</span>
              </>
            ) : (
              <>
                <WifiOff className="h-3 w-3" />
                <span>Hors ligne</span>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Sub-navigation bar for all 11 pages */}
      <div className="flex items-center gap-1 overflow-x-auto border-t border-slate-100 bg-slate-50/70 px-4 py-1.5">
        {[...PRIMARY_NAV, ...SECONDARY_NAV].map((item) => {
          const Icon = item.icon
          const active = activePage === item.id
          return (
            <button
              key={`sub-${item.id}`}
              onClick={() => onNavigate(item.id)}
              className={`flex shrink-0 items-center gap-1.5 rounded px-2 py-1 text-[11px] font-medium transition-colors ${
                active
                  ? 'bg-white text-indigo-700 shadow-xs ring-1 ring-slate-200'
                  : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              <Icon className="h-3 w-3" />
              {item.label}
            </button>
          )
        })}
      </div>
    </header>
  )
}
