import { apiClient, unwrap } from './client';
import type { AnalyticsOverview, AnalyticsTrendPoint, ApiEnvelope } from '@/types/api';

export const analyticsApi = {
  overview: () => unwrap(apiClient.get<ApiEnvelope<AnalyticsOverview>>('/api/analytics/overview')),

  trends: async (): Promise<AnalyticsTrendPoint[]> => {
    const rows = await unwrap(
      apiClient.get<ApiEnvelope<Array<{ date: string; total: number; CRITICAL: number; HIGH: number; MEDIUM: number; LOW: number }>>>('/api/analytics/trends')
    );
    return rows.map(({ date, total, CRITICAL, HIGH, MEDIUM, LOW }) => ({
      date, total, critical: CRITICAL, high: HIGH, medium: MEDIUM, low: LOW,
    }));
  },
};
