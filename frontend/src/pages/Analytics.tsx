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

  const { data: trends } = useQuery({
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
    if (!overview) return [];
    return [
      { name: 'Critical', value: overview.critical_incidents || 0 },
      { name: 'High', value: overview.high_incidents || 0 },
      { name: 'Medium', value: overview.medium_incidents || 0 },
      { name: 'Low', value: overview.low_incidents || 0 },
    ];
  }, [overview]);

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
              <BarChart data={trends || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1B3045" vertical={false} />
                <XAxis dataKey="date" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0A1929', borderColor: '#1B3045', borderRadius: '12px' }} />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="critical" name="Critical" fill="#FF4757" radius={[4, 4, 0, 0]} />
                <Bar dataKey="high" name="High" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                <Bar dataKey="medium" name="Medium" fill="#00E5FF" radius={[4, 4, 0, 0]} />
              </BarChart>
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
                <Bar dataKey="value" name="Approvals" fill="#8B5CF6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
