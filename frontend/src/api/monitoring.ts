import { apiClient, unwrap } from './client';
import type { ApiEnvelope, HealthData, MonitoringEventPayload, SystemMetrics } from '@/types/api';

export const monitoringApi = {
  health: () => unwrap(apiClient.get<ApiEnvelope<HealthData>>('/api/health')),

  metrics: async (): Promise<SystemMetrics> => {
    const raw = await unwrap(apiClient.get<ApiEnvelope<Record<string, unknown>>>('/api/monitoring/metrics'));
    return {
      ...raw,
      cpu_percent: Number(raw.cpu_percent ?? raw.cpu_usage_percent ?? 0),
      memory_percent: Number(raw.memory_percent ?? raw.memory_usage_percent ?? 0),
      disk_percent: Number(raw.disk_percent ?? raw.disk_usage_percent ?? 0),
      uptime_seconds: Number(raw.uptime_seconds ?? raw.system_uptime_seconds ?? 0),
    };
  },

  sendEvent: (payload: MonitoringEventPayload) =>
    unwrap(apiClient.post<ApiEnvelope<unknown>>('/api/monitoring/events', payload)),
};
