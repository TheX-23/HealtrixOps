import { apiClient, unwrap } from './client';
import type { ApiEnvelope, Execution } from '@/types/api';

export function normalizeExecution(execution: Execution): Execution {
  return {
    ...execution,
    status: execution.execution_status ?? execution.status,
    error: execution.error_reason ?? execution.error,
  };
}

export const executionsApi = {
  list: async () => (await unwrap(apiClient.get<ApiEnvelope<Execution[]>>('/api/executions'))).map(normalizeExecution),

  get: async (id: number | string) =>
    normalizeExecution(await unwrap(apiClient.get<ApiEnvelope<Execution>>(`/api/executions/${id}`))),
};
