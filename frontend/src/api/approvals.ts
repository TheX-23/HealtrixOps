import { apiClient, unwrap } from './client';
import type { ApiEnvelope, Approval, ApprovalDecisionPayload } from '@/types/api';

export const approvalsApi = {
  list: () => unwrap(apiClient.get<ApiEnvelope<Approval[]>>('/api/approvals')),

  approve: (id: number | string, payload: ApprovalDecisionPayload) =>
    unwrap(apiClient.post<ApiEnvelope<Approval>>(`/api/approvals/${id}/approve`, payload)),

  reject: (id: number | string, payload: ApprovalDecisionPayload) =>
    unwrap(apiClient.post<ApiEnvelope<Approval>>(`/api/approvals/${id}/reject`, payload)),
};
