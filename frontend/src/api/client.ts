import axios, { AxiosError } from 'axios';
import { useAppStore } from '@/store/useAppStore';
import type { ApiEnvelope } from '@/types/api';

export class ApiError extends Error {
  status?: number;
  details?: unknown;

  constructor(message: string, status?: number, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

export function isLocalHostUrl(urlStr: string): boolean {
  try {
    const parsed = new URL(urlStr);
    return parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1';
  } catch {
    return true;
  }
}

export const apiClient = axios.create({
  timeout: 12000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const { apiBaseUrl, authToken } = useAppStore.getState();
  const baseUrl = apiBaseUrl.replace(/\/+$/, '');
  if (!isLocalHostUrl(baseUrl) && !baseUrl.startsWith('https://')) {
    return Promise.reject(
      new ApiError('HTTPS is required for non-local backend API connections.', 0)
    );
  }
  config.baseURL = baseUrl;

  if (authToken && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${authToken}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => {
    useAppStore.getState().setBackendOnline(true);
    return response;
  },
  (error: AxiosError<{ message?: string; detail?: unknown; data?: unknown }>) => {
    if (!error.response) {
      useAppStore.getState().setBackendOnline(false);
      return Promise.reject(
        new ApiError('Backend server is unreachable. Check your connection or API URL.', 0)
      );
    }

    const status = error.response.status;
    const payload = error.response.data;
    const msg =
      payload?.message ||
      (typeof payload?.detail === 'string' ? payload.detail : null) ||
      error.message ||
      `Request failed with status ${status}`;

    const requestUrl = error.config?.url || '';
    if (status === 401 && !requestUrl.includes('/api/auth/login')) {
      useAppStore
        .getState()
        .clearAuthSession('Authentication required or token rejected. Please sign in.');
    }

    return Promise.reject(new ApiError(msg, status, payload?.data ?? payload?.detail));
  }
);

export async function unwrap<T>(promise: Promise<{ data: ApiEnvelope<T> }>): Promise<T> {
  const res = await promise;
  if (res.data && typeof res.data === 'object' && 'data' in res.data) {
    if (res.data.success === false) {
      throw new ApiError(res.data.message || 'Operation failed', 400, res.data.data);
    }
    return res.data.data;
  }
  return res.data as unknown as T;
}
