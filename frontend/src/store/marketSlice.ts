import { createSlice, PayloadAction, createAsyncThunk } from '@reduxjs/toolkit'
import { io, Socket } from 'socket.io-client'
import { get_settings } from '../../src/config' // adjust import path if needed
import type { TradeRecord } from '../types'

export interface MarketState {
  socket: Socket | null
  livePnL: number
  trades: TradeRecord[]
  status: 'disconnected' | 'connecting' | 'connected'
}

const initialState: MarketState = {
  socket: null,
  livePnL: 0,
  trades: [],
  status: 'disconnected',
}

export const initSocket = createAsyncThunk('market/init', async (_, { dispatch }) => {
  const settings = get_settings()
  const socket = io(settings.API_HOST, {
    path: '/socket.io',
    transports: ['websocket'],
  })
  socket.on('connect', () => {
    dispatch(setStatus('connected'))
  })
  socket.on('disconnect', () => {
    dispatch(setStatus('disconnected'))
  })
  socket.on('pnl_update', (data: { pnl: number }) => {
    dispatch(setLivePnL(data.pnl))
  })
  socket.on('trade_update', (trade: TradeRecord) => {
    dispatch(addTrade(trade))
  })
  return socket
})

export const marketSlice = createSlice({
  name: 'market',
  initialState,
  reducers: {
    setSocket(state, action: PayloadAction<Socket>) {
      state.socket = action.payload
    },
    setStatus(state, action: PayloadAction<'disconnected' | 'connecting' | 'connected'>) {
      state.status = action.payload
    },
    setLivePnL(state, action: PayloadAction<number>) {
      state.livePnL = action.payload
    },
    addTrade(state, action: PayloadAction<TradeRecord>) {
      state.trades.unshift(action.payload)
    },
    clearTrades(state) {
      state.trades = []
    },
  },
  extraReducers: (builder) => {
    builder.addCase(initSocket.fulfilled, (state, action) => {
      state.socket = action.payload
      state.status = 'connected'
    })
    builder.addCase(initSocket.pending, (state) => {
      state.status = 'connecting'
    })
    builder.addCase(initSocket.rejected, (state) => {
      state.status = 'disconnected'
    })
  },
})

export const { setSocket, setStatus, setLivePnL, addTrade, clearTrades } = marketSlice.actions
export default marketSlice.reducer
