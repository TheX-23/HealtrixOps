import { apiClient, unwrap } from './client';
import type { ApiEnvelope, Approval } from '@/types/api';

export const approvalsApi = {
  list: () => unwrap(apiClient.get<ApiEnvelope<Approval[]>>('/api/approvals')),
  decide: (id: number, action: 'approve' | 'reject', comment: string) =>
    unwrap(apiClient.post<ApiEnvelope<Approval>>('/api/approvals/' + id + '/' + action, { comment })),
};
