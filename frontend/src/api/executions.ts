import { apiClient, unwrap } from './client';
import type { ApiEnvelope, Execution } from '@/types/api';

export const executionsApi = {
  list: () => unwrap(apiClient.get<ApiEnvelope<Execution[]>>('/api/executions')),

  get: (id: number | string) =>
    unwrap(apiClient.get<ApiEnvelope<Execution>>(`/api/executions/${id}`)),
};
