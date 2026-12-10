import axios from 'axios';

const configuredBaseUrl =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? 'http://localhost:8000/api/' : '/api/');

export const API_BASE_URL = `${configuredBaseUrl.replace(/\/+$/, '')}/`;

const LEGACY_ACCESS_KEYS = ['access', 'adminToken'];
const LEGACY_REFRESH_KEYS = ['refresh'];
let refreshPromise = null;
let isRedirectingToLogin = false;

export const migrateLegacyAuthTokens = () => {
  let accessToken = localStorage.getItem('access_token');
  let refreshToken = localStorage.getItem('refresh_token');

  if (!accessToken) {
    accessToken = LEGACY_ACCESS_KEYS
      .map((key) => localStorage.getItem(key))
      .find(Boolean) || '';
    if (accessToken) localStorage.setItem('access_token', accessToken);
  }

  if (!refreshToken) {
    refreshToken = LEGACY_REFRESH_KEYS
      .map((key) => localStorage.getItem(key))
      .find(Boolean) || '';
    if (refreshToken) localStorage.setItem('refresh_token', refreshToken);
  }

  [...LEGACY_ACCESS_KEYS, ...LEGACY_REFRESH_KEYS].forEach((key) => {
    localStorage.removeItem(key);
  });

  return accessToken;
};

export const storeAuthTokens = (accessToken, refreshToken) => {
  isRedirectingToLogin = false;
  [...LEGACY_ACCESS_KEYS, ...LEGACY_REFRESH_KEYS].forEach((key) => {
    localStorage.removeItem(key);
  });

  if (accessToken) localStorage.setItem('access_token', accessToken);
  if (refreshToken) localStorage.setItem('refresh_token', refreshToken);
};

const SESSION_STORAGE_KEYS_TO_CLEAR = [
  'studentName',
  'instructorName',
  'is_active',
  'last_read_announcement_id',
];
export const EXAM_DRAFT_STORAGE_PREFIX = 'tomer_exam_draft_';

export const clearExamDraftsFromSessionStorage = () => {
  try {
    if (typeof sessionStorage === 'undefined') return;
    const keysToRemove = [];
    for (let i = 0; i < sessionStorage.length; i += 1) {
      const key = sessionStorage.key(i);
      if (key && key.startsWith(EXAM_DRAFT_STORAGE_PREFIX)) {
        keysToRemove.push(key);
      }
    }
    keysToRemove.forEach((key) => sessionStorage.removeItem(key));
  } catch {
    // Depolama kısıtlı ortamlarda sessizce devam edilir.
  }
};

export const clearAuthTokens = () => {
  [
    'access_token',
    'refresh_token',
    ...LEGACY_ACCESS_KEYS,
    ...LEGACY_REFRESH_KEYS,
    ...SESSION_STORAGE_KEYS_TO_CLEAR,
  ].forEach((key) => localStorage.removeItem(key));
  clearExamDraftsFromSessionStorage();
};

export const getStoredAccessToken = () => localStorage.getItem('access_token') || '';

const decodeJwtPayload = (token) => {
  try {
    const payload = token.split('.')[1];
    if (!payload) return null;
    const normalized = payload.replace(/-/g, '+').replace(/_/g, '/');
    const padded = normalized.padEnd(Math.ceil(normalized.length / 4) * 4, '=');
    return JSON.parse(window.atob(padded));
  } catch {
    return null;
  }
};

const isJwtToken = (token) => {
  if (typeof token !== 'string' || token.split('.').length !== 3) return false;
  return Boolean(decodeJwtPayload(token));
};

const API_TIMEOUT_MS = 15000;

const hasDefinitiveInvalidTokenResponse = (data) => {
  const messages = Array.isArray(data?.messages) ? data.messages : [];
  const searchable = [
    data?.code,
    data?.detail,
    data?.error,
    ...messages.flatMap((message) => [message?.code, message?.message]),
  ]
    .filter(Boolean)
    .join(' ')
    .toLocaleLowerCase('en-US');

  return (
    /\btoken(?:\s+is)?\s+expired\b/.test(searchable) ||
    /\bexpired\s+token\b/.test(searchable) ||
    searchable.includes('token_expired') ||
    searchable.includes('token_not_valid') ||
    searchable.includes('blacklisted') ||
    /\btoken(?:\s+is)?\s+invalid\b/.test(searchable)
  );
};

const getRequestBearerToken = (config) => {
  const headers = config?.headers;
  const authorization =
    headers?.get?.('Authorization') ||
    headers?.Authorization ||
    headers?.authorization ||
    '';

  if (typeof authorization !== 'string') return '';
  const match = authorization.match(/^Bearer\s+(.+)$/i);
  return match?.[1]?.trim() || '';
};

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: API_TIMEOUT_MS,
  headers: {
    Accept: 'application/json',
  },
});

api.interceptors.request.use(
  (config) => {
    if (config.skipAuth) {
      config.headers.delete?.('Authorization');
      delete config.headers.Authorization;
      delete config.headers.authorization;
    } else {
      const accessToken = localStorage.getItem('access_token');
      if (accessToken) {
        config.headers.Authorization = `Bearer ${accessToken}`;
      }
    }

    const isFormDataRequest =
      typeof FormData !== 'undefined' && config.data instanceof FormData;

    if (isFormDataRequest) {
      // Boundary bilgisini tarayıcı/Axios üretmelidir. Varsayılan veya daha önce
      // eklenmiş bir JSON/multipart başlığı dosya gövdesini bozmasın.
      config.headers.delete?.('Content-Type');
      delete config.headers['Content-Type'];
    } else if (config.data !== undefined && !config.headers.get?.('Content-Type')) {
      config.headers.set?.('Content-Type', 'application/json');
    }
    return config;
  },
  (error) => Promise.reject(error),
);

const expireSession = () => {
  clearAuthTokens();
  window.dispatchEvent(new CustomEvent('auth:session-expired'));

  const adminPath = window.location.pathname.startsWith('/admin');
  const loginPath = adminPath ? '/admin-login' : '/login';
  if (window.location.pathname !== loginPath && !isRedirectingToLogin) {
    isRedirectingToLogin = true;
    window.location.replace(loginPath);
  }
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status !== 401 || !originalRequest || originalRequest.skipAuth) {
      return Promise.reject(error);
    }

    const sentAccessToken = getRequestBearerToken(originalRequest);
    const currentAccessToken = getStoredAccessToken();
    const responseData = error.response?.data;

    if (!isJwtToken(sentAccessToken)) {
      return Promise.reject(error);
    }

    // Paralel isteklerden biri token'ı zaten yenilediyse, geciken 401 isteğini
    // yeni access_token ile otomatik olarak 1 kez yeniden dene (race condition koruması).
    if (sentAccessToken !== currentAccessToken) {
      if (isJwtToken(currentAccessToken) && !originalRequest._retry) {
        originalRequest._retry = true;
        originalRequest.headers.Authorization = `Bearer ${currentAccessToken}`;
        return api(originalRequest);
      }
      return Promise.reject(error);
    }

    if (!hasDefinitiveInvalidTokenResponse(responseData)) {
      return Promise.reject(error);
    }

    const refreshToken = localStorage.getItem('refresh_token');
    const canRefresh =
      isJwtToken(refreshToken) &&
      !originalRequest._retry;

    if (canRefresh) {
      originalRequest._retry = true;
      if (!refreshPromise) {
        refreshPromise = axios
          .post(
            `${API_BASE_URL}token/refresh/`,
            { refresh: refreshToken },
            { timeout: API_TIMEOUT_MS },
          )
          .then((response) => {
            storeAuthTokens(response.data.access, response.data.refresh || refreshToken);
            return response.data.access;
          })
          .finally(() => {
            refreshPromise = null;
          });
      }

      try {
        const renewedAccessToken = await refreshPromise;
        originalRequest.headers.Authorization = `Bearer ${renewedAccessToken}`;
        return api(originalRequest);
      } catch (refreshError) {
        const status = refreshError.response?.status;
        const isTerminalRefreshFailure =
          status === 400 || status === 401 || status === 403 || status === 500;

        if (
          isTerminalRefreshFailure &&
          getStoredAccessToken() === sentAccessToken
        ) {
          expireSession();
        }
        return Promise.reject(refreshError);
      }
    }

    expireSession();
    return Promise.reject(error);
  },
);

export { api };
export default api;
