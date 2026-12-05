import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
} from 'recharts';
import { analyticsApi } from '@/api/analytics';
import { executionsApi } from '@/api/executions';
import { approvalsApi } from '@/api/approvals';
import { ErrorState, LoadingSkeleton } from '@/components/common/StateViews';

const COLORS = ['#FF4757', '#F59E0B', '#00E5FF', '#00E5A0', '#8B5CF6'];

export function Analytics() {
  const { data: overview, isLoading, error, refetch } = useQuery({
    queryKey: ['analytics', 'overview'],
    queryFn: analyticsApi.overview,
  });

  const { data: trends, error: trendError } = useQuery({
    queryKey: ['analytics', 'trends'],
    queryFn: analyticsApi.trends,
  });

  const { data: executions } = useQuery({
    queryKey: ['executions'],
    queryFn: executionsApi.list,
  });

  const { data: approvals } = useQuery({
    queryKey: ['approvals'],
    queryFn: approvalsApi.list,
  });

  const severityData = useMemo(() => {
    if (!trends) return [];
    return (['critical', 'high', 'medium', 'low'] as const).map((level) => ({
      name: level[0].toUpperCase() + level.slice(1),
      value: trends.reduce((total, row) => total + row[level], 0),
    }));
  }, [trends]);

  const executionOutcomes = useMemo(() => {
    if (!executions) return [];
    const counts: Record<string, number> = {};
    executions.forEach((e) => {
      counts[e.status] = (counts[e.status] || 0) + 1;
    });
    return Object.entries(counts).map(([name, value]) => ({ name, value }));
  }, [executions]);

  const approvalStats = useMemo(() => {
    if (!approvals) return [];
    const counts: Record<string, number> = {};
    approvals.forEach((a) => {
      counts[a.approval_status] = (counts[a.approval_status] || 0) + 1;
    });
    return Object.entries(counts).map(([name, value]) => ({ name, value }));
  }, [approvals]);

  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;
  if (isLoading) return <LoadingSkeleton rows={4} />;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          ['Total incidents', overview?.total_incidents],
          ['Resolved incidents', overview?.resolved_incidents],
          ['Mean time to resolve', overview?.resolved_incidents && typeof overview.average_resolution_time_seconds === 'number' ? (overview.average_resolution_time_seconds / 60).toFixed(1) + ' min' : null],
          ['Verified recoveries', executions?.filter((entry) => entry.verification_status === 'VERIFIED_RECOVERY').length],
        ].map(([label, value]) => <div className="glass-card rounded-2xl p-4" key={label}>
          <p className="text-xs text-slate-400">{label}</p><p className="mt-2 font-mono text-xl text-cyan-200">{value ?? '?'}</p>
        </div>)}
      </div>
      {trendError && <p className="text-sm text-amber-300">Incident trend data is unavailable.</p>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-[#F1F5F9] mb-4">Incident Severity Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={severityData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={85} label>
                  {severityData.map((_, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: '#0A1929', borderColor: '#1B3045', borderRadius: '12px' }} />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-[#F1F5F9] mb-4">Incident Trends</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trends || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B3045" vertical={false} />
                <XAxis dataKey="date" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0A1929', borderColor: '#1B3045', borderRadius: '12px' }} />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Line type="monotone" dataKey="critical" name="Critical" stroke="#EF4444" strokeWidth={2} />
                <Line type="monotone" dataKey="high" name="High" stroke="#F59E0B" strokeWidth={2} />
                <Line type="monotone" dataKey="medium" name="Medium" stroke="#22D3EE" strokeWidth={2} />
                <Line type="monotone" dataKey="low" name="Low" stroke="#10B981" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-[#F1F5F9] mb-4">Runbook Execution Outcomes</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={executionOutcomes}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B3045" vertical={false} />
                <XAxis dataKey="name" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0A1929', borderColor: '#1B3045', borderRadius: '12px' }} />
                <Bar dataKey="value" name="Executions" fill="#00E5FF" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-[#F1F5F9] mb-4">Approval Decisions</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={approvalStats}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B3045" vertical={false} />
                <XAxis dataKey="name" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0A1929', borderColor: '#1B3045', borderRadius: '12px' }} />
                <Bar dataKey="value" name="Approvals" fill="#F59E0B" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
