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

export const apiClient = axios.create({
  timeout: 12000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const baseUrl = useAppStore.getState().apiBaseUrl.replace(/\/+$/, '');
  config.baseURL = baseUrl;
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
