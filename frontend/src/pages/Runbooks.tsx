import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, Play, Search, ShieldAlert } from 'lucide-react';
import { toast } from 'sonner';
import { runbooksApi } from '@/api/runbooks';
import { incidentsApi } from '@/api/incidents';
import { RiskBadge } from '@/components/common/Badges';
import { ConfirmDialog, EmptyState, ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import type { Runbook } from '@/types/api';

export function Runbooks() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [selectedIncidentId, setSelectedIncidentId] = useState<string>('');
  const [confirmRunbook, setConfirmRunbook] = useState<Runbook | null>(null);

  const { data: runbooks, isLoading, error, refetch } = useQuery({
    queryKey: ['runbooks'],
    queryFn: runbooksApi.list,
  });

  const { data: incidents } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => incidentsApi.list(),
  });

  const executeMutation = useMutation({
    mutationFn: runbooksApi.execute,
    onSuccess: (exec) => {
      toast.success(`Runbook execution #${exec.id} initiated (${exec.status})`);
      queryClient.invalidateQueries({ queryKey: ['executions'] });
      queryClient.invalidateQueries({ queryKey: ['approvals'] });
      queryClient.invalidateQueries({ queryKey: ['incidents'] });
      setConfirmRunbook(null);
    },
    onError: (err: Error) => {
      toast.error(err.message);
      setConfirmRunbook(null);
    },
  });

  const filtered = useMemo(() => {
    if (!runbooks) return [];
    const q = search.trim().toLowerCase();
    return runbooks.filter((r) =>
      q
        ? r.id.toLowerCase().includes(q) ||
          r.name.toLowerCase().includes(q) ||
          r.description.toLowerCase().includes(q)
        : true
    );
  }, [runbooks, search]);

  const targetIncidentId = selectedIncidentId || (incidents?.[0]?.id ? String(incidents[0].id) : '');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative min-w-[240px] flex-1 max-w-sm">
          <Search className="w-4 h-4 text-[#94A3B8] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search runbooks (e.g., DB-001, CPU-001)..."
            className="w-full pl-9 pr-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9]"
          />
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span className="text-[#94A3B8]">Target Incident:</span>
          <select
            value={targetIncidentId}
            onChange={(e) => setSelectedIncidentId(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-[#F1F5F9] max-w-xs"
          >
            {!incidents || incidents.length === 0 ? (
              <option value="">No incidents available</option>
            ) : (
              incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  #{inc.id} — {inc.title}
                </option>
              ))
            )}
          </select>
        </div>
      </div>

      {error ? (
        <ErrorState message={error.message} onRetry={() => refetch()} />
      ) : isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : filtered.length === 0 ? (
        <EmptyState title="No runbooks found" description="No runbooks match your search." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {filtered.map((rb) => (
            <div key={rb.id} className="glass-card glass-card-hover rounded-2xl p-5 flex flex-col justify-between space-y-4">
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-xl bg-[#00E5FF]/10 border border-[#00E5FF]/30 flex items-center justify-center text-[#00E5FF]">
                      <BookOpen className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="font-mono text-xs font-bold text-[#00E5FF]">
                        {rb.id}{' '}
                        {typeof rb.version === 'string' && (
                          <span className="text-[10px] font-normal text-[#94A3B8]">v{rb.version}</span>
                        )}
                      </div>
                      <h3 className="text-sm font-semibold text-[#F1F5F9]">{rb.name}</h3>
                    </div>
                  </div>
                  <RiskBadge risk={rb.risk_level} />
                </div>

                <p className="text-xs text-[#94A3B8] leading-relaxed">{rb.description}</p>

                {rb.steps && rb.steps.length > 0 && (
                  <div className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] space-y-1.5">
                    <div className="text-[10px] uppercase text-[#94A3B8] font-semibold">Steps</div>
                    <ol className="list-decimal list-inside space-y-1 text-[11px] text-[#F1F5F9]">
                      {rb.steps.slice(0, 4).map((s, idx) => (
                        <li key={idx} className="truncate">
                          {typeof s === 'string' ? s : s.description || s.step || s.command || 'Step'}
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
                {Boolean(rb.verification && typeof rb.verification === 'object') && (
                  <div className="p-2.5 rounded-xl bg-[#06101E] border border-[#1B3045] text-[11px] text-[#94A3B8]">
                    <span className="text-[#00E5A0] font-semibold">Verification: </span>
                    {String((rb.verification as Record<string, unknown>).expected_condition || '')}
                  </div>
                )}
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-[#1B3045]">
                <span className="inline-flex items-center gap-1 text-[11px] text-[#94A3B8]">
                  <ShieldAlert className="w-3.5 h-3.5 text-[#F59E0B]" />
                  {rb.requires_approval ? 'Approval Required' : 'Auto-Executable'}
                </span>
                <button
                  onClick={() => setConfirmRunbook(rb)}
                  disabled={!targetIncidentId || rb.enabled === false}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#00E5FF] hover:bg-[#00E5FF]/90 disabled:opacity-40 text-[#030B17] text-xs font-semibold cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5" />
                  Execute
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(confirmRunbook)}
        title={`Execute Runbook ${confirmRunbook?.id}?`}
        description={`This will trigger ${confirmRunbook?.name} on Incident #${targetIncidentId}. ${
          confirmRunbook?.requires_approval
            ? 'Because this runbook requires approval, an approval request will be created.'
            : ''
        }`}
        confirmLabel="Execute Runbook"
        loading={executeMutation.isPending}
        onConfirm={() => {
          if (confirmRunbook && targetIncidentId) {
            executeMutation.mutate({
              incident_id: Number(targetIncidentId),
              runbook_id: confirmRunbook.id,
              requested_by: 'sre_operator',
            });
          }
        }}
        onCancel={() => setConfirmRunbook(null)}
      />
    </div>
  );
}
