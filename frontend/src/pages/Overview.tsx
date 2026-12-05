import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  ShieldAlert,
  CheckCircle2,
  ArrowRight,
  Database,
  Server,
  Zap,
  ExternalLink,
} from 'lucide-react';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
} from 'recharts';
import { analyticsApi } from '@/api/analytics';
import { incidentsApi } from '@/api/incidents';
import { monitoringApi } from '@/api/monitoring';
import { useAppStore } from '@/store/useAppStore';
import { SeverityBadge, StatusBadge, RiskBadge } from '@/components/common/Badges';
import { LoadingSkeleton, ErrorState, EmptyState } from '@/components/common/StateViews';
import { motion } from 'framer-motion';
import { AICoreOrb, mapStatusToCoreState } from '@/components/dashboard/AICoreOrb';
import { NeuralSphere } from '@/components/dashboard/NeuralSphere';
import { SpeedometerGauge } from '@/components/dashboard/SpeedometerGauge';
import { UptimeInstrument } from '@/components/dashboard/UptimeInstrument';
import { TopologyMap } from '@/components/dashboard/TopologyMap';
import { IncidentSimulator } from '@/components/dashboard/IncidentSimulator';
import { cn, formatRelativeTime } from '@/utils/format';

const PIPELINE_STAGES = [
  { key: 'DETECTED', label: 'Detection' },
  { key: 'ANALYZING', label: 'AI Diagnosis' },
  { key: 'RUNBOOK', label: 'Runbook Selection' },
  { key: 'PENDING_APPROVAL', label: 'Approval' },
  { key: 'EXECUTING', label: 'Execution' },
  { key: 'RESOLVED', label: 'Resolution' },
];

function getStageIndex(status?: string): number {
  const s = (status || '').toUpperCase();
  if (s === 'DETECTED') return 0;
  if (s === 'ANALYZING') return 1;
  if (s === 'PENDING_APPROVAL') return 3;
  if (s === 'APPROVED' || s === 'EXECUTING') return 4;
  if (s === 'RESOLVED') return 5;
  if (s === 'FAILED' || s === 'ESCALATED') return 4;
  return 0;
}

export function Overview() {
  const navigate = useNavigate();
  const pollingIntervalMs = useAppStore((s) => s.pollingIntervalMs);
  const backendOnline = useAppStore((s) => s.backendOnline);
  const pushMetricSample = useAppStore((s) => s.pushMetricSample);
  const activityFeed = useAppStore((s) => s.activityFeed);
  const globalSearch = useAppStore((s) => s.globalSearch);
  const [trendRange, setTrendRange] = useState<'all' | '7d' | '3d'>('all');

  const { data: metrics } = useQuery({
    queryKey: ['monitoring', 'metrics'],
    queryFn: monitoringApi.metrics,
    refetchInterval: pollingIntervalMs,
  });

  useEffect(() => {
    if (metrics) {
      pushMetricSample(metrics);
    }
  }, [metrics, pushMetricSample]);

  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: monitoringApi.health,
    refetchInterval: 15000,
  });

  const {
    data: overview,
    isLoading: overviewLoading,
    error: overviewError,
    refetch: refetchOverview,
  } = useQuery({
    queryKey: ['analytics', 'overview'],
    queryFn: analyticsApi.overview,
    refetchInterval: 15000,
  });

  const { data: incidents, isLoading: incidentsLoading, error: incidentsError } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => incidentsApi.list(),
    refetchInterval: 15000,
  });

  const filteredTrends = useMemo(() => {
    const list = incidents || [];
    const toDateKey = (d: Date) => d.toISOString().slice(0, 10);

    const byDate: Record<
      string,
      { date: string; total: number; critical: number; high: number; medium: number; low: number }
    > = {};

    const ensureDay = (key: string) => {
      if (!byDate[key]) {
        byDate[key] = { date: key, total: 0, critical: 0, high: 0, medium: 0, low: 0 };
      }
      return byDate[key];
    };

    if (trendRange === '7d' || trendRange === '3d') {
      const days = trendRange === '7d' ? 7 : 3;
      const today = new Date();
      for (let i = days - 1; i >= 0; i--) {
        const d = new Date(today);
        d.setDate(today.getDate() - i);
        ensureDay(toDateKey(d));
      }
    }

    for (const inc of list) {
      if (!inc.created_at) continue;
      const key = toDateKey(new Date(inc.created_at));
      if (trendRange !== 'all' && !byDate[key]) continue;
      const bucket = ensureDay(key);
      bucket.total += 1;
      const sev = (inc.severity || '').toUpperCase();
      if (sev === 'CRITICAL') bucket.critical += 1;
      else if (sev === 'HIGH') bucket.high += 1;
      else if (sev === 'MEDIUM') bucket.medium += 1;
      else if (sev === 'LOW') bucket.low += 1;
    }

    return Object.values(byDate).sort((a, b) => a.date.localeCompare(b.date));
  }, [incidents, trendRange]);

  const latestAnalyzed = useMemo(() => {
    if (!incidents) return null;
    return incidents.find((i) => i.root_cause || i.recommended_runbook_id) || incidents[0] || null;
  }, [incidents]);

  const activeIncidents = useMemo(() => {
    if (!incidents) return [];
    const q = globalSearch.trim().toLowerCase();
    return incidents
      .filter((i) =>
        q
          ? i.title.toLowerCase().includes(q) ||
            i.source.toLowerCase().includes(q) ||
            String(i.id).includes(q)
          : true
      )
      .slice(0, 6);
  }, [incidents, globalSearch]);

  const activeStageIdx = getStageIndex(latestAnalyzed?.status);
  const coreState = mapStatusToCoreState(latestAnalyzed?.status);

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
      className="space-y-6"
    >
      {/* Top Instrument Cluster Gauges */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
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
          subtitle={
            typeof metrics?.memory_used_mb === 'number' && typeof metrics?.memory_total_mb === 'number'
              ? `${(Number(metrics.memory_used_mb) / 1024).toFixed(1)} / ${(Number(metrics.memory_total_mb) / 1024).toFixed(1)} GB`
              : 'Host RAM (Psutil)'
          }
        />
        <SpeedometerGauge
          label="Disk Usage"
          value={metrics?.disk_percent}
          accentColor="#10B981"
          disconnected={!backendOnline}
          subtitle={
            typeof metrics?.disk_used_gb === 'number' && typeof metrics?.disk_total_gb === 'number'
              ? `${Number(metrics.disk_used_gb).toFixed(0)} / ${Number(metrics.disk_total_gb).toFixed(0)} GB`
              : 'Host Filesystem'
          }
        />
        <UptimeInstrument
          uptimeSeconds={metrics?.uptime_seconds}
          disconnected={!backendOnline}
        />
      </div>

      {/* Incident Overview Strip */}
      {overviewError ? (
        <ErrorState message={overviewError.message} onRetry={() => refetchOverview()} />
      ) : overviewLoading ? (
        <LoadingSkeleton rows={1} />
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          {[
            { label: 'Total Incidents', value: overview?.total_incidents ?? 0, color: 'text-[#F1F5F9]' },
            { label: 'Critical', value: overview?.critical_incidents ?? 0, color: 'text-[#FF4757]' },
            { label: 'High', value: overview?.high_incidents ?? 0, color: 'text-[#F59E0B]' },
            { label: 'Medium', value: overview?.medium_incidents ?? 0, color: 'text-[#00E5FF]' },
            { label: 'Low', value: overview?.low_incidents ?? 0, color: 'text-[#00E5A0]' },
            { label: 'Resolved', value: overview?.resolved_incidents ?? 0, color: 'text-[#00E5A0]' },
            { label: 'Pending Approvals', value: overview?.pending_approvals ?? 0, color: 'text-[#F59E0B]' },
          ].map((stat) => (
            <div key={stat.label} className="glass-card rounded-xl p-3.5">
              <div className="text-[11px] text-[#94A3B8] truncate">{stat.label}</div>
              <div className={cn('text-xl font-bold mt-1', stat.color)}>{stat.value}</div>
            </div>
          ))}
        </div>
      )}

      {/* Middle Grid: Incident Trends + Operational Breakdown | AI Operations Agent */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <div className="lg:col-span-2 space-y-6">
          {/* Incident Trends Chart */}
          <div className="glass-card rounded-2xl p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
            <div>
              <h2 className="text-sm font-semibold text-[#F1F5F9]">Incident Trends</h2>
              <p className="text-xs text-[#94A3B8]">Daily incident counts by severity</p>
            </div>
            <div className="flex items-center gap-1 bg-[#07090B] p-1 rounded-lg border border-[#252D32]">
              {(['all', '7d', '3d'] as const).map((range) => (
                <button
                  key={range}
                  onClick={() => setTrendRange(range)}
                  className={cn(
                    'relative px-2.5 py-1 rounded-md text-[11px] font-medium transition-colors cursor-pointer uppercase',
                    trendRange === range ? 'text-[#22D3EE]' : 'text-[#94A3B8] hover:text-[#F1F5F9]'
                  )}
                >
                  {trendRange === range && (
                    <motion.span
                      layoutId="trendRangePill"
                      transition={{ type: 'spring', stiffness: 400, damping: 30 }}
                      className="absolute inset-0 rounded-md bg-[#22D3EE]/15 border border-[#22D3EE]/35"
                    />
                  )}
                  <span className="relative z-10">{range}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="h-[235px] w-full">
            {incidentsError ? (
              <div className="h-full flex items-center justify-center text-xs text-[#EF4444]">
                Failed to load incident trends
              </div>
            ) : incidentsLoading ? (
              <div className="h-full rounded-xl bg-[#0B0F12] animate-pulse" />
            ) : filteredTrends.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-[#94A3B8]">
                No incident data recorded yet
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={filteredTrends} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                  <defs>
                    <linearGradient id="gradTotal" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#22D3EE" stopOpacity={0.32} />
                      <stop offset="95%" stopColor="#22D3EE" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="gradCritical" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#EF4444" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#EF4444" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#252D32" vertical={false} />
                  <XAxis
                    dataKey="date"
                    stroke="#94A3B8"
                    fontSize={11}
                    tickLine={false}
                    tickMargin={6}
                    minTickGap={16}
                  />
                  <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#101416',
                      borderColor: '#252D32',
                      borderRadius: '10px',
                      fontSize: '12px',
                      color: '#F1F5F9',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '6px' }} />
                  <Area type="monotone" dataKey="total" name="Total" stroke="#22D3EE" fill="url(#gradTotal)" strokeWidth={2} />
                  <Area type="monotone" dataKey="critical" name="Critical" stroke="#EF4444" fill="url(#gradCritical)" strokeWidth={2} />
                  <Area type="monotone" dataKey="high" name="High" stroke="#F59E0B" fill="transparent" strokeWidth={1.5} />
                  <Area type="monotone" dataKey="medium" name="Medium" stroke="#8B5CF6" fill="transparent" strokeWidth={1.5} />
                  <Area type="monotone" dataKey="low" name="Low" stroke="#10B981" fill="transparent" strokeWidth={1.5} />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
          </div>

          {/* Operational Breakdown: Severity Distribution + Top Categories */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Severity Distribution */}
            <div className="glass-card rounded-2xl p-4 sm:p-5 flex flex-col justify-between space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-[#F1F5F9]">Severity Distribution</h3>
                  <p className="text-xs text-[#94A3B8]">Breakdown across active &amp; historical incidents</p>
                </div>
                <span className="text-xs font-mono text-[#22D3EE] bg-[#22D3EE]/10 border border-[#22D3EE]/25 px-2 py-0.5 rounded-md">
                  {(incidents || []).length} total
                </span>
              </div>

              <div className="space-y-3">
                {[
                  { label: 'Critical', key: 'CRITICAL', color: '#EF4444' },
                  { label: 'High', key: 'HIGH', color: '#F59E0B' },
                  { label: 'Medium', key: 'MEDIUM', color: '#8B5CF6' },
                  { label: 'Low', key: 'LOW', color: '#10B981' },
                ].map((sev) => {
                  const list = incidents || [];
                  const count = list.filter((i) => (i.severity || '').toUpperCase() === sev.key).length;
                  const pct = list.length > 0 ? Math.round((count / list.length) * 100) : 0;
                  return (
                    <div key={sev.key} className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="flex items-center gap-2 text-[#F1F5F9] font-medium">
                          <span
                            className="w-2 h-2 rounded-full"
                            style={{ backgroundColor: sev.color }}
                          />
                          {sev.label}
                        </span>
                        <span className="text-[#94A3B8] font-mono">
                          {count} <span className="text-[11px] opacity-70">({pct}%)</span>
                        </span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-[#07090B] overflow-hidden border border-[#252D32]/60">
                        <div
                          className="h-full rounded-full transition-all duration-500"
                          style={{ width: `${pct}%`, backgroundColor: sev.color }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Top Incident Categories */}
            <div className="glass-card rounded-2xl p-4 sm:p-5 flex flex-col justify-between space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-[#F1F5F9]">Top Incident Categories</h3>
                  <p className="text-xs text-[#94A3B8]">Most frequent operational domains</p>
                </div>
                <button
                  onClick={() => navigate('/analytics')}
                  className="text-xs text-[#22D3EE] hover:underline inline-flex items-center gap-1 cursor-pointer shrink-0"
                >
                  Analytics <ArrowRight className="w-3 h-3" />
                </button>
              </div>

              {(() => {
                const list = incidents || [];
                const counts: Record<string, number> = {};
                for (const inc of list) {
                  const cat = inc.category || 'Uncategorized';
                  counts[cat] = (counts[cat] || 0) + 1;
                }
                const top = Object.entries(counts)
                  .sort((a, b) => b[1] - a[1])
                  .slice(0, 4);

                if (top.length === 0) {
                  return (
                    <div className="text-xs text-[#94A3B8] py-8 text-center">
                      No categorized incidents yet.
                    </div>
                  );
                }

                return (
                  <div className="space-y-2.5">
                    {top.map(([cat, count]) => {
                      const pct = list.length > 0 ? Math.round((count / list.length) * 100) : 0;
                      return (
                        <div
                          key={cat}
                          className="p-2.5 rounded-xl bg-[#06101E]/80 border border-[#1B3045] flex items-center justify-between gap-3"
                        >
                          <div className="min-w-0">
                            <div className="text-xs font-medium text-[#F1F5F9] truncate">{cat}</div>
                            <div className="text-[11px] text-[#94A3B8]">{pct}% of all incidents</div>
                          </div>
                          <span className="text-xs font-mono font-semibold text-[#22D3EE] bg-[#22D3EE]/10 border border-[#22D3EE]/25 px-2.5 py-1 rounded-lg shrink-0">
                            {count}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                );
              })()}
            </div>
          </div>
        </div>

        {/* AI Operations Agent Panel */}
        <div className="ai-panel-glow rounded-2xl p-5 flex flex-col justify-between space-y-4">
          <div className="flex items-center justify-between">
            <AICoreOrb state={coreState} />
            <button
              onClick={() => navigate('/ai-diagnosis')}
              className="text-xs text-[#22D3EE] hover:underline inline-flex items-center gap-1 cursor-pointer shrink-0"
            >
              Workspace <ExternalLink className="w-3 h-3" />
            </button>
          </div>
          <div className="text-[11px] text-[#94A3B8] -mt-2">
            AI Mode: <span className="text-[#F59E0B] font-semibold uppercase">{health?.ai_mode || '—'}</span>
          </div>

          <NeuralSphere state={coreState} />

          {latestAnalyzed ? (
            <div className="space-y-2.5 text-xs">
              <div className="p-3 rounded-xl bg-[#06101E]/80 border border-[#1B3045]">
                <div className="text-[11px] text-[#94A3B8]">Latest Analyzed Incident</div>
                <div className="font-semibold text-[#F1F5F9] mt-0.5 truncate">
                  #{latestAnalyzed.id} — {latestAnalyzed.title}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div className="p-2.5 rounded-xl bg-[#06101E]/80 border border-[#1B3045]">
                  <div className="text-[10px] text-[#94A3B8]">Category</div>
                  <div className="font-medium text-[#F1F5F9] mt-0.5 truncate">
                    {latestAnalyzed.category || 'Uncategorized'}
                  </div>
                </div>
                <div className="p-2.5 rounded-xl bg-[#06101E]/80 border border-[#1B3045]">
                  <div className="text-[10px] text-[#94A3B8]">Runbook</div>
                  <div className="font-mono font-medium text-[#00E5FF] mt-0.5 truncate">
                    {latestAnalyzed.recommended_runbook_id || 'None'}
                  </div>
                </div>
              </div>
              <div className="p-3 rounded-xl bg-[#06101E]/80 border border-[#1B3045]">
                <div className="text-[10px] text-[#94A3B8]">Root Cause</div>
                <div className="text-[#F1F5F9] mt-0.5 line-clamp-2">
                  {latestAnalyzed.root_cause || 'Pending AI diagnosis'}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-[#06101E]/80 border border-[#1B3045]">
                <div className="text-[10px] text-[#94A3B8]">Recommended Action</div>
                <div className="text-[#F1F5F9] mt-0.5 line-clamp-2">
                  {latestAnalyzed.recommended_action || 'Awaiting recommendation'}
                </div>
              </div>
              <div className="flex items-center justify-between pt-1">
                <RiskBadge risk={latestAnalyzed.risk_level} />
                <span className="text-[11px] text-[#94A3B8]">
                  Approval: {latestAnalyzed.requires_approval ? 'Required' : 'Auto-approved'}
                </span>
              </div>
            </div>
          ) : (
            <div className="text-xs text-[#94A3B8] py-8 text-center">
              No incidents analyzed yet.
            </div>
          )}
        </div>
      </div>

      {/* Autonomous Remediation Pipeline */}
      <div className="glass-card rounded-2xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <h2 className="text-sm font-semibold text-[#F1F5F9]">Autonomous Remediation Pipeline</h2>
            <p className="text-xs text-[#94A3B8]">
              {latestAnalyzed
                ? `Tracking Incident #${latestAnalyzed.id} (${latestAnalyzed.status})`
                : 'End-to-end self-healing workflow'}
            </p>
          </div>
          {latestAnalyzed && <StatusBadge status={latestAnalyzed.status} />}
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {PIPELINE_STAGES.map((stage, idx) => {
            const isDone = latestAnalyzed ? idx < activeStageIdx : false;
            const isCurrent = latestAnalyzed ? idx === activeStageIdx : false;
            const isFailed =
              isCurrent &&
              (latestAnalyzed?.status === 'FAILED' || latestAnalyzed?.status === 'ESCALATED');

            return (
              <div
                key={stage.key}
                className={cn(
                  'relative rounded-xl p-3 border transition-all flex items-center gap-2.5',
                  isFailed
                    ? 'bg-[#FF4757]/10 border-[#FF4757]/40 text-[#FF4757]'
                    : isCurrent
                    ? 'bg-[#00E5FF]/10 border-[#00E5FF]/50 text-[#00E5FF] shadow-[0_0_15px_-5px_rgba(0,229,255,0.4)]'
                    : isDone
                    ? 'bg-[#00E5A0]/10 border-[#00E5A0]/30 text-[#00E5A0]'
                    : 'bg-[#06101E]/70 border-[#1B3045] text-[#94A3B8]'
                )}
              >
                <div className="w-6 h-6 rounded-full bg-[#030B17] border border-current flex items-center justify-center text-[11px] font-bold shrink-0">
                  {isDone ? <CheckCircle2 className="w-3.5 h-3.5" /> : idx + 1}
                </div>
                <span className="text-xs font-medium truncate">{stage.label}</span>
                {idx < PIPELINE_STAGES.length - 1 && (
                  <ArrowRight className="hidden lg:block w-3.5 h-3.5 text-[#1B3045] absolute -right-2.5 top-1/2 -translate-y-1/2 z-10" />
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Infrastructure Topology & Live Incident Simulator */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <TopologyMap
          backendHealthy={health?.status === 'healthy'}
          dbConnected={health?.database === 'connected'}
          hasCriticalIncident={(overview?.critical_incidents ?? 0) > 0}
        />
        <IncidentSimulator />
      </div>

      {/* Bottom Grid: Active Incidents + System Health + Live Activity Feed */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Active Incidents Table */}
        <div className="xl:col-span-2 glass-card rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold text-[#F1F5F9]">Active Incidents</h2>
              <p className="text-xs text-[#94A3B8]">Click any incident to inspect details</p>
            </div>
            <button
              onClick={() => navigate('/incidents')}
              className="text-xs text-[#00E5FF] hover:underline cursor-pointer"
            >
              View all
            </button>
          </div>

          {incidentsLoading ? (
            <LoadingSkeleton rows={4} />
          ) : activeIncidents.length === 0 ? (
            <EmptyState
              title="No incidents found"
              description="No matching incidents in the system."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#1B3045] text-[11px] text-[#94A3B8] uppercase">
                    <th className="py-2.5 px-3">ID</th>
                    <th className="py-2.5 px-3">Title</th>
                    <th className="py-2.5 px-3">Severity</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Source</th>
                    <th className="py-2.5 px-3">Created</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1B3045]/60 text-xs">
                  {activeIncidents.map((inc) => (
                    <tr
                      key={inc.id}
                      onClick={() => navigate(`/incidents/${inc.id}`)}
                      className="hover:bg-[#06101E]/80 transition-colors cursor-pointer"
                    >
                      <td className="py-3 px-3 font-mono text-[#00E5FF]">#{inc.id}</td>
                      <td className="py-3 px-3 font-medium text-[#F1F5F9] max-w-[220px] truncate">
                        {inc.title}
                      </td>
                      <td className="py-3 px-3">
                        <SeverityBadge severity={inc.severity} />
                      </td>
                      <td className="py-3 px-3">
                        <StatusBadge status={inc.status} />
                      </td>
                      <td className="py-3 px-3 text-[#94A3B8]">{inc.source}</td>
                      <td className="py-3 px-3 text-[#94A3B8]">
                        {formatRelativeTime(inc.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Right Column: System Health + Live Activity Feed */}
        <div className="space-y-6">
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <h2 className="text-sm font-semibold text-[#F1F5F9]">System Health</h2>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] flex items-center gap-2.5">
                <Server
                  className={cn(
                    'w-4 h-4',
                    health?.status === 'healthy' ? 'text-[#00E5A0]' : 'text-[#FF4757]'
                  )}
                />
                <div>
                  <div className="text-[10px] text-[#94A3B8]">Backend</div>
                  <div className="font-semibold capitalize">{health?.status || 'Unknown'}</div>
                </div>
              </div>
              <div className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] flex items-center gap-2.5">
                <Database
                  className={cn(
                    'w-4 h-4',
                    health?.database === 'connected' ? 'text-[#00E5A0]' : 'text-[#FF4757]'
                  )}
                />
                <div>
                  <div className="text-[10px] text-[#94A3B8]">Database</div>
                  <div className="font-semibold capitalize">{health?.database || 'Unknown'}</div>
                </div>
              </div>
            </div>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Zap className="w-4 h-4 text-[#00E5FF]" />
                <h2 className="text-sm font-semibold text-[#F1F5F9]">Live Activity Feed</h2>
              </div>
              <span className="text-[11px] text-[#94A3B8]">{activityFeed.length} events</span>
            </div>

            {activityFeed.length === 0 ? (
              <div className="py-6 text-center text-xs text-[#94A3B8]">
                Listening for real-time WebSocket events...
              </div>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {activityFeed.slice(0, 12).map((item) => (
                  <div
                    key={item.id}
                    onClick={() => {
                      if (item.data.incident_id) {
                        navigate(`/incidents/${item.data.incident_id}`);
                      }
                    }}
                    className={cn(
                      'p-2.5 rounded-xl bg-[#06101E] border border-[#1B3045] text-xs flex items-start gap-2.5',
                      Boolean(item.data.incident_id) && 'cursor-pointer hover:border-[#00E5FF]/40'
                    )}
                  >
                    {item.event.includes('failed') || item.event.includes('rejected') ? (
                      <ShieldAlert className="w-4 h-4 text-[#FF4757] shrink-0 mt-0.5" />
                    ) : (
                      <Activity className="w-4 h-4 text-[#00E5FF] shrink-0 mt-0.5" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="font-medium text-[#F1F5F9] truncate">
                        {item.event.replace(/_/g, ' ')}
                      </div>
                      <div className="text-[11px] text-[#94A3B8] flex items-center justify-between mt-0.5">
                        <span>
                          {item.data.incident_id ? `Incident #${item.data.incident_id}` : 'System'}
                        </span>
                        <span>{formatRelativeTime(item.timestamp)}</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </motion.div>
  );
}
