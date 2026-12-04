import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Cpu, Database, Flame, ServerCrash } from 'lucide-react';
import { toast } from 'sonner';
import { monitoringApi } from '@/api/monitoring';
import { ConfirmDialog } from '@/components/common/StateViews';
import type { SeverityLevel } from '@/types/api';

interface Scenario {
  id: string;
  title: string;
  description: string;
  source: string;
  event_type: string;
  severity: SeverityLevel;
  message: string;
  icon: typeof ServerCrash;
  color: string;
}

const SCENARIOS: Scenario[] = [
  {
    id: 'server_down',
    title: 'Server Failure',
    description: 'Simulates an unresponsive application server health check.',
    source: 'prod-web-01',
    event_type: 'server_down',
    severity: 'CRITICAL',
    message: 'HTTP 503: prod-web-01 health probe failed 3 consecutive times',
    icon: ServerCrash,
    color: '#F43F5E',
  },
  {
    id: 'high_cpu',
    title: 'High CPU Usage',
    description: 'Simulates runaway worker process exhausting CPU cores.',
    source: 'worker-node-02',
    event_type: 'high_cpu',
    severity: 'HIGH',
    message: 'CPU utilization sustained at 96.4% for over 120 seconds',
    icon: Cpu,
    color: '#F59E0B',
  },
  {
    id: 'db_failure',
    title: 'Database Failure',
    description: 'Simulates connection pool exhaustion and lock contention.',
    source: 'postgres-primary',
    event_type: 'database_failure',
    severity: 'CRITICAL',
    message: 'Database connection pool exhausted: max_connections reached',
    icon: Database,
    color: '#8B5CF6',
  },
];

export function IncidentSimulator() {
  const queryClient = useQueryClient();
  const [confirmTarget, setConfirmTarget] = useState<Scenario | null>(null);

  const triggerMutation = useMutation({
    mutationFn: (s: Scenario) =>
      monitoringApi.sendEvent({
        source: s.source,
        event_type: s.event_type,
        severity: s.severity,
        message: s.message,
      }),
    onSuccess: (_, s) => {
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
        <span className="text-[11px] text-[#94A3B8]">Controlled Demo Triggers</span>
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
                Trigger Scenario
              </button>
            </div>
          );
        })}
      </div>

      <ConfirmDialog
        open={Boolean(confirmTarget)}
        title={`Trigger "${confirmTarget?.title}"?`}
        description={`This will send a controlled ${confirmTarget?.severity} monitoring event to the backend and initiate autonomous AI triage.`}
        confirmLabel="Trigger Failure"
        destructive
        loading={triggerMutation.isPending}
        onConfirm={() => confirmTarget && triggerMutation.mutate(confirmTarget)}
        onCancel={() => setConfirmTarget(null)}
      />
    </div>
  );
}
