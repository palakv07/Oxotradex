import React, { useState } from 'react'
import { Activity, Play } from 'lucide-react'
import { api } from '../api/client'
import type { BacktestResult } from '../types'

export const BacktestPanel: React.FC = () => {
  const [symbol, setSymbol] = useState('SPY')
  const [days, setDays] = useState(180)
  const [contracts, setContracts] = useState(2)
  const [result, setResult] = useState<BacktestResult | null>(null)
  const [running, setRunning] = useState(false)

  const handleRun = async () => {
    setRunning(true)
    try {
      const data = await api.runBacktest(symbol, days, contracts)
      setResult(data)
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
        <div className="flex items-center gap-2">
          <Activity className="w-5 h-5 text-emerald-400" />
          <h2 className="text-base font-semibold text-white">Historical Options Backtester (Rust / Black-Scholes)</h2>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            className="rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-white"
          >
            {['SPY', 'QQQ', 'IWM', 'AAPL', 'MSFT', 'NVDA'].map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <input
            type="number"
            min={60}
            max={730}
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="w-24 rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-white"
          />
          <input
            type="number"
            min={1}
            max={20}
            value={contracts}
            onChange={(e) => setContracts(Number(e.target.value))}
            className="w-20 rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-white"
          />
          <button
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold px-3 py-1.5"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Simulating...' : 'Run Backtest'}
          </button>
        </div>
      </div>

      {result ? (
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3 text-sm">
          <div className="rounded-lg bg-slate-950 p-3 border border-slate-800">
            <div className="text-xs text-slate-400">Trades</div>
            <div className="font-bold text-white">{result.trades_count}</div>
          </div>
          <div className="rounded-lg bg-slate-950 p-3 border border-slate-800">
            <div className="text-xs text-slate-400">Win Rate</div>
            <div className="font-bold text-emerald-400">{result.win_rate}%</div>
          </div>
          <div className="rounded-lg bg-slate-950 p-3 border border-slate-800">
            <div className="text-xs text-slate-400">Total Return</div>
            <div className={`font-bold ${result.total_return_dollars >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
              ${result.total_return_dollars.toLocaleString()} ({result.total_return_pct}%)
            </div>
          </div>
          <div className="rounded-lg bg-slate-950 p-3 border border-slate-800">
            <div className="text-xs text-slate-400">Sharpe Ratio</div>
            <div className="font-bold text-white">{result.sharpe_ratio}</div>
          </div>
          <div className="rounded-lg bg-slate-950 p-3 border border-slate-800">
            <div className="text-xs text-slate-400">Max Drawdown</div>
            <div className="font-bold text-amber-400">{result.max_drawdown_pct}%</div>
          </div>
          <div className="rounded-lg bg-slate-950 p-3 border border-slate-800">
            <div className="text-xs text-slate-400">Profit Factor</div>
            <div className="font-bold text-white">{result.profit_factor}</div>
          </div>
        </div>
      ) : (
        <p className="text-xs text-slate-400">Select a symbol and click Run Backtest to validate spread expectancy before autonomous execution.</p>
      )}
    </div>
  )
}
