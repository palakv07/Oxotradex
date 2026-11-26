import type {
  BacktestResult,
  ConnectionSettings,
  DecisionRecord,
  PortfolioResponse,
  TradeRecord,
  UserProfile
} from '../types'

const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

function getToken(): string | null {
  return localStorage.getItem('oxotradex_token')
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem('oxotradex_token', token)
  } else {
    localStorage.removeItem('oxotradex_token')
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init.headers as Record<string, string> | undefined)
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(errBody.detail || `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  register: (email: string, password: string, fullName: string) =>
    request<{ access_token: string; user: UserProfile }>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name: fullName })
    }),

  login: (email: string, password: string) =>
    request<{ access_token: string; user: UserProfile }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    }),

  me: () => request<UserProfile>('/api/v1/auth/me'),

  getConnections: () => request<ConnectionSettings>('/api/v1/auth/connections'),

  updateConnections: (payload: {
    alpaca_api_key?: string
    alpaca_secret_key?: string
    llm_provider?: string
    llm_model?: string
    llm_api_key?: string
    dry_run?: boolean
    universe?: string[]
  }) =>
    request<ConnectionSettings>('/api/v1/auth/connections', {
      method: 'PUT',
      body: JSON.stringify(payload)
    }),

  getPortfolio: () => request<PortfolioResponse>('/api/v1/portfolio'),

  getPositions: () => request<{ open: TradeRecord[]; closed: TradeRecord[] }>('/api/v1/positions'),

  getDecisions: () => request<{ decisions: DecisionRecord[] }>('/api/v1/decisions'),

  getRiskGates: () =>
    request<{
      kill_switch_active: boolean
      circuit_breaker_halted: boolean
      rules: Array<{ gate: string; rule: string; limit: string }>
    }>('/api/v1/risk-gates'),

  toggleKillSwitch: (active: boolean) =>
    request<{ kill_switch_active: boolean }>('/api/v1/kill-switch', {
      method: 'POST',
      body: JSON.stringify({ active })
    }),

  triggerScan: (dryRun = true) =>
    request<{ completed: boolean; queued: boolean }>('/api/v1/scan', {
      method: 'POST',
      body: JSON.stringify({ dry_run: dryRun, async_worker: false })
    }),

  runBacktest: (symbol: string, lookbackDays: number, contracts: number) =>
    request<BacktestResult>('/api/v1/backtest', {
      method: 'POST',
      body: JSON.stringify({
        symbol,
        lookback_days: lookbackDays,
        initial_capital: 100000,
        contracts
      })
    })
}

export function createWebSocketUrl(): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}/ws/stream`
}
