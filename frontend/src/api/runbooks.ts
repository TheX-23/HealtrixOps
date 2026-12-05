import { apiClient, unwrap } from './client';
import { normalizeExecution, type ExecutionResponse } from './executions';
import type { ApiEnvelope, Runbook, RunbookExecutePayload } from '@/types/api';

export const runbooksApi = {
  list: () => unwrap(apiClient.get<ApiEnvelope<Runbook[]>>('/api/runbooks')),

  get: (id: string) => unwrap(apiClient.get<ApiEnvelope<Runbook>>(`/api/runbooks/${id}`)),

  execute: async (payload: RunbookExecutePayload) =>
    normalizeExecution(await unwrap(apiClient.post<ApiEnvelope<ExecutionResponse>>('/api/runbooks/execute', payload))),
};
