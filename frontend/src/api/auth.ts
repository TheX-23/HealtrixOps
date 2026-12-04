import { apiClient, unwrap } from './client';
import type { ApiEnvelope } from '@/types/api';

export interface AuthSessionInfo {
  actor: string;
  role: string;
}

export const authApi = {
  login: (token: string) =>
    unwrap(
      apiClient.post<ApiEnvelope<AuthSessionInfo>>(
        '/api/auth/login',
        {},
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      )
    ),

  session: () => unwrap(apiClient.get<ApiEnvelope<AuthSessionInfo>>('/api/auth/session')),
};
