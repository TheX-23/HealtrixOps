import { apiClient, unwrap } from './client';
import type { ApiEnvelope, Execution } from '@/types/api';

export interface ExecutionResponse extends Omit<Execution, 'runbook_id' | 'status'> {
  runbook_id?: string | null;
  runbook_name?: string;
  execution_status?: string;
  status?: string;
  error_reason?: string | null;
}

export function normalizeExecution(row: ExecutionResponse): Execution {
  return {
    ...row,
    runbook_id: row.runbook_id ?? row.runbook_name ?? '',
    status: row.execution_status ?? row.status ?? 'UNKNOWN',
    error: row.error_reason ?? row.error,
  };
}

export const executionsApi = {
  list: async () => {
    const rows = await unwrap(apiClient.get<ApiEnvelope<ExecutionResponse[]>>('/api/executions'));
    return rows.map(normalizeExecution);
  },
  get: async (id: number | string) => {
    const row = await unwrap(apiClient.get<ApiEnvelope<ExecutionResponse>>(`/api/executions/${id}`));
    return normalizeExecution(row);
  },
};
