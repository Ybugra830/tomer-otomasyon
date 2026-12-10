/* eslint-disable react-refresh/only-export-components */
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import {
  api,
  clearAuthTokens,
  getStoredAccessToken,
  migrateLegacyAuthTokens,
} from '../services/api';

const AuthContext = createContext(null);

// eslint-disable-next-line react/prop-types
export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isInitializing, setIsInitializing] = useState(() => Boolean(getStoredAccessToken()));
  const bootstrapStarted = useRef(false);

  const login = useCallback((userData) => {
    setUser(userData);
    setIsAuthenticated(true);
    setIsInitializing(false);
  }, []);

  const clearSessionState = useCallback(() => {
    setUser(null);
    setIsAuthenticated(false);
    setIsInitializing(false);
  }, []);

  const logout = useCallback(async () => {
    const refreshToken = localStorage.getItem('refresh_token');
    const accessToken = getStoredAccessToken();

    if (refreshToken && accessToken) {
      try {
        await api.post('accounts/logout/', { refresh: refreshToken });
      } catch {
        // Ağ hatası veya süresi dolmuş token olsa bile istemci tarafı temizliği tamamlanır.
      }
    }

    clearAuthTokens();
    clearSessionState();
  }, [clearSessionState]);

  const redirectToLogin = useCallback(() => {
    const currentPath = window.location.pathname;
    const publicPaths = new Set(['/', '/register', '/login', '/admin-login']);
    if (publicPaths.has(currentPath)) return;

    const loginPath = currentPath.startsWith('/admin') ? '/admin-login' : '/login';
    window.location.replace(loginPath);
  }, []);

  const restoreSession = useCallback(async ({ silent = false } = {}) => {
    const accessToken = migrateLegacyAuthTokens();

    if (!accessToken) {
      if (!silent) {
        setIsInitializing(false);
      }
      return;
    }

    if (!silent) {
      setIsInitializing(true);
    }

    try {
      const response = await api.get('accounts/me/');
      setUser({
        user: response.data.user || response.data,
        profile: response.data,
      });
      setIsAuthenticated(true);
      if (!silent) {
        setIsInitializing(false);
      }
    } catch {
      if (silent) {
        return;
      }
      // Profil doğrulanamıyorsa uygulama route ağacını hata ekranında kilitleme.
      // Bozuk/eski oturumu güvenli biçimde temizleyip login akışına dön.
      clearAuthTokens();
      clearSessionState();
      redirectToLogin();
    }
  }, [clearSessionState, redirectToLogin]);

  useEffect(() => {
    if (!bootstrapStarted.current) {
      bootstrapStarted.current = true;
      restoreSession();
    }

    const handleExpiredSession = () => {
      clearSessionState();
      redirectToLogin();
    };

    window.addEventListener('auth:session-expired', handleExpiredSession);
    return () => window.removeEventListener('auth:session-expired', handleExpiredSession);
  }, [clearSessionState, redirectToLogin, restoreSession]);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated,
        isInitializing,
        isLoading: isInitializing,
        retrySession: restoreSession,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
