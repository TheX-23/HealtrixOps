import { apiClient, unwrap } from './client';
import type { ApiEnvelope, Execution, Runbook, RunbookExecutePayload } from '@/types/api';

export const runbooksApi = {
  list: () => unwrap(apiClient.get<ApiEnvelope<Runbook[]>>('/api/runbooks')),

  get: (id: string) => unwrap(apiClient.get<ApiEnvelope<Runbook>>(`/api/runbooks/${id}`)),

  execute: (payload: RunbookExecutePayload) =>
    unwrap(apiClient.post<ApiEnvelope<Execution>>('/api/runbooks/execute', payload)),
};
