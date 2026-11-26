import React from 'react'

import React from 'react'

export const TradePerformanceTable: React.FC<{trades: any[]}> = ({trades}) => {
  const exportCSV = () => {
    const header = ['Date','Symbol','PnL','PnL %']
    const rows = trades.map(t => [t.date,t.symbol,t.pnl.toFixed(2),t.pnl_pct.toFixed(2)+'%'])
    const csvContent = [header, ...rows].map(e => e.join(',')).join('\n')
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.setAttribute('href', url)
    link.setAttribute('download', 'trade_performance.csv')
    link.click()
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 overflow-auto max-h-96">
      <div className="flex justify-between items-center mb-2">
        <h2 className="text-sm font-medium text-slate-300">Historical Trade Performance</h2>
        <button
          onClick={exportCSV}
          className="px-3 py-1 text-xs bg-emerald-500 text-slate-950 rounded hover:bg-emerald-400"
        >Export CSV</button>
      </div>
      <table className="w-full text-left text-xs">
        <thead className="border-b border-slate-800 text-slate-400 uppercase">
          <tr>
            <th className="py-2 pr-4">Date</th>
            <th className="py-2 pr-4">Symbol</th>
            <th className="py-2 pr-4">PnL ($)</th>
            <th className="py-2 pr-4">PnL %</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/70">
          {trades.map((t, i) => (
            <tr key={i}>
              <td className="py-2 pr-4 text-slate-300">{t.date}</td>
              <td className="py-2 pr-4 text-slate-300">{t.symbol}</td>
              <td className={`py-2 pr-4 ${t.pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>${t.pnl.toFixed(2)}</td>
              <td className={`py-2 pr-4 ${t.pnl_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>{t.pnl_pct.toFixed(2)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
