import { apiClient, unwrap } from './client';
import type {
  ApiEnvelope,
  AuditLog,
  Incident,
  IncidentCreatePayload,
  IncidentUpdatePayload,
} from '@/types/api';

export interface IncidentFilters {
  severity?: string;
  status?: string;
  category?: string;
}

export const incidentsApi = {
  list: (filters?: IncidentFilters) =>
    unwrap(
      apiClient.get<ApiEnvelope<Incident[]>>('/api/incidents', {
        params: filters,
      })
    ),

  get: (id: number | string) =>
    unwrap(apiClient.get<ApiEnvelope<Incident>>(`/api/incidents/${id}`)),

  create: (payload: IncidentCreatePayload) =>
    unwrap(apiClient.post<ApiEnvelope<Incident>>('/api/incidents', payload)),

  update: (id: number | string, payload: IncidentUpdatePayload) =>
    unwrap(apiClient.patch<ApiEnvelope<Incident>>(`/api/incidents/${id}`, payload)),

  remove: (id: number | string) =>
    unwrap(apiClient.delete<ApiEnvelope<{ deleted?: boolean }>>(`/api/incidents/${id}`)),

  auditLogs: (id: number | string) =>
    unwrap(apiClient.get<ApiEnvelope<AuditLog[]>>(`/api/incidents/${id}/audit-logs`)),
};
