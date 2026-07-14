/* eslint-disable react-refresh/only-export-components */
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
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
    const [bootstrapError, setBootstrapError] = useState('');

    const login = useCallback((userData) => {
        setBootstrapError('');
        dispatch(loginAction(userData));
    }, [dispatch]);

    const logout = useCallback(() => {
        clearAuthTokens();
        setBootstrapError('');
        dispatch(logoutAction());
    }, [dispatch]);

    const restoreSession = useCallback(async () => {
        const accessToken = migrateLegacyAuthTokens();
        setBootstrapError('');

        if (!accessToken) {
            dispatch(restoreSessionFinished());
            return;
        }

        dispatch(restoreSessionStarted());

        try {
            const response = await api.get('accounts/profile/');
            dispatch(loginAction({
                user: response.data.user,
                profile: response.data,
            }));
        } catch (error) {
            // Interceptor yalnızca doğrulanmış token-expired yanıtında tokenları siler.
            // Ağ/veritabanı hatasında mevcut oturumu korur ve kullanıcıya tekrar denetir.
            if (!localStorage.getItem('access_token')) {
                dispatch(logoutAction());
            } else {
                dispatch(restoreSessionFinished());
                setBootstrapError(
                    error.response?.data?.detail ||
                    'Oturum bilgileri yenilenemedi. Bağlantınızı kontrol edip tekrar deneyin.'
                );
            }
        }
    }, [dispatch]);

    useEffect(() => {
        if (!bootstrapStarted.current) {
            bootstrapStarted.current = true;
            restoreSession();
        }

        const handleExpiredSession = () => {
            setBootstrapError('');
            dispatch(logoutAction());
        };

        window.addEventListener('auth:session-expired', handleExpiredSession);
        return () => window.removeEventListener('auth:session-expired', handleExpiredSession);
    }, [dispatch, restoreSession]);

    return (
        <AuthContext.Provider value={{
            user,
            isAuthenticated,
            isInitializing,
            isLoading: isInitializing,
            bootstrapError,
            retrySession: restoreSession,
            login,
            logout,
        }}>
            {children}
        </AuthContext.Provider>
    );
};

export const useAuth = () => useContext(AuthContext);
