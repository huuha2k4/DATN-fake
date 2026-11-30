import { announceWebSession, getWebSessionEpoch } from './sessionSignal';
import axios, { type AxiosInstance } from 'axios';
import { clearQueryCache } from '../utils/queryCache';

const API_BASE_URL = import.meta.env.VITE_API_URL || '/api/v1';

// Create axios instance
const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

// Refresh tokens are rotated by the server. Multiple expired requests must share
// one refresh call; otherwise the later calls look like token reuse and revoke the session.
let refreshInFlight: { epoch: number; result: Promise<string> } | undefined;

export function refreshAccessToken(): Promise<string> {
  const epoch = getWebSessionEpoch();
  if (refreshInFlight?.epoch === epoch) return refreshInFlight.result;
  const previous = localStorage.getItem('refresh_token');
  const storedUser = localStorage.getItem('user');
  const stillCurrent = () => getWebSessionEpoch() === epoch && localStorage.getItem('refresh_token') === previous
    && localStorage.getItem('user') === storedUser;
  const endSession = () => {
    if (!stillCurrent()) return;
    clearQueryCache();
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
    announceWebSession(true);
    window.dispatchEvent(new Event('auth:logout'));
  };
  const rotate = async () => {
    if (getWebSessionEpoch() !== epoch || localStorage.getItem('user') !== storedUser) throw new Error('Session changed');
    const latest = localStorage.getItem('access_token');
    if (latest && previous !== localStorage.getItem('refresh_token')) return latest;
    if (!previous) { endSession(); throw new Error('Missing refresh token'); }
    try {
      const response = await axios.post(API_BASE_URL + '/auth/refresh', { refreshToken: previous }, { timeout: 10000 });
      if (!stillCurrent()) throw new Error('Session changed');
      const data = response.data?.data;
      const token = data?.access_token || data?.tokens?.access_token;
      if (!token) { endSession(); throw new Error('Missing access token'); }
      localStorage.setItem('access_token', token);
      const rotated = data?.refresh_token || data?.tokens?.refresh_token;
      if (rotated) localStorage.setItem('refresh_token', rotated);
      announceWebSession();
      return token;
    } catch (error) {
      if (axios.isAxiosError(error) && [400, 401, 403].includes(error.response?.status ?? 0)) endSession();
      throw error;
    }
  };
  const result = (navigator.locks ? navigator.locks.request('finora-auth-refresh', rotate) : rotate())
    .finally(() => { if (refreshInFlight?.result === result) refreshInFlight = undefined; });
  refreshInFlight = { epoch, result };
  return result;
}

// Request interceptor - add token to all requests
apiClient.interceptors.request.use(
  (config) => {
    Object.assign(config, { finoraSession: getWebSessionEpoch() });
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor - handle token expiration
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Only 401 Unauthorized indicates an expired/invalid access token.
    // 403 Forbidden (permission/RBAC denial) must not trigger token refresh or force logout.
    const isRefreshRequest = originalRequest?.url?.includes('/auth/refresh');
    if (error.response?.status === 401 && originalRequest && !originalRequest._retry && !isRefreshRequest
        && originalRequest.finoraSession === getWebSessionEpoch() && !originalRequest.signal?.aborted) {
      originalRequest._retry = true;

      try {
        const latest = localStorage.getItem('access_token');
        const accessToken = latest && originalRequest.headers.Authorization !== 'Bearer ' + latest
          ? latest : await refreshAccessToken();
        if (originalRequest.finoraSession !== getWebSessionEpoch() || originalRequest.signal?.aborted) throw error;
        originalRequest.headers.Authorization = `Bearer ${accessToken}`;
        return apiClient(originalRequest);
      } catch (refreshError) {
        return Promise.reject(originalRequest?.url?.startsWith('/finai/') ? error : refreshError);
      }
    }

    return Promise.reject(error);
  }
);

export const api = apiClient;
