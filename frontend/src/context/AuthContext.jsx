/* eslint-disable react-refresh/only-export-components */
import { createContext, useCallback, useContext, useEffect, useRef } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import {
    login as loginAction,
    logout as logoutAction,
    restoreSessionFinished,
    restoreSessionStarted,
} from '../store/slices/authSlice';
import {
    api,
    clearAuthTokens,
    migrateLegacyAuthTokens,
} from '../services/api';

const AuthContext = createContext(null);

// eslint-disable-next-line react/prop-types
export const AuthProvider = ({ children }) => {
    const dispatch = useDispatch();
    const { user, isAuthenticated, isInitializing } = useSelector((state) => state.auth);
    const bootstrapStarted = useRef(false);

    const login = useCallback((userData) => {
        dispatch(loginAction(userData));
    }, [dispatch]);

    const logout = useCallback(() => {
        clearAuthTokens();
        dispatch(logoutAction());
    }, [dispatch]);

    const redirectToLogin = useCallback(() => {
        const currentPath = window.location.pathname;
        const publicPaths = new Set(['/', '/register', '/login', '/admin-login']);
        if (publicPaths.has(currentPath)) return;

        const loginPath = currentPath.startsWith('/admin') ? '/admin-login' : '/login';
        window.location.replace(loginPath);
    }, []);

    const restoreSession = useCallback(async () => {
        const accessToken = migrateLegacyAuthTokens();

        if (!accessToken) {
            dispatch(restoreSessionFinished());
            return;
        }

        dispatch(restoreSessionStarted());

        try {
            const response = await api.get('accounts/me/');
            dispatch(loginAction({
                user: response.data.user || response.data,
                profile: response.data,
            }));
        } catch {
            // Profil doğrulanamıyorsa uygulama route ağacını hata ekranında kilitleme.
            // Bozuk/eski oturumu güvenli biçimde temizleyip login akışına dön.
            clearAuthTokens();
            dispatch(logoutAction());
            redirectToLogin();
        }
    }, [dispatch, redirectToLogin]);

    useEffect(() => {
        if (!bootstrapStarted.current) {
            bootstrapStarted.current = true;
            restoreSession();
        }

        const handleExpiredSession = () => {
            dispatch(logoutAction());
            redirectToLogin();
        };

        window.addEventListener('auth:session-expired', handleExpiredSession);
        return () => window.removeEventListener('auth:session-expired', handleExpiredSession);
    }, [dispatch, redirectToLogin, restoreSession]);

    return (
        <AuthContext.Provider value={{
            user,
            isAuthenticated,
            isInitializing,
            isLoading: isInitializing,
            retrySession: restoreSession,
            login,
            logout,
        }}>
            {children}
        </AuthContext.Provider>
    );
};

export const useAuth = () => useContext(AuthContext);
