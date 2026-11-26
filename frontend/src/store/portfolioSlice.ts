import { createSlice, PayloadAction, createAsyncThunk } from '@reduxjs/toolkit'
import { api } from '../api/client'
import type { PortfolioResponse } from '../types'

export interface PortfolioState {
  data: PortfolioResponse | null
  status: 'idle' | 'loading' | 'failed'
}

const initialState: PortfolioState = {
  data: null,
  status: 'idle',
}

export const fetchPortfolio = createAsyncThunk('portfolio/fetch', async () => {
  const data = await api.getPortfolio()
  return data
})

export const portfolioSlice = createSlice({
  name: 'portfolio',
  initialState,
  reducers: {
    updatePortfolio(state, action: PayloadAction<PortfolioResponse>) {
      state.data = action.payload
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchPortfolio.pending, (state) => {
        state.status = 'loading'
      })
      .addCase(fetchPortfolio.fulfilled, (state, action) => {
        state.status = 'idle'
        state.data = action.payload
      })
      .addCase(fetchPortfolio.rejected, (state) => {
        state.status = 'failed'
      })
  },
})

export const { updatePortfolio } = portfolioSlice.actions
export default portfolioSlice.reducer
