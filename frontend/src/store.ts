import { configureStore } from '@reduxjs/toolkit'
import authReducer from './store/authSlice'
import portfolioReducer from './store/portfolioSlice'
import marketReducer from './store/marketSlice'
import uiReducer from './store/uiSlice'

export const store = configureStore({
  reducer: {
    auth: authReducer,
    portfolio: portfolioReducer,
    market: marketReducer,
    ui: uiReducer,
  },
})

// Types for use throughout the app
export type RootState = ReturnType<typeof store.getState>
export type AppDispatch = typeof store.dispatch
