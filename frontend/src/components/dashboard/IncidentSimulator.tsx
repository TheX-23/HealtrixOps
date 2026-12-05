import { Link } from 'react-router-dom';
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Cpu, Database, Flame, ServerCrash } from 'lucide-react';
import { toast } from 'sonner';
import { incidentsApi } from '@/api/incidents';
import { executionsApi } from '@/api/executions';
import { monitoringApi } from '@/api/monitoring';
import { ConfirmDialog } from '@/components/common/StateViews';
import type { SeverityLevel } from '@/types/api';

interface Scenario {
  id: string;
  title: string;
  description: string;
  source: string;
  severity: SeverityLevel;
  logs: string;
  metrics: Record<string, unknown>;
  icon: typeof ServerCrash;
  color: string;
}

const SCENARIOS: Scenario[] = [
  {
    id: 'server_down',
    title: 'Server Failure',
    description: 'HTTP 503: prod-web-01 health probe failed 3 consecutive times.',
    source: 'prod-web-01',
    severity: 'CRITICAL',
    logs: '2026-12-05T02:40:00Z ERROR nginx[1042]: upstream connection refused on 127.0.0.1:8081',
    metrics: { http_status: 503, health_check_failures: 3 },
    icon: ServerCrash,
    color: '#F43F5E',
  },
  {
    id: 'high_cpu',
    title: 'High CPU Usage',
    description: 'CPU utilization sustained at 96.4% for over 120 seconds on worker-node-02.',
    source: 'worker-node-02',
    severity: 'HIGH',
    logs: '2026-12-05T02:40:00Z WARN monitor: cpu_usage_percent=96.4 threshold=85.0',
    metrics: { cpu_usage_percent: 96.4, load_avg: 7.82 },
    icon: Cpu,
    color: '#F59E0B',
  },
  {
    id: 'db_failure',
    title: 'Database Failure',
    description: 'Database connection pool exhausted: max_connections reached on postgres-primary.',
    source: 'postgres-primary',
    severity: 'CRITICAL',
    logs: '2026-12-05T02:40:00Z FATAL postgres: remaining connection slots are reserved',
    metrics: { active_connections: 100, max_connections: 100 },
    icon: Database,
    color: '#8B5CF6',
  },
];

export function IncidentSimulator() {
  const queryClient = useQueryClient();
  const [recent, setRecent] = useState<number | null>(null);
  const incident = useQuery({
    queryKey: ['incident', String(recent ?? '')],
    queryFn: () => incidentsApi.get(recent!),
    enabled: recent !== null,
    refetchInterval: recent === null ? false : 5000,
  });
  const executions = useQuery({
    queryKey: ['executions'],
    queryFn: executionsApi.list,
    enabled: recent !== null,
    refetchInterval: recent === null ? false : 5000,
  });
  const execution = executions.data?.find((entry) => entry.incident_id === recent);
  const [confirmTarget, setConfirmTarget] = useState<Scenario | null>(null);

  const triggerMutation = useMutation({
    mutationFn: (s: Scenario) =>
      monitoringApi.sendEvent({
        title: s.title,
        description: s.description,
        source: s.source,
        severity: s.severity,
        logs: s.logs,
        metrics: s.metrics,
      }),
    onSuccess: (created, s) => {
      setRecent(created.id);
      toast.success(`Simulated "${s.title}" — AI triage triggered`);
      queryClient.invalidateQueries({ queryKey: ['incidents'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      setConfirmTarget(null);
    },
    onError: (err: Error) => {
      toast.error(err.message);
      setConfirmTarget(null);
    },
  });

  return (
    <div className="glass-card rounded-2xl p-5 space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Flame className="w-4 h-4 text-[#F59E0B]" />
          <h2 className="text-sm font-display font-semibold text-[#F8FAFC]">
            Live Incident Simulator
          </h2>
        </div>
        <span className="text-[11px] text-[#94A3B8]">Synthetic monitoring inputs</span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {SCENARIOS.map((s) => {
          const Icon = s.icon;
          return (
            <div
              key={s.id}
              className="p-4 rounded-xl bg-[#0D111C] border border-slate-800/90 hover:border-slate-700 transition-colors flex flex-col justify-between gap-3"
            >
              <div className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <Icon className="w-4 h-4" style={{ color: s.color }} />
                  <span className="text-xs font-semibold text-[#F8FAFC]">{s.title}</span>
                </div>
                <p className="text-[11px] text-[#94A3B8] leading-relaxed">{s.description}</p>
              </div>
              <button
                onClick={() => setConfirmTarget(s)}
                disabled={triggerMutation.isPending}
                className="w-full py-1.5 px-3 rounded-lg bg-[#161D2D] hover:bg-[#1E293B] border border-slate-700/70 text-[11px] font-semibold text-[#F8FAFC] transition-colors cursor-pointer disabled:opacity-50"
              >
                Submit Test Alert
              </button>
            </div>
          );
        })}
      </div>

      {recent !== null && <section className="rounded-xl border border-[#252D32] p-4 text-xs space-y-2" aria-label="Scenario outcome">
        <Link to={'/incidents/' + recent} className="font-semibold text-cyan-300">Incident #{recent}</Link>
        <p>{incident.error ? incident.error.message : incident.data?.status ?? 'Retrieving incident status?'}</p>
        {incident.data?.root_cause && <p className="text-slate-300">{incident.data.root_cause}</p>}
        {execution && <p>Runbook {execution.runbook_id} ? {execution.status} ? {execution.verification_status ?? 'Verification unavailable'}</p>}
      </section>}
      <ConfirmDialog
        open={Boolean(confirmTarget)}
        title={`Trigger "${confirmTarget?.title}"?`}
        description={`This will send a controlled ${confirmTarget?.severity} monitoring event to the backend and initiate autonomous AI triage.`}
        confirmLabel="Submit Test Alert"
        destructive
        loading={triggerMutation.isPending}
        onConfirm={() => confirmTarget && triggerMutation.mutate(confirmTarget)}
        onCancel={() => setConfirmTarget(null)}
      />
    </div>
  );
}
