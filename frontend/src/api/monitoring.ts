import { apiClient, unwrap } from './client';
import type { ApiEnvelope, HealthData, Incident, MonitoringEventPayload, SystemMetrics } from '@/types/api';

function reading(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null;
}

export interface AIStatusData {
  primary_provider: string;
  fallback_provider: string;
  primary_available: boolean;
  fallback_available: boolean;
  api_verified: Record<string, boolean>;
  last_successful_provider?: string | null;
  rule_based_fallback_enabled: boolean;
}

export const monitoringApi = {
  health: () => unwrap(apiClient.get<ApiEnvelope<HealthData>>('/api/health')),

  aiStatus: async (): Promise<AIStatusData> => {
    const { data } = await apiClient.get<AIStatusData>('/api/ai/status');
    return data;
  },

  metrics: async (): Promise<SystemMetrics> => {
    const raw = await unwrap(apiClient.get<ApiEnvelope<Partial<SystemMetrics>>>('/api/monitoring/metrics'));
    return {
      ...raw,
      cpu_percent: reading(raw.cpu_percent ?? raw.cpu_usage_percent),
      memory_percent: reading(raw.memory_percent ?? raw.memory_usage_percent),
      disk_percent: reading(raw.disk_percent ?? raw.disk_usage_percent),
      uptime_seconds: reading(raw.uptime_seconds ?? raw.system_uptime_seconds),
    };
  },

  sendEvent: (payload: MonitoringEventPayload) =>
    unwrap(apiClient.post<ApiEnvelope<Incident>>('/api/monitoring/events', payload)),
};
