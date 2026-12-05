import { apiClient, unwrap } from './client';
import type {
  ApiEnvelope,
  HealthData,
  MonitoringEventPayload,
  MonitoringStatus,
  SystemMetrics,
} from '@/types/api';

export interface AIStatusData {
  primary_provider: string;
  fallback_provider: string;
  primary_available: boolean;
  fallback_available: boolean;
  api_verified: Record<string, boolean>;
  last_successful_provider?: string | null;
  rule_based_fallback_enabled: boolean;
}

function readMetric(...values: unknown[]): number | null {
  return values.find((value): value is number => typeof value === 'number' && Number.isFinite(value)) ?? null;
}

export const monitoringApi = {
  health: () => unwrap(apiClient.get<ApiEnvelope<HealthData>>('/api/health')),

  aiStatus: async (): Promise<AIStatusData> => {
    const { data } = await apiClient.get<AIStatusData>('/api/ai/status');
    return data;
  },

  metrics: async (): Promise<SystemMetrics> => {
    const raw = await unwrap(
      apiClient.get<ApiEnvelope<SystemMetrics & Record<string, unknown>>>('/api/monitoring/metrics'),
    );
    return {
      ...raw,
      cpu_percent: readMetric(raw.cpu_percent, raw.cpu_usage_percent),
      memory_percent: readMetric(raw.memory_percent, raw.memory_usage_percent),
      disk_percent: readMetric(raw.disk_percent, raw.disk_usage_percent),
      uptime_seconds: readMetric(raw.uptime_seconds, raw.system_uptime_seconds),
    };
  },

  status: () => unwrap(apiClient.get<ApiEnvelope<MonitoringStatus>>('/api/monitoring/status')),

  sendEvent: (payload: MonitoringEventPayload) =>
    unwrap(apiClient.post<ApiEnvelope<unknown>>('/api/monitoring/events', payload)),
};
