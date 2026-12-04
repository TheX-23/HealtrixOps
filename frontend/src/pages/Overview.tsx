import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Cpu,
  HardDrive,
  MemoryStick,
  Clock,
  BrainCircuit,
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
  LineChart,
  Line,
} from 'recharts';
import { analyticsApi } from '@/api/analytics';
import { incidentsApi } from '@/api/incidents';
import { monitoringApi } from '@/api/monitoring';
import { useAppStore } from '@/store/useAppStore';
import { SeverityBadge, StatusBadge, RiskBadge } from '@/components/common/Badges';
import { LoadingSkeleton, ErrorState, EmptyState } from '@/components/common/StateViews';
import { cn, formatRelativeTime, formatUptime } from '@/utils/format';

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
  const metricHistory = useAppStore((s) => s.metricHistory);
  const pushMetricSample = useAppStore((s) => s.pushMetricSample);
  const activityFeed = useAppStore((s) => s.activityFeed);
  const globalSearch = useAppStore((s) => s.globalSearch);
  const [trendRange, setTrendRange] = useState<'all' | '7d' | '3d'>('all');

  const { data: metrics, isLoading: metricsLoading } = useQuery({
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

  const { data: trends } = useQuery({
    queryKey: ['analytics', 'trends'],
    queryFn: analyticsApi.trends,
    refetchInterval: 30000,
  });

  const { data: incidents, isLoading: incidentsLoading } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => incidentsApi.list(),
    refetchInterval: 15000,
  });

  const filteredTrends = useMemo(() => {
    if (!trends) return [];
    if (trendRange === '7d') return trends.slice(-7);
    if (trendRange === '3d') return trends.slice(-3);
    return trends;
  }, [trends, trendRange]);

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

  return (
    <div className="space-y-6">
      {/* Top KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {[
          {
            label: 'CPU Utilization',
            value: typeof metrics?.cpu_percent === 'number' ? `${metrics.cpu_percent.toFixed(1)}%` : '—',
            percent: metrics?.cpu_percent ?? 0,
            icon: Cpu,
            dataKey: 'cpu_percent' as const,
            color:
              (metrics?.cpu_percent ?? 0) > 85
                ? '#FF4757'
                : (metrics?.cpu_percent ?? 0) > 65
                ? '#F59E0B'
                : '#00E5FF',
          },
          {
            label: 'Memory Usage',
            value: typeof metrics?.memory_percent === 'number' ? `${metrics.memory_percent.toFixed(1)}%` : '—',
            percent: metrics?.memory_percent ?? 0,
            icon: MemoryStick,
            dataKey: 'memory_percent' as const,
            color:
              (metrics?.memory_percent ?? 0) > 85
                ? '#FF4757'
                : (metrics?.memory_percent ?? 0) > 70
                ? '#F59E0B'
                : '#8B5CF6',
          },
          {
            label: 'Disk Usage',
            value: typeof metrics?.disk_percent === 'number' ? `${metrics.disk_percent.toFixed(1)}%` : '—',
            percent: metrics?.disk_percent ?? 0,
            icon: HardDrive,
            dataKey: 'disk_percent' as const,
            color:
              (metrics?.disk_percent ?? 0) > 85
                ? '#FF4757'
                : (metrics?.disk_percent ?? 0) > 75
                ? '#F59E0B'
                : '#00E5A0',
          },
          {
            label: 'System Uptime',
            value: metrics ? formatUptime(metrics.uptime_seconds) : '—',
            percent: metrics ? 100 : 0,
            icon: Clock,
            dataKey: null,
            color: '#00E5A0',
          },
        ].map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div key={kpi.label} className="glass-card glass-card-hover rounded-2xl p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-[#94A3B8]">{kpi.label}</span>
                <div
                  className="w-8 h-8 rounded-xl flex items-center justify-center border"
                  style={{
                    backgroundColor: `${kpi.color}15`,
                    borderColor: `${kpi.color}40`,
                    color: kpi.color,
                  }}
                >
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <div className="flex items-end justify-between gap-2">
                <div className="text-2xl font-bold text-[#F1F5F9] tracking-tight">
                  {metricsLoading && !metrics ? '...' : kpi.value}
                </div>
                {kpi.dataKey && metricHistory.length > 1 && (
                  <div className="w-24 h-8">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={metricHistory.slice(-12)}>
                        <Line
                          type="monotone"
                          dataKey={kpi.dataKey}
                          stroke={kpi.color}
                          strokeWidth={2}
                          dot={false}
                          isAnimationActive={false}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
              <div className="w-full h-1.5 rounded-full bg-[#06101E] overflow-hidden">
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{
                    width: `${Math.min(100, Math.max(0, kpi.percent))}%`,
                    backgroundColor: kpi.color,
                  }}
                />
              </div>
            </div>
          );
        })}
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

      {/* Middle Grid: Incident Trends + AI Operations Agent */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Incident Trends Chart */}
        <div className="lg:col-span-2 glass-card rounded-2xl p-5 flex flex-col">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h2 className="text-sm font-semibold text-[#F1F5F9]">Incident Trends</h2>
              <p className="text-xs text-[#94A3B8]">Severity breakdown over time</p>
            </div>
            <div className="flex items-center gap-1 bg-[#06101E] p-1 rounded-lg border border-[#1B3045]">
              {(['all', '7d', '3d'] as const).map((range) => (
                <button
                  key={range}
                  onClick={() => setTrendRange(range)}
                  className={cn(
                    'px-2.5 py-1 rounded-md text-[11px] font-medium transition-colors cursor-pointer uppercase',
                    trendRange === range
                      ? 'bg-[#00E5FF]/15 text-[#00E5FF]'
                      : 'text-[#94A3B8] hover:text-[#F1F5F9]'
                  )}
                >
                  {range}
                </button>
              ))}
            </div>
          </div>

          <div className="h-64 w-full">
            {filteredTrends.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-[#94A3B8]">
                No trend data available yet
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={filteredTrends}>
                  <defs>
                    <linearGradient id="gradTotal" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#00E5FF" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#00E5FF" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="gradCritical" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#FF4757" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#FF4757" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1B3045" vertical={false} />
                  <XAxis dataKey="date" stroke="#94A3B8" fontSize={11} tickLine={false} />
                  <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0A1929',
                      borderColor: '#1B3045',
                      borderRadius: '12px',
                      fontSize: '12px',
                      color: '#F1F5F9',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  <Area type="monotone" dataKey="total" name="Total" stroke="#00E5FF" fill="url(#gradTotal)" strokeWidth={2} />
                  <Area type="monotone" dataKey="critical" name="Critical" stroke="#FF4757" fill="url(#gradCritical)" strokeWidth={2} />
                  <Area type="monotone" dataKey="high" name="High" stroke="#F59E0B" fill="transparent" strokeWidth={1.5} />
                  <Area type="monotone" dataKey="medium" name="Medium" stroke="#8B5CF6" fill="transparent" strokeWidth={1.5} />
                  <Area type="monotone" dataKey="low" name="Low" stroke="#00E5A0" fill="transparent" strokeWidth={1.5} />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* AI Operations Agent Panel */}
        <div className="ai-panel-glow rounded-2xl p-5 flex flex-col justify-between space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-[#8B5CF6]/20 border border-[#8B5CF6]/40 flex items-center justify-center text-[#C026D3]">
                <BrainCircuit className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-[#F1F5F9]">AI Operations Agent</h2>
                <p className="text-[11px] text-[#94A3B8]">
                  Mode: <span className="text-[#C026D3] font-semibold uppercase">{health?.ai_mode || '—'}</span>
                </p>
              </div>
            </div>
            <button
              onClick={() => navigate('/ai-diagnosis')}
              className="text-xs text-[#00E5FF] hover:underline inline-flex items-center gap-1 cursor-pointer"
            >
              Workspace <ExternalLink className="w-3 h-3" />
            </button>
          </div>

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
    </div>
  );
}
