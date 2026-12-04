import { apiClient, unwrap } from './client';
import type { AnalyticsOverview, AnalyticsTrendPoint, ApiEnvelope } from '@/types/api';

export const analyticsApi = {
  overview: () => unwrap(apiClient.get<ApiEnvelope<AnalyticsOverview>>('/api/analytics/overview')),

  trends: () => unwrap(apiClient.get<ApiEnvelope<AnalyticsTrendPoint[]>>('/api/analytics/trends')),
};
