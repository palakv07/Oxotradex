import React, { useEffect, useState } from 'react'
import { KeyRound, X } from 'lucide-react'
import { api } from '../api/client'
import type { ConnectionSettings } from '../types'

interface ConnectionsModalProps {
  open: boolean
  onClose: () => void
  onSaved: () => void
}

export const ConnectionsModal: React.FC<ConnectionsModalProps> = ({ open, onClose, onSaved }) => {
  const [cfg, setCfg] = useState<ConnectionSettings | null>(null)
  const [alpacaKey, setAlpacaKey] = useState('')
  const [alpacaSecret, setAlpacaSecret] = useState('')
  const [llmProvider, setLlmProvider] = useState('mock')
  const [llmModel, setLlmModel] = useState('gemini-2.5-flash')
  const [llmKey, setLlmKey] = useState('')
  const [dryRun, setDryRun] = useState(true)
  const [universe, setUniverse] = useState('SPY, QQQ, IWM, AAPL, MSFT, NVDA')
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    api.getConnections().then((data) => {
      setCfg(data)
      setLlmProvider(data.llm_provider)
      setLlmModel(data.llm_model)
      setDryRun(data.dry_run)
      setUniverse(data.universe.join(', '))
    }).catch(() => undefined)
  }, [open])

  if (!open) return null

  const save = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setMsg(null)
    try {
      await api.updateConnections({
        alpaca_api_key: alpacaKey || undefined,
        alpaca_secret_key: alpacaSecret || undefined,
        llm_provider: llmProvider,
        llm_model: llmModel,
        llm_api_key: llmKey || undefined,
        dry_run: dryRun,
        universe: universe.split(',').map((s) => s.trim()).filter(Boolean)
      })
      setMsg('Encrypted credentials & stack preferences saved.')
      setAlpacaKey('')
      setAlpacaSecret('')
      setLlmKey('')
      onSaved()
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 px-4">
      <div className="w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2 text-white font-semibold">
            <KeyRound className="w-5 h-5 text-emerald-400" />
            <span>Account & Software Connections (Fernet Encrypted)</span>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        {cfg && (
          <div className="mb-4 flex gap-2 text-xs">
            <span className={`px-2 py-1 rounded border ${cfg.has_alpaca_credentials ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300' : 'border-slate-700 text-slate-400'}`}>
              Alpaca Keys: {cfg.has_alpaca_credentials ? 'Stored Encrypted' : 'Not Set'}
            </span>
            <span className={`px-2 py-1 rounded border ${cfg.has_llm_api_key ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300' : 'border-slate-700 text-slate-400'}`}>
              LLM Key: {cfg.has_llm_api_key ? 'Stored Encrypted' : 'Using Mock/Env'}
            </span>
          </div>
        )}

        {msg && <div className="mb-3 rounded-lg bg-slate-800 px-3 py-2 text-xs text-emerald-300">{msg}</div>}

        <form onSubmit={save} className="space-y-3 text-sm">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Alpaca Paper API Key</label>
              <input
                type="password"
                value={alpacaKey}
                onChange={(e) => setAlpacaKey(e.target.value)}
                placeholder="PK..."
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Alpaca Paper Secret Key</label>
              <input
                type="password"
                value={alpacaSecret}
                onChange={(e) => setAlpacaSecret(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">LLM Provider</label>
              <select
                value={llmProvider}
                onChange={(e) => setLlmProvider(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-white"
              >
                <option value="mock">Deterministic Mock</option>
                <option value="gemini">Google Gemini</option>
                <option value="openai">OpenAI</option>
                <option value="anthropic">Anthropic</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">LLM Model</label>
              <input
                type="text"
                value={llmModel}
                onChange={(e) => setLlmModel(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-white"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">LLM API Key (Optional)</label>
            <input
              type="password"
              value={llmKey}
              onChange={(e) => setLlmKey(e.target.value)}
              placeholder="AIza... / sk-..."
              className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-white"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Trading Universe</label>
            <input
              type="text"
              value={universe}
              onChange={(e) => setUniverse(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-white"
            />
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-300 pt-1">
            <input type="checkbox" checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />
            <span>Force Dry-Run Simulation Mode (Paper Safe)</span>
          </label>

          <div className="flex justify-end gap-2 pt-3">
            <button type="button" onClick={onClose} className="px-4 py-2 rounded-lg border border-slate-700 text-slate-300">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="px-4 py-2 rounded-lg bg-emerald-500 text-slate-950 font-semibold">
              {saving ? 'Encrypting...' : 'Save Connections'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
