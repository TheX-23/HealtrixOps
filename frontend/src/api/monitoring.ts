import { apiClient, unwrap } from './client';
import type { ApiEnvelope, HealthData, MonitoringEventPayload, SystemMetrics } from '@/types/api';

export const monitoringApi = {
  health: () => unwrap(apiClient.get<ApiEnvelope<HealthData>>('/api/health')),

  metrics: () => unwrap(apiClient.get<ApiEnvelope<SystemMetrics>>('/api/monitoring/metrics')),

  sendEvent: (payload: MonitoringEventPayload) =>
    unwrap(apiClient.post<ApiEnvelope<unknown>>('/api/monitoring/events', payload)),
};
