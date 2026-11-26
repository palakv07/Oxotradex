import { createSlice, PayloadAction } from '@reduxjs/toolkit'

export interface UIState {
  tradeBuilderOpen: boolean
}

const initialState: UIState = {
  tradeBuilderOpen: false,
}

export const uiSlice = createSlice({
  name: 'ui',
  initialState,
  reducers: {
    setTradeBuilderOpen(state, action: PayloadAction<boolean>) {
      state.tradeBuilderOpen = action.payload
    },
  },
})

export const { setTradeBuilderOpen } = uiSlice.actions
export default uiSlice.reducer
