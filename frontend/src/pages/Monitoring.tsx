import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { Database, Send, Server } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from 'recharts';
import { toast } from 'sonner';
import { monitoringApi } from '@/api/monitoring';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { useAppStore } from '@/store/useAppStore';
import { SpeedometerGauge } from '@/components/dashboard/SpeedometerGauge';
import { UptimeInstrument } from '@/components/dashboard/UptimeInstrument';
import { TopologyMap } from '@/components/dashboard/TopologyMap';
import type { SeverityLevel } from '@/types/api';

export function Monitoring() {
  const backendOnline = useAppStore((s) => s.backendOnline);
  const queryClient = useQueryClient();
  const pollingIntervalMs = useAppStore((s) => s.pollingIntervalMs);
  const setPollingIntervalMs = useAppStore((s) => s.setPollingIntervalMs);
  const metricHistory = useAppStore((s) => s.metricHistory);
  const pushMetricSample = useAppStore((s) => s.pushMetricSample);

  const [source, setSource] = useState('prod-web-01');
  const [eventType, setEventType] = useState('cpu_spike');
  const [title, setTitle] = useState('High CPU Utilization Alert');
  const [severity, setSeverity] = useState<SeverityLevel>('HIGH');
  const [description, setDescription] = useState('CPU utilization exceeded 90% threshold');

  const {
    data: metrics,
    dataUpdatedAt,
    isLoading: metricsLoading,
    error: metricsError,
    refetch: refetchMetrics,
  } = useQuery({
    queryKey: ['monitoring', 'metrics'],
    queryFn: monitoringApi.metrics,
    refetchInterval: pollingIntervalMs,
  });

  const { data: monitorStatus } = useQuery({
    queryKey: ['monitoring', 'status'],
    queryFn: monitoringApi.status,
    refetchInterval: pollingIntervalMs,
  });

  useEffect(() => {
    if (metrics) pushMetricSample(metrics);
  }, [metrics, pushMetricSample]);

  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: monitoringApi.health,
    refetchInterval: pollingIntervalMs,
  });

  const eventMutation = useMutation({
    mutationFn: monitoringApi.sendEvent,
    onSuccess: () => {
      toast.success('Test monitoring event submitted');
      queryClient.invalidateQueries({ queryKey: ['incidents'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const handleSendEvent = (e: React.FormEvent) => {
    e.preventDefault();
    eventMutation.mutate({
      event_type: eventType,
      metric_name: eventType,
      title: `[Simulation] ${title}`,
      description,
      source: `simulation:${source}`,
      severity,
      metrics: metrics
        ? { cpu_percent: metrics.cpu_percent, memory_percent: metrics.memory_percent }
        : undefined,
      timestamp: new Date().toISOString(),
    });
  };

  if (metricsError) {
    return <ErrorState message={(metricsError as Error).message} onRetry={() => refetchMetrics()} />;
  }
  if (metricsLoading) {
    return <LoadingSkeleton rows={4} />;
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-6"
    >
      {/* Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 glass-card rounded-2xl p-4">
        <div className="flex items-center gap-4 text-xs">
          <div className="flex items-center gap-2">
            <Server className="w-4 h-4 text-[#00E5A0]" />
            <span className="text-[#94A3B8]">Backend:</span>
            <span className="font-semibold text-[#F1F5F9] capitalize">{health?.status || '—'}</span>
          </div>
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-[#00E5FF]" />
            <span className="text-[#94A3B8]">Database:</span>
            <span className="font-semibold text-[#F1F5F9] capitalize">{health?.database || '—'}</span>
          </div>
          <div className="text-[#94A3B8] hidden sm:block">
            Last updated: {dataUpdatedAt ? new Date(dataUpdatedAt).toLocaleTimeString() : '—'}
          </div>
          {monitorStatus && (
            <div className="text-[#94A3B8] hidden md:block">
              Auto-Detect:{' '}
              <span className={monitorStatus.running ? 'text-[#00E5A0]' : 'text-[#F59E0B]'}>
                {monitorStatus.running ? 'Active' : monitorStatus.monitoring_enabled ? 'Idle' : 'Disabled'}
              </span>{' '}
              ({monitorStatus.total_incidents_created} created, {monitorStatus.total_deduplicated} deduped)
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span className="text-[#94A3B8]">Polling:</span>
          <select
            value={pollingIntervalMs}
            onChange={(e) => setPollingIntervalMs(Number(e.target.value))}
            className="px-2.5 py-1.5 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
          >
            <option value={2000}>2s</option>
            <option value={5000}>5s</option>
            <option value={10000}>10s</option>
            <option value={30000}>30s</option>
          </select>
        </div>
      </div>

      {/* Current Metrics Instrument Cluster */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <SpeedometerGauge
          label="CPU Utilization"
          value={metrics?.cpu_percent}
          accentColor="#22D3EE"
          disconnected={!backendOnline}
          subtitle="Host CPU (Psutil)"
        />
        <SpeedometerGauge
          label="Memory Usage"
          value={metrics?.memory_percent}
          accentColor="#F59E0B"
          disconnected={!backendOnline}
          subtitle="Host RAM (Psutil)"
        />
        <SpeedometerGauge
          label="Disk Usage"
          value={metrics?.disk_percent}
          accentColor="#10B981"
          disconnected={!backendOnline}
          subtitle="Host Filesystem"
        />
        <UptimeInstrument
          uptimeSeconds={metrics?.uptime_seconds}
          disconnected={!backendOnline}
        />
      </div>

      <TopologyMap
        backendHealthy={health?.status === 'healthy'}
        dbConnected={health?.database === 'connected'}
        hasCriticalIncident={false}
      />

      {/* Live Chart + Test Event Form */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 glass-card rounded-2xl p-5">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-[#F1F5F9]">Live Telemetry Stream</h2>
            <p className="text-xs text-[#94A3B8]">
              In-memory session samples ({metricHistory.length}/30 collected)
            </p>
          </div>
          <div className="h-72">
            {metricHistory.length === 0 ? (
              <EmptyState
                title="Collecting telemetry samples"
                description="Metric history will appear as polling samples arrive."
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={metricHistory}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1B3045" vertical={false} />
                  <XAxis dataKey="capturedAt" stroke="#94A3B8" fontSize={11} />
                  <YAxis domain={[0, 100]} stroke="#94A3B8" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0A1929',
                      borderColor: '#1B3045',
                      borderRadius: '12px',
                      fontSize: '12px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  <Line type="monotone" dataKey="cpu_percent" name="CPU %" stroke="#00E5FF" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="memory_percent" name="Memory %" stroke="#8B5CF6" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="disk_percent" name="Disk %" stroke="#00E5A0" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-[#F1F5F9]">Simulate Monitoring Event</h2>
          <p className="text-xs text-[#94A3B8] mb-4">
            Sends a test payload to <code className="text-[#00E5FF]">/api/monitoring/events</code>
          </p>
          <form onSubmit={handleSendEvent} className="space-y-3 text-xs">
            <div>
              <label className="block text-[#94A3B8] mb-1">Source</label>
              <input
                value={source}
                onChange={(e) => setSource(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                required
              />
            </div>
            <label className="block text-[#94A3B8]">
              Event type
              <input value={eventType} onChange={(e) => setEventType(e.target.value)} required
                className="mt-1 w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]" />
            </label>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[#94A3B8] mb-1">Title</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                  required
                />
              </div>
              <div>
                <label className="block text-[#94A3B8] mb-1">Severity</label>
                <select
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value as SeverityLevel)}
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                >
                  <option value="CRITICAL">CRITICAL</option>
                  <option value="HIGH">HIGH</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="LOW">LOW</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-[#94A3B8] mb-1">Description</label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={3}
                className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                required
              />
            </div>
            <button
              type="submit"
              disabled={eventMutation.isPending}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#00E5FF] text-[#030B17] font-semibold cursor-pointer"
            >
              <Send className="w-3.5 h-3.5" />
              {eventMutation.isPending ? 'Sending...' : 'Send Test Event'}
            </button>
          </form>
        </div>
      </div>
    </motion.div>
  );
}
