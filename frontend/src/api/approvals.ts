import { apiClient, unwrap } from './client';
import type { ApiEnvelope, Approval, ApprovalDecisionPayload } from '@/types/api';

export const approvalsApi = {
  list: async (): Promise<Approval[]> => {
    const rows = await unwrap(
      apiClient.get<ApiEnvelope<Array<Record<string, unknown>>>>('/api/approvals')
    );
    return (rows || []).map((r) => ({
      id: Number(r.id),
      incident_id: Number(r.incident_id),
      runbook_id: String(r.runbook_id ?? r.requested_action ?? '—'),
      status: String(r.status ?? r.approval_status ?? 'PENDING'),
      risk_level: r.risk_level ? String(r.risk_level) : undefined,
      requested_by: r.requested_by ? String(r.requested_by) : undefined,
      actor: r.actor ? String(r.actor) : r.approved_by ? String(r.approved_by) : null,
      comment: r.decision_comment ? String(r.decision_comment) : r.comment ? String(r.comment) : null,
      created_at: String(r.created_at ?? ''),
      decided_at: r.decided_at ? String(r.decided_at) : r.approved_at ? String(r.approved_at) : null,
    }));
  },

  approve: (id: number | string, payload: ApprovalDecisionPayload) =>
    unwrap(apiClient.post<ApiEnvelope<Approval>>(`/api/approvals/${id}/approve`, payload)),

  reject: (id: number | string, payload: ApprovalDecisionPayload) =>
    unwrap(apiClient.post<ApiEnvelope<Approval>>(`/api/approvals/${id}/reject`, payload)),
};
