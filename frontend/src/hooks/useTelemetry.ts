import { useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { monitoringApi } from '@/api/monitoring';
import { useAppStore } from '@/store/useAppStore';

export function useTelemetry() {
  const interval = useAppStore((state) => state.pollingIntervalMs);
  const online = useAppStore((state) => state.backendOnline);
  const record = useAppStore((state) => state.pushMetricSample);
  const query = useQuery({
    queryKey: ['monitoring', 'metrics'],
    queryFn: monitoringApi.metrics,
    refetchInterval: interval,
    staleTime: interval,
    retry: false,
  });
  const sample = query.data;
  useEffect(() => {
    if (sample) record(sample);
  }, [sample, record]);
  return {
    ...query,
    telemetryState: !online ? 'Offline' as const : query.isError ? 'Stale' as const :
      sample ? 'Live' as const : 'Waiting' as const,
  };
}
