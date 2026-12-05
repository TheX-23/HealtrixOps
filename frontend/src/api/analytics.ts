import { apiClient, unwrap } from './client';
import type { AnalyticsOverview, AnalyticsTrendPoint, ApiEnvelope } from '@/types/api';

type TrendResponse = Omit<AnalyticsTrendPoint, 'critical' | 'high' | 'medium' | 'low'> &
  Partial<Pick<AnalyticsTrendPoint, 'critical' | 'high' | 'medium' | 'low'>> &
  Partial<Record<'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW', number>>;

export const analyticsApi = {
  overview: () => unwrap(apiClient.get<ApiEnvelope<AnalyticsOverview>>('/api/analytics/overview')),

  trends: async (): Promise<AnalyticsTrendPoint[]> => {
    const rows = await unwrap(apiClient.get<ApiEnvelope<TrendResponse[]>>('/api/analytics/trends'));
    return rows.map((row) => ({
      date: row.date,
      total: row.total,
      critical: row.critical ?? row.CRITICAL ?? 0,
      high: row.high ?? row.HIGH ?? 0,
      medium: row.medium ?? row.MEDIUM ?? 0,
      low: row.low ?? row.LOW ?? 0,
    }));
  },
};
