import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Cpu,
  KeyRound,
  LogOut,
  Play,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Wifi
} from 'lucide-react'
import { api, createWebSocketUrl, setToken } from './api/client'
import { AuthView } from './components/AuthView'
import { PortfolioPieChart } from './components/PortfolioPieChart'
import { DarkModeToggle } from './components/DarkModeToggle'
import { RiskMetricsChart } from './components/RiskMetricsChart'
// Future placeholders
import { GreeksDashboard } from './components/GreeksDashboard'
import { TradePerformanceTable } from './components/TradePerformanceTable'
import { BacktestPanel } from './components/BacktestPanel'
import { ConnectionsModal } from './components/ConnectionsModal'
import type { DecisionRecord, PortfolioResponse, TradeRecord, UserProfile } from './types'

export function App() {
  const [user, setUser] = useState<UserProfile | null>(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null)
  const [openTrades, setOpenTrades] = useState<TradeRecord[]>([])
  const [closedTrades, setClosedTrades] = useState<TradeRecord[]>([])
  const [decisions, setDecisions] = useState<DecisionRecord[]>([])
  const [wsConnected, setWsConnected] = useState(false)
  const [scanning, setScanning] = useState(false)
  const [showConnections, setShowConnections] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadDashboard = async () => {
    try {
      setError(null)
      const [p, pos, dec] = await Promise.all([
        api.getPortfolio(),
        api.getPositions(),
        api.getDecisions()
      ])
      setPortfolio(p)
      setOpenTrades(pos.open)
      setClosedTrades(pos.closed)
      setDecisions(dec.decisions)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard data')
    }
  }

  useEffect(() => {
    api.me()
      .then((u) => setUser(u))
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true))
  }, [])

  useEffect(() => {
    if (!user) return
    loadDashboard()

    const ws = new WebSocket(createWebSocketUrl())
    ws.onopen = () => setWsConnected(true)
    ws.onclose = () => setWsConnected(false)
    ws.onmessage = () => {
      loadDashboard()
    }
    return () => ws.close()
  }, [user])

  const handleToggleKillSwitch = async () => {
    if (!portfolio) return
    await api.toggleKillSwitch(!portfolio.kill_switch_active)
    await loadDashboard()
  }

  const handleScan = async () => {
    setScanning(true)
    try {
      await api.triggerScan(true)
      await loadDashboard()
    } finally {
      setScanning(false)
    }
  }

  const handleLogout = () => {
    setToken(null)
    setUser(null)
    setPortfolio(null)
  }

  if (!authChecked) {
    return <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-400">Loading Oxotradex...</div>
  }

  if (!user) {
    return <AuthView onAuthenticated={(u) => setUser(u)} />
  }

  const equity = portfolio?.account.equity ?? 100000
  const dailyPnl = portfolio?.account.daily_pnl ?? 0
  const dailyPnlPct = (portfolio?.account.daily_pnl_pct ?? 0) * 100

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-bold text-white leading-tight">Oxotradex Alpha Terminal</h1>
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <span>{user.email}</span>
                <span>•</span>
                <span className="inline-flex items-center gap-1">
                  <Wifi className={`w-3 h-3 ${wsConnected ? 'text-emerald-400' : 'text-slate-500'}`} />
                  {wsConnected ? 'WS Live' : 'WS Reconnecting'}
                </span>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <button
              onClick={() => setShowConnections(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-700 bg-slate-800/70 hover:bg-slate-800 text-slate-200"
            >
              <KeyRound className="w-3.5 h-3.5 text-emerald-400" />
              Connections
            </button>
            <button
              onClick={handleScan}
              disabled={scanning}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold"
            >
              <Play className="w-3.5 h-3.5" />
              {scanning ? 'Scanning...' : 'Run Scan Cycle'}
            </button>
            <button
              onClick={handleToggleKillSwitch}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg font-semibold ${
                portfolio?.kill_switch_active
                  ? 'bg-amber-500 text-slate-950'
                  : 'bg-rose-500/20 text-rose-300 border border-rose-500/40 hover:bg-rose-500/30'
              }`}
            >
              <ShieldAlert className="w-3.5 h-3.5" />
              {portfolio?.kill_switch_active ? 'Deactivate Kill-Switch' : 'Kill-Switch'}
            </button>
            <button
              onClick={loadDashboard}
              className="p-2 rounded-lg border border-slate-700 text-slate-300 hover:text-white"
              title="Refresh"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
            <button
              onClick={handleLogout}
              className="p-2 rounded-lg border border-slate-700 text-slate-300 hover:text-white"
              title="Sign out"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
        {/* Portfolio Allocation Pie Chart */}
        <PortfolioPieChart data={[
          { name: 'SPY', value: 40 },
          { name: 'QQQ', value: 30 },
          { name: 'IWM', value: 20 },
          { name: 'Cash', value: 10 },
        ]} />
        {/* Greeks Exposure Dashboard */}
        <GreeksDashboard />
        {/* Risk Metrics Visualization */}
        <RiskMetricsChart data={[
          { name: 'VaR', value: portfolio?.risk_metrics?.var ?? 0 },
          { name: 'Sharpe', value: portfolio?.risk_metrics?.sharpe ?? 0 },
          { name: 'Max DD', value: portfolio?.risk_metrics?.max_drawdown ?? 0 },
        ]} />
        {/* Trade Performance Table */}
        <TradePerformanceTable trades={closedTrades.map(t => ({
          date: t.exit_time?.split('T')[0] ?? '',
          symbol: t.symbol,
          pnl: t.realized_pnl ?? 0,
          pnl_pct: (t.realized_pnl ?? 0) / (t.entry_credit * t.contracts) * 100,
        }))} />
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6 space-y-6">
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" />
            <span>{error}</span>
          </div>
        )}

        {/* Active Production Stack Badges */}
        {portfolio && (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300">
              <Cpu className="w-3.5 h-3.5 text-emerald-400" />
              API: {portfolio.stack.backend}
            </span>
            <span className="px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300">
              DB: {portfolio.stack.database}
            </span>
            <span className="px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300">
              Cache: {portfolio.stack.cache}
            </span>
            <span className="px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300">
              Quant: {portfolio.stack.quant_engine}
            </span>
            <span className="px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300">
              {portfolio.stack.paper_mode ? 'PAPER ENFORCED' : 'LIVE'} • {portfolio.stack.dry_run ? 'DRY-RUN' : 'BROKER'}
            </span>
          </div>
        )}

        {/* KPI Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 border-l-4 border-l-emerald-500">
            <div className="text-xs uppercase text-slate-400 font-semibold">Portfolio Equity</div>
            <div className="text-2xl font-bold text-white mt-1">${equity.toLocaleString(undefined, { minimumFractionDigits: 2 })}</div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 border-l-4 border-l-emerald-500">
            <div className="text-xs uppercase text-slate-400 font-semibold">Today&apos;s P&amp;L</div>
            <div className={`text-2xl font-bold mt-1 ${dailyPnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
              {dailyPnl >= 0 ? '+' : ''}${dailyPnl.toFixed(2)} ({dailyPnlPct.toFixed(2)}%)
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 border-l-4 border-l-cyan-500">
            <div className="text-xs uppercase text-slate-400 font-semibold">Buying Power</div>
            <div className="text-2xl font-bold text-white mt-1">
              ${(portfolio?.account.buying_power ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 border-l-4 border-l-indigo-500">
            <div className="text-xs uppercase text-slate-400 font-semibold">Open Spreads</div>
            <div className="text-2xl font-bold text-white mt-1">
              {portfolio?.open_positions_count ?? 0} / {portfolio?.max_concurrent_positions ?? 5}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 border-l-4 border-l-amber-500">
            <div className="text-xs uppercase text-slate-400 font-semibold">Circuit Breaker (-2.5%)</div>
            <div className={`text-lg font-bold mt-1.5 ${portfolio?.circuit_breaker_tripped ? 'text-rose-400' : 'text-emerald-400'}`}>
              {portfolio?.circuit_breaker_tripped ? 'TRIPPED (HALTED)' : 'ACTIVE (SAFE)'}
            </div>
          </div>
        </div>
        {/* Portfolio Allocation Pie Chart */}
        <PortfolioPieChart data={[
          { name: 'SPY', value: 40 },
          { name: 'QQQ', value: 30 },
          { name: 'IWM', value: 20 },
          { name: 'Cash', value: 10 },
        ]} />
        {/* Greeks Exposure Dashboard */}
        <GreeksDashboard />
        {/* Risk Metrics Visualization */}
        <RiskMetricsChart data={[
          { name: 'VaR', value: portfolio?.risk_metrics?.var ?? 0 },
          { name: 'Sharpe', value: portfolio?.risk_metrics?.sharpe ?? 0 },
          { name: 'Max DD', value: portfolio?.risk_metrics?.max_drawdown ?? 0 },
        ]} />
        {/* Trade Performance Table */}
        <TradePerformanceTable trades={closedTrades.map(t => ({
          date: t.exit_time?.split('T')[0] ?? '',
          symbol: t.symbol,
          pnl: t.realized_pnl ?? 0,
          pnl_pct: (t.realized_pnl ?? 0) / (t.entry_credit * t.contracts) * 100,
        }))} />

        {/* Open Spread Positions */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h2 className="text-base font-semibold text-white mb-3">Active Spread Positions ({openTrades.length})</h2>
          {openTrades.length === 0 ? (
            <p className="text-xs text-slate-400">No open spreads yet. Click &ldquo;Run Scan Cycle&rdquo; to scan candidates through the 8 deterministic risk gates.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400 uppercase">
                  <tr>
                    <th className="py-2 pr-4">Symbol</th>
                    <th className="py-2 pr-4">Strategy</th>
                    <th className="py-2 pr-4">Contracts</th>
                    <th className="py-2 pr-4">Entry Credit</th>
                    <th className="py-2 pr-4">Max Loss</th>
                    <th className="py-2 pr-4">Strikes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {openTrades.map((t) => (
                    <tr key={t.id}>
                      <td className="py-2.5 pr-4 font-semibold text-white">{t.symbol}</td>
                      <td className="py-2.5 pr-4 text-emerald-300">{t.strategy_type}</td>
                      <td className="py-2.5 pr-4">{t.contracts}</td>
                      <td className="py-2.5 pr-4">${t.entry_credit.toFixed(2)}</td>
                      <td className="py-2.5 pr-4 text-rose-300">${t.max_loss.toFixed(2)}</td>
                      <td className="py-2.5 pr-4 text-slate-300">
                        {t.legs.map((l) => `${l.side.toUpperCase()} ${l.strike}${l.type[0].toUpperCase()}`).join(', ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Backtesting Panel */}
        <BacktestPanel />

        {/* Closed Trades & Decision Audit Log */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h2 className="text-base font-semibold text-white mb-3">Closed Trades ({closedTrades.length})</h2>
            {closedTrades.length === 0 ? (
              <p className="text-xs text-slate-400">No closed trades recorded yet.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {closedTrades.slice(0, 10).map((t) => (
                  <div key={t.id} className="flex items-center justify-between rounded-lg bg-slate-950 p-3 border border-slate-800">
                    <div>
                      <span className="font-semibold text-white">{t.symbol}</span>{' '}
                      <span className="text-slate-400">{t.strategy_type} ({t.exit_reason})</span>
                    </div>
                    <div className={`font-semibold ${(t.realized_pnl ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                      ${(t.realized_pnl ?? 0).toFixed(2)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h2 className="text-base font-semibold text-white mb-3">AI &amp; Risk Gate Audit Trail</h2>
            {decisions.length === 0 ? (
              <p className="text-xs text-slate-400">No decision cycles logged yet.</p>
            ) : (
              <div className="space-y-2 text-xs max-h-80 overflow-y-auto">
                {decisions.map((d) => (
                  <div key={d.id} className="rounded-lg bg-slate-950 p-3 border border-slate-800 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-white">{d.selected_action}</span>
                      <span className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                        d.risk_verdict === 'APPROVED' ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'
                      }`}>
                        {d.risk_verdict}
                      </span>
                    </div>
                    <div className="text-slate-400">{d.regime_summary} • {d.timestamp.slice(0, 19)}</div>
                    {d.rejection_reason && <div className="text-rose-300">{d.rejection_reason}</div>}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
        {/* Portfolio Allocation Pie Chart */}
        <PortfolioPieChart data={[
          { name: 'SPY', value: 40 },
          { name: 'QQQ', value: 30 },
          { name: 'IWM', value: 20 },
          { name: 'Cash', value: 10 },
        ]} />
        {/* Greeks Exposure Dashboard */}
        <GreeksDashboard />
        {/* Risk Metrics Visualization */}
        <RiskMetricsChart data={[
          { name: 'VaR', value: portfolio?.risk_metrics?.var ?? 0 },
          { name: 'Sharpe', value: portfolio?.risk_metrics?.sharpe ?? 0 },
          { name: 'Max DD', value: portfolio?.risk_metrics?.max_drawdown ?? 0 },
        ]} />
        {/* Trade Performance Table */}
        <TradePerformanceTable trades={closedTrades.map(t => ({
          date: t.exit_time?.split('T')[0] ?? '',
          symbol: t.symbol,
          pnl: t.realized_pnl ?? 0,
          pnl_pct: (t.realized_pnl ?? 0) / (t.entry_credit * t.contracts) * 100,
        }))} />
      </main>

      <ConnectionsModal open={showConnections} onClose={() => setShowConnections(false)} onSaved={loadDashboard} />
    </div>
  )
}

export default App
