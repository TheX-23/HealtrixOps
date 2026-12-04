import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { PlayCircle, Terminal } from 'lucide-react';
import { executionsApi } from '@/api/executions';
import { StatusBadge } from '@/components/common/Badges';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { formatTimestamp } from '@/utils/format';
import type { Execution } from '@/types/api';

export function Executions() {
  const navigate = useNavigate();
  const [selected, setSelected] = useState<Execution | null>(null);

  const { data: executions, isLoading, error, refetch } = useQuery({
    queryKey: ['executions'],
    queryFn: executionsApi.list,
    refetchInterval: 10000,
  });

  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;
  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (!executions || executions.length === 0) {
    return (
      <EmptyState
        title="No executions recorded"
        description="Trigger a runbook from Incidents or Runbooks to see execution logs here."
      />
    );
  }

  const active = selected || executions[0];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2 glass-card rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#1B3045] bg-[#06101E]/60 text-[11px] text-[#94A3B8] uppercase">
                <th className="py-3 px-4">ID</th>
                <th className="py-3 px-4">Incident</th>
                <th className="py-3 px-4">Runbook</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Created</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1B3045]/60 text-xs">
              {executions.map((ex) => (
                <tr
                  key={ex.id}
                  onClick={() => setSelected(ex)}
                  className={`cursor-pointer transition-colors ${
                    active?.id === ex.id ? 'bg-[#00E5FF]/10' : 'hover:bg-[#06101E]/70'
                  }`}
                >
                  <td className="py-3 px-4 font-mono text-[#00E5FF]">#{ex.id}</td>
                  <td
                    onClick={(e) => {
                      e.stopPropagation();
                      navigate(`/incidents/${ex.incident_id}`);
                    }}
                    className="py-3 px-4 text-[#F1F5F9] hover:text-[#00E5FF]"
                  >
                    Incident #{ex.incident_id}
                  </td>
                  <td className="py-3 px-4 font-mono text-[#F1F5F9]">{ex.runbook_id}</td>
                  <td className="py-3 px-4">
                    <StatusBadge status={ex.status} />
                  </td>
                  <td className="py-3 px-4 text-[#94A3B8]">{formatTimestamp(ex.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Execution Detail */}
      <div className="glass-card rounded-2xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <PlayCircle className="w-4 h-4 text-[#00E5FF]" />
            <h2 className="text-sm font-semibold text-[#F1F5F9]">Execution #{active.id}</h2>
          </div>
          <StatusBadge status={active.status} />
        </div>

        <div className="space-y-2 text-xs">
          <div className="flex justify-between text-[#94A3B8]">
            <span>Runbook</span>
            <span className="font-mono text-[#00E5FF]">{active.runbook_id}</span>
          </div>
          <div className="flex justify-between text-[#94A3B8]">
            <span>Requested By</span>
            <span className="text-[#F1F5F9]">{active.requested_by || '—'}</span>
          </div>
          <div className="flex justify-between text-[#94A3B8]">
            <span>Started</span>
            <span className="text-[#F1F5F9]">{formatTimestamp(active.started_at || active.created_at)}</span>
          </div>
          <div className="flex justify-between text-[#94A3B8]">
            <span>Completed</span>
            <span className="text-[#F1F5F9]">{formatTimestamp(active.completed_at)}</span>
          </div>
        </div>

        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-medium text-[#94A3B8]">
            <Terminal className="w-3.5 h-3.5" />
            Execution Output
          </div>
          <pre className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] text-[11px] font-mono text-[#00E5A0] overflow-x-auto max-h-64 whitespace-pre-wrap">
            {active.output || active.error || 'No output recorded yet.'}
          </pre>
        </div>
      </div>
    </div>
  );
}
