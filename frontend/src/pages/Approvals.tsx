import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { motion, AnimatePresence } from 'framer-motion';
import { ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import { approvalsApi } from '@/api/approvals';
import { RiskBadge } from '@/components/common/Badges';
import { ConfirmDialog, ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { useAppStore } from '@/store/useAppStore';
import type { Approval } from '@/types/api';
import { formatTimestamp } from '@/utils/format';

const muted = 'text-[#94A3B8]';
const control = 'rounded-lg border border-[#252D32] bg-[#080B14] px-3 py-2 text-xs text-[#F8FAFC]';
const decisionButton = 'rounded-lg border px-4 py-2 text-xs font-semibold transition-colors disabled:opacity-40';
const colors: Record<string, string> = {
  PENDING: 'text-[#F59E0B]',
  APPROVED: 'text-[#10B981]',
  REJECTED: 'text-[#F43F5E]',
};

function needsReconfiguration(approval: Approval) {
  return !approval.snapshot_recorded || !approval.target_id;
}

function statusLabel(value: string) {
  return value.trim().toUpperCase();
}

function runbook(approval: Approval) {
  return approval.runbook_name || approval.runbook_id || '—';
}

function Details({ approval }: { approval: Approval }) {
  return (
    <dl className="grid gap-3 text-xs sm:grid-cols-2">
      {[
        ['Affected infrastructure', approval.affected_infrastructure],
        ['Proposed recovery action', approval.requested_action],
        ['AI diagnosis', approval.diagnosis],
        ['Operational impact', approval.operational_impact],
        ['Security validation', approval.snapshot_recorded ? 'Approval snapshot recorded' : 'Snapshot unavailable'],
        ['Expires', approval.expires_at ? formatTimestamp(approval.expires_at) : null],
        ['Execution', approval.execution_status],
        ['Recovery verification', approval.verification_status],
      ].map(([label, value]) => (
        <div key={label}><dt className={muted}>{label}</dt><dd className="mt-0.5 break-words">{value || '—'}</dd></div>
      ))}
      {approval.evidence && (
        <div className="sm:col-span-2">
          <dt className={muted}>Supporting evidence</dt>
          <dd className="mt-1 max-h-32 overflow-auto whitespace-pre-wrap break-words">{approval.evidence}</dd>
        </div>
      )}
    </dl>
  );
}

export function Approvals() {
  const navigate = useNavigate();
  const client = useQueryClient();
  const administrator = useAppStore((state) => state.authRole === 'admin');
  const actor = useAppStore((state) => state.authActor);
  const online = useAppStore((state) => state.backendOnline);
  const reducedMotion = useAppStore((state) => state.reducedMotion);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('');
  const [newestFirst, setNewestFirst] = useState(true);
  const [comment, setComment] = useState('');
  const [decision, setDecision] = useState<{ approval: Approval; action: 'approve' | 'reject'; reconfigure?: boolean } | null>(null);
  const { data = [], isLoading, isFetching, error, refetch } = useQuery({
    queryKey: ['approvals'],
    queryFn: approvalsApi.list,
    refetchInterval: 10000,
  });
  const mutation = useMutation({
    mutationFn: ({ id, action, review }: { id: number; action: 'approve' | 'reject'; review: string; reconfigure?: boolean }) =>
      approvalsApi.decide(id, action, review),
    onSuccess: (approval, request) => {
      client.setQueryData<Approval[]>(['approvals'], (rows) =>
        rows?.map((row) => row.id === approval.id ? approval : row));
      toast.success('Approval #' + approval.id + ' ' + statusLabel(approval.approval_status).toLowerCase());
      setDecision(null);
      if (request.reconfigure && approval.approval_status === 'REJECTED') {
        navigate('/runbooks?approval=required&incident=' + approval.incident_id);
      }
      for (const key of ['incidents', 'executions', 'tickets', 'analytics']) {
        void client.invalidateQueries({ queryKey: [key] });
      }
    },
    onError: (failure) => toast.error(failure.message),
    onSettled: () => { void client.invalidateQueries({ queryKey: ['approvals'] }); },
  });

  if (isLoading) return <LoadingSkeleton rows={4} />;
  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;

  const pending = data.filter((row) => statusLabel(row.approval_status) === 'PENDING');
  const historical = data.filter((row) => statusLabel(row.approval_status) !== 'PENDING');
  const statuses = [...new Set(['APPROVED', 'REJECTED', ...historical.map((row) => statusLabel(row.approval_status))])];
  const query = search.trim().toLowerCase();
  const history = historical.filter((row) => {
    const searchable = [row.id, row.incident_id, row.incident_title, row.runbook_name,
      row.runbook_id, row.approved_by, row.decision_comment].join(' ').toLowerCase();
    return (!filter || filter === statusLabel(row.approval_status)) && searchable.includes(query);
  }).sort((a, b) => newestFirst
    ? Date.parse(b.created_at) - Date.parse(a.created_at) || b.id - a.id
    : Date.parse(a.created_at) - Date.parse(b.created_at) || a.id - b.id);

  function openDecision(approval: Approval, action: 'approve' | 'reject', reconfigure = false) {
    setComment('');
    setDecision({ approval, action, reconfigure });
  }

  const current = decision && pending.find((row) => row.id === decision.approval.id);
  const canConfirm = Boolean(current && administrator && online && comment.trim() &&
    (decision?.action === 'reject' || !needsReconfiguration(current)));
  const confirmLabel = decision?.reconfigure ? 'Reject & reconfigure' : decision?.action === 'reject' ? 'Reject' : 'Approve';

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-3 gap-3" aria-live="polite">
        {['PENDING', 'APPROVED', 'REJECTED'].map((status) => (
          <div key={status} className="glass-card rounded-xl p-3.5">
            <div className={'text-xs capitalize ' + muted}>{status.toLowerCase()}</div>
            <div className={'text-xl font-bold ' + colors[status]}>
              {data.filter((row) => statusLabel(row.approval_status) === status).length}
            </div>
          </div>
        ))}
      </div>
      {!online && <p role="status" className="text-xs text-[#F59E0B]">Backend offline. Decisions are paused.</p>}
      <section aria-label="Pending approvals" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">Pending Approvals</h2>
          <div className="flex flex-wrap gap-2">
            <button type="button" className={control} disabled={isFetching} onClick={() => void refetch()}>
              {isFetching ? 'Refreshing?' : 'Refresh approvals'}
            </button>
            <Link to="/runbooks?approval=required" className="rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-2 text-xs font-semibold text-cyan-200">
              Request runbook approval
            </Link>
          </div>
        </div>
        {pending.length === 0 && <div className="glass-card rounded-xl p-4 text-xs">
          <p className="font-semibold">No requests are waiting for review.</p>
          <p className={'mt-1 ' + muted}>To create a request, select an incident and submit an approval-required runbook for its demo target.</p>
        </div>}
        {!administrator && pending.length > 0 && <p className={'text-xs ' + muted}>An administrator must sign in to approve or reject requests.</p>}
        <div className="grid gap-4 xl:grid-cols-2">
          <AnimatePresence initial={false}>
            {pending.map((approval) => (
              <motion.article key={approval.id} layout={!reducedMotion} initial={reducedMotion ? false : { opacity: 0 }}
                animate={{ opacity: 1 }} exit={reducedMotion ? undefined : { opacity: 0 }}
                className="glass-card space-y-4 rounded-2xl border border-[#F59E0B]/30 p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="text-xs text-[#22D3EE]">Approval #{approval.id}</div>
                    <Link className="text-sm font-semibold hover:underline" to={'/incidents/' + approval.incident_id}>
                      #{approval.incident_id} {approval.incident_title}
                    </Link>
                  </div>
                  <div className="flex items-center gap-2">
                    <ShieldCheck aria-hidden="true" className="h-5 w-5 text-[#F59E0B] motion-safe:animate-pulse" />
                    <RiskBadge risk={approval.risk_level} />
                  </div>
                </div>
                <p className={'text-xs ' + muted}>{runbook(approval)} · Requested {formatTimestamp(approval.created_at)}</p>
                <Details approval={approval} />
                {needsReconfiguration(approval) && (
                  <p className="text-xs text-amber-300">This request lacks a verified target or security snapshot. Select Approve to review what is missing and prepare a replacement request.</p>
                )}
                <div className="flex gap-2">
                  <button type="button" disabled={!administrator || !online || mutation.isPending}
                    onClick={() => {
                      if (needsReconfiguration(approval)) openDecision(approval, 'reject', true);
                      else openDecision(approval, 'approve');
                    }}
                    className={decisionButton + ' border-emerald-500/40 bg-emerald-500/15 text-emerald-300'}>Approve</button>
                  <button type="button" disabled={!administrator || !online || mutation.isPending}
                    onClick={() => openDecision(approval, 'reject')}
                    className={decisionButton + ' border-rose-500/40 bg-rose-500/15 text-rose-300'}>Reject</button>

                </div>
              </motion.article>
            ))}
          </AnimatePresence>
        </div>
      </section>

      <section className="glass-card space-y-3 rounded-2xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">Approval History</h2>
          <div className="flex flex-wrap gap-2">
            <input className={control} aria-label="Search approval history" placeholder="Search approvals" value={search} onChange={(e) => setSearch(e.target.value)} />
            <select className={control} aria-label="Filter by decision" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="">All decisions</option>
              {statuses.map((status) => <option key={status}>{status}</option>)}
            </select>
            <button type="button" className={control} onClick={() => setNewestFirst((value) => !value)}>
              {newestFirst ? 'Newest first' : 'Oldest first'}
            </button>
          </div>
        </div>
        {history.length === 0 ? (
          <p className={'py-2 text-xs ' + muted}>{historical.length ? 'No approvals match these filters.' : 'No approval decisions recorded.'}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs [&_td]:px-2 [&_td]:py-2 [&_th]:px-2 [&_th]:py-2">
              <thead className={'border-b border-[#252D32] ' + muted}>
                <tr>{['Approval', 'Incident', 'Runbook', 'Risk', 'Decision', 'Reviewer', 'Comment', 'Requested', 'Reviewed'].map((heading) => <th scope="col" key={heading}>{heading}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-[#252D32]">
                {history.map((approval) => (
                  <tr key={approval.id}>
                    <td><details><summary className="cursor-pointer text-[#22D3EE]">#{approval.id}</summary><div className="min-w-60 pt-2"><Details approval={approval} /></div></details></td>
                    <td><Link className="hover:underline" to={'/incidents/' + approval.incident_id}>#{approval.incident_id}</Link></td>
                    <td>{runbook(approval)}</td>
                    <td><RiskBadge risk={approval.risk_level} /></td>
                    <td className={colors[statusLabel(approval.approval_status)] || muted}>{statusLabel(approval.approval_status)}</td>
                    <td>{approval.approved_by || '—'}</td>
                    <td className="max-w-56 break-words">{approval.decision_comment || '—'}</td>
                    <td>{formatTimestamp(approval.created_at)}</td>
                    <td>{formatTimestamp(approval.approved_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {decision && (
        <ConfirmDialog open title={decision.reconfigure
          ? 'Approval setup required for #' + decision.approval.id
          : confirmLabel + ' approval #' + decision.approval.id + '?'}
          description={!current ? 'This request is no longer pending.' : decision.reconfigure
            ? 'This request is missing a verified target or security snapshot. Confirm rejection, then choose an eligible runbook and target to create a fresh request for approval.'
            : 'Signed-in reviewer: ' + (actor || '?')}
          confirmLabel={confirmLabel} destructive={decision.action === 'reject'} loading={mutation.isPending}
          confirmDisabled={!canConfirm}
          onCancel={() => setDecision(null)}
          onConfirm={() => {
            if (!canConfirm || mutation.isPending) return;
            mutation.mutate({ id: decision.approval.id, action: decision.action, review: comment.trim(), reconfigure: decision.reconfigure });
          }}>
          <label className="block space-y-1 text-xs">
            <span>{decision.action === 'reject' ? 'Rejection reason' : 'Review comment'}</span>
            <textarea className={control + ' block w-full'} required maxLength={1000} rows={3} value={comment}
              disabled={mutation.isPending} onChange={(event) => setComment(event.target.value)} />
          </label>
        </ConfirmDialog>
      )}
    </div>
  );
}
