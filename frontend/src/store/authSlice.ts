import { createSlice, PayloadAction, createAsyncThunk } from '@reduxjs/toolkit'
import { api } from '../api/client'
import type { UserProfile } from '../types'

export interface AuthState {
  user: UserProfile | null
  token: string | null
  status: 'idle' | 'loading' | 'failed'
}

const initialState: AuthState = {
  user: null,
  token: null,
  status: 'idle',
}

export const fetchMe = createAsyncThunk('auth/me', async () => {
  const user = await api.me()
  return user
})

export const login = createAsyncThunk('auth/login', async (creds: {email:string; password:string}) => {
  const { token, user } = await api.login(creds.email, creds.password)
  return { token, user }
})

export const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    logout(state) {
      state.user = null
      state.token = null
    },
    setToken(state, action: PayloadAction<string>) {
      state.token = action.payload
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchMe.pending, (state) => {
        state.status = 'loading'
      })
      .addCase(fetchMe.fulfilled, (state, action) => {
        state.status = 'idle'
        state.user = action.payload
      })
      .addCase(fetchMe.rejected, (state) => {
        state.status = 'failed'
      })
      .addCase(login.fulfilled, (state, action) => {
        state.user = action.payload.user
        state.token = action.payload.token
        state.status = 'idle'
      })
  },
})

export const { logout, setToken } = authSlice.actions
export default authSlice.reducer
