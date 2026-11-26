import React from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts'

interface RiskMetric {
  name: string
  value: number
}

export const RiskMetricsChart: React.FC<{data: RiskMetric[]}> = ({data}) => (
  <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
    <h2 className="text-sm font-medium text-slate-300 mb-2">Risk Metrics</h2>
    <ResponsiveContainer width="100%" height={250}>
      <BarChart data={data} layout="vertical" margin={{top: 5, right: 20, left: 20, bottom: 5}}>
        <XAxis type="number" hide />
        <YAxis dataKey="name" type="category" width={80} />
        <Tooltip />
        <Legend />
        <Bar dataKey="value" fill="#34d399" />
      </BarChart>
    </ResponsiveContainer>
  </div>
)
