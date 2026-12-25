import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Snapshot, TradeRecord } from '../types'

type Row = { x: string; y: number }
const money = (n: number) => `${n < 0 ? '-' : ''}$${Math.abs(n).toLocaleString(undefined, { maximumFractionDigits: 0 })}`

function Chart({ title, data, bars }: { title: string; data: Row[]; bars?: boolean }) {
  const axes = [
    <CartesianGrid key="g" stroke="#1e293b" vertical={false} />,
    <XAxis key="x" dataKey="x" stroke="#64748b" fontSize={11} />,
    <YAxis key="y" stroke="#64748b" fontSize={11} width={70} tickFormatter={money} domain={['auto', 'auto']} />,
    <Tooltip key="t" formatter={(v: number) => money(v)} contentStyle={{ background: '#0f172a', border: '1px solid #334155' }} />,
  ]
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <h2 className="text-sm font-semibold text-white mb-3">{title}</h2>
      {data.length === 0 ? (
        <p className="h-56 text-xs text-slate-400">Run a scan cycle and close a trade to see data here.</p>
      ) : (
        <div className="h-56">
          <ResponsiveContainer>
            {bars ? (
              <BarChart data={data}>
                {axes}
                <Bar dataKey="y" name="P&L">{data.map((d) => <Cell key={d.x} fill={d.y < 0 ? '#fb7185' : '#34d399'} />)}</Bar>
              </BarChart>
            ) : (
              <AreaChart data={data}>
                {axes}
                <Area dataKey="y" name="Value" stroke="#34d399" fill="#34d39933" dot={data.length < 2} />
              </AreaChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}

export function Analytics({ snapshots, closed }: { snapshots: Snapshot[]; closed: TradeRecord[] }) {
  const sorted = [...closed].sort((a, b) => (a.exit_time ?? '').localeCompare(b.exit_time ?? ''))
  let total = 0
  let peak = 0
  const cumulative: Row[] = []
  const drawdown: Row[] = []
  const bySymbol: Record<string, number> = {}
  sorted.forEach((t, i) => {
    total += t.realized_pnl ?? 0
    peak = Math.max(peak, total)
    const x = `#${i + 1}`
    cumulative.push({ x, y: total })
    drawdown.push({ x, y: total - peak })
    bySymbol[t.symbol] = (bySymbol[t.symbol] ?? 0) + (t.realized_pnl ?? 0)
  })
  const wins = sorted.filter((t) => (t.realized_pnl ?? 0) > 0).length
  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-300">
        {sorted.length ? `${sorted.length} closed trades, ${Math.round((wins / sorted.length) * 100)}% winners, ${money(total)} realised` : 'No closed trades yet'}
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        <Chart title="Account equity" data={snapshots.map((s) => ({ x: s.date.slice(5), y: s.current_equity }))} />
        <Chart title="Cumulative realised P&L" data={cumulative} />
        <Chart title="P&L by symbol" bars data={Object.entries(bySymbol).map(([x, y]) => ({ x, y }))} />
        <Chart title="Drawdown from peak" data={drawdown} />
      </div>
    </div>
  )
}
