import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { BookOpen, Play, Search, ShieldAlert } from 'lucide-react';
import { runbooksApi } from '@/api/runbooks';
import { incidentsApi } from '@/api/incidents';
import { RiskBadge } from '@/components/common/Badges';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { RunbookExecutionDialog, requiresRunbookApproval, runbookBlockReason } from '@/components/common/RunbookExecutionDialog';
import type { Runbook } from '@/types/api';

export function Runbooks() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const approvalsOnly = params.get('approval') === 'required';
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [selectedIncidentId, setSelectedIncidentId] = useState(() => params.get('incident') ?? '');
  const [confirmRunbook, setConfirmRunbook] = useState<Runbook | null>(null);

  const { data: runbooks, isLoading, error, refetch } = useQuery({
    queryKey: ['runbooks'],
    queryFn: runbooksApi.list,
  });

  const { data: incidents } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => incidentsApi.list(),
  });

  const filtered = useMemo(() => {
    if (!runbooks) return [];
    const q = search.trim().toLowerCase();
    return runbooks.filter((r) => (!approvalsOnly || requiresRunbookApproval(r)) && (!category || r.category === category)).filter((r) =>
      q
        ? r.id.toLowerCase().includes(q) ||
          r.name.toLowerCase().includes(q) ||
          r.description.toLowerCase().includes(q)
        : true
    );
  }, [runbooks, search, category, approvalsOnly]);

  const targetIncident = incidents?.find((incident) => String(incident.id) === selectedIncidentId);
  const targetIncidentId = targetIncident ? String(targetIncident.id) : '';

  return (
    <div className="space-y-6">
      {approvalsOnly && <div className="glass-card flex flex-wrap items-center justify-between gap-2 rounded-xl p-3 text-xs">
        <p className="text-slate-300">Showing runbooks that require administrator approval. Select an incident to continue.</p>
        <Link to="/approvals" className="text-cyan-300 hover:underline">Back to Approvals</Link>
      </div>}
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

        <select aria-label="Runbook category" value={category} onChange={(event) => setCategory(event.target.value)}>
          <option value="">All categories</option>
          {[...new Set(runbooks?.flatMap((runbook) => runbook.category ? [runbook.category] : []))].sort()
            .map((value) => <option key={value}>{value}</option>)}
        </select>
        <div className="flex items-center gap-2 text-xs">
          <span className="text-[#94A3B8]">Target Incident:</span>
          <select
            aria-label="Target Incident"
            value={targetIncidentId}
            onChange={(e) => setSelectedIncidentId(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-[#F1F5F9] max-w-xs"
          >
            {!incidents || incidents.length === 0 ? (
              <option value="">No incidents available</option>
            ) : (
              [<option key="pick" value="">Select an incident</option>, ...incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  #{inc.id} — {inc.title}
                </option>
              ))]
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
          {filtered.map((rb) => {
            const blocked = runbookBlockReason(rb, targetIncident);
            return (
            <div key={rb.id} className="glass-card glass-card-hover rounded-2xl p-5 flex flex-col justify-between space-y-4">
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-xl bg-[#00E5FF]/10 border border-[#00E5FF]/30 flex items-center justify-center text-[#00E5FF]">
                      <BookOpen className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="font-mono text-xs font-bold text-[#00E5FF]">{rb.id}</div>
                      <h3 className="text-sm font-semibold text-[#F1F5F9]">{rb.name}</h3>
                    </div>
                  </div>
                  <RiskBadge risk={rb.risk_level} />
                </div>

                <p className="text-xs text-[#94A3B8] leading-relaxed">{rb.description}</p>

                {Boolean(rb.supported_categories?.length) && <p className="text-xs text-slate-400">
                  Supported incidents: {rb.supported_categories?.join(', ')}
                </p>}
                {Boolean(rb.preconditions?.length) && <details className="text-xs text-slate-300">
                  <summary className="cursor-pointer">Prerequisites</summary>
                  <ul className="mt-1 list-disc pl-4">{rb.preconditions?.map((condition) => <li key={condition}>{condition}</li>)}</ul>
                </details>}
                {rb.steps && rb.steps.length > 0 && (
                  <details className="p-3 rounded-xl bg-[#0B0F12] border border-[#252D32] space-y-1.5">
                    <summary className="cursor-pointer text-xs text-[#94A3B8]">Recovery steps</summary>
                    <ol className="list-decimal list-inside space-y-1 text-[11px] text-[#F1F5F9]">
                      {rb.steps.map((s, idx) => (
                        <li key={idx}>
                          {typeof s === 'string' ? s : s.description || s.step || s.command || 'Step'}
                        </li>
                      ))}
                    </ol>
                  </details>
                )}
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-[#1B3045]">
                <span className="inline-flex items-center gap-1 text-[11px] text-[#94A3B8]">
                  <ShieldAlert className="w-3.5 h-3.5 text-[#F59E0B]" />
                  {requiresRunbookApproval(rb) ? 'Approval Required' : 'Auto-Executable'}
                </span>
                <button
                  onClick={() => setConfirmRunbook(rb)}
                  disabled={Boolean(blocked)}
                  title={blocked ?? undefined}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#00E5FF] hover:bg-[#00E5FF]/90 disabled:opacity-40 text-[#030B17] text-xs font-semibold cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5" />
                  {rb.enabled === false || rb.action_kind === "unsupported" || rb.eligible_targets?.length === 0 ? "Unavailable" : "Execute"}
                </button>
              </div>
              {blocked && (targetIncident || rb.action_kind === "unsupported" || rb.eligible_targets?.length === 0) && <p className="text-xs text-amber-300">{blocked}</p>}
            </div>
            );
          })}
        </div>
      )}

      {confirmRunbook && targetIncident && (
        <RunbookExecutionDialog key={confirmRunbook.id} runbook={confirmRunbook}
          incident={targetIncident} onClose={() => setConfirmRunbook(null)}
          onApprovalRequested={approvalsOnly ? () => navigate("/approvals") : undefined} />
      )}
    </div>
  );
}
