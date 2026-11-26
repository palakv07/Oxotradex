export interface UserProfile {
  id: string
  email: string
  full_name: string
  role: string
  subscription_tier: string
}

export interface Snapshot {
  date: string
  starting_equity: number
  current_equity: number
  daily_pnl: number
  daily_pnl_pct: number
  open_positions_count: number
  circuit_breaker_tripped: number
  updated_at: string
}

export interface PortfolioResponse {
  account: {
    equity: number
    cash: number
    buying_power: number
    daily_pnl: number
    daily_pnl_pct: number
    is_paper: boolean
  }
  open_positions_count: number
  max_concurrent_positions: number
  kill_switch_active: boolean
  circuit_breaker_tripped: boolean
  circuit_breaker_limit: number
  closed_trades_count: number
  snapshots: Snapshot[]
  stack: {
    backend: string
    database: string
    cache: string
    quant_engine: string
    paper_mode: boolean
    dry_run: boolean
    llm_provider: string
  }
}

export interface TradeLeg {
  symbol: string
  strike: number
  type: string
  side: string
  delta?: number
  expiration?: string
}

export interface TradeRecord {
  id: string
  symbol: string
  strategy_type: string
  status: string
  contracts: number
  entry_credit: number
  total_credit: number
  max_loss: number
  realized_pnl?: number
  exit_cost?: number
  exit_reason?: string
  entry_time: string
  exit_time?: string
  legs: TradeLeg[]
}

export interface DecisionRecord {
  id: number
  timestamp: string
  regime_summary: string
  selected_action: string
  risk_verdict: string
  rejection_reason?: string
  llm_raw_response: string
  gates: Array<{
    gate_name: string
    passed: boolean
    message: string
  }>
}

export interface BacktestResult {
  symbol: string
  trades_count: number
  win_rate: number
  total_return_dollars: number
  total_return_pct: number
  sharpe_ratio: number
  max_drawdown_pct: number
  profit_factor: number
  equity_curve: Array<{ date: string; equity: number; trade_pnl: number }>
}

export interface ConnectionSettings {
  user_id: string
  has_alpaca_credentials: boolean
  has_llm_api_key: boolean
  llm_provider: string
  llm_model: string
  dry_run: boolean
  max_risk_per_trade_pct: number
  max_concurrent_positions: number
  daily_loss_limit_pct: number
  universe: string[]
}
