import { createSlice } from '@reduxjs/toolkit';

const hasStoredAccessToken = () => {
  if (typeof window === 'undefined') return false;
  return Boolean(
    localStorage.getItem('access_token') ||
    localStorage.getItem('access') ||
    localStorage.getItem('adminToken')
  );
};

const sessionExists = hasStoredAccessToken();

const initialState = {
  user: null,
  isAuthenticated: sessionExists,
  isInitializing: sessionExists,
};

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    login: (state, action) => {
      state.user = action.payload;
      state.isAuthenticated = true;
      state.isInitializing = false;
    },
    restoreSessionStarted: (state) => {
      state.isAuthenticated = true;
      state.isInitializing = true;
    },
    restoreSessionFinished: (state) => {
      state.isInitializing = false;
    },
    logout: (state) => {
      state.user = null;
      state.isAuthenticated = false;
      state.isInitializing = false;
    },
  },
});

export const {
  login,
  logout,
  restoreSessionStarted,
  restoreSessionFinished,
} = authSlice.actions;
export default authSlice.reducer;
