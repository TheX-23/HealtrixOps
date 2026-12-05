import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, ShieldCheck, X } from 'lucide-react';
import { toast } from 'sonner';
import { approvalsApi } from '@/api/approvals';
import { RiskBadge, StatusBadge } from '@/components/common/Badges';
import { ConfirmDialog, EmptyState, ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { useAppStore } from '@/store/useAppStore';
import { formatTimestamp } from '@/utils/format';
import type { Approval } from '@/types/api';

export function Approvals() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const authRole = useAppStore((s) => s.authRole);
  const authActor = useAppStore((s) => s.authActor);
  const isAdmin = authRole === 'admin';

  const [comment, setComment] = useState('Approved after risk review');
  const [decisionTarget, setDecisionTarget] = useState<{
    approval: Approval;
    action: 'approve' | 'reject';
  } | null>(null);

  const { data: approvals, isLoading, error, refetch } = useQuery({
    queryKey: ['approvals'],
    queryFn: approvalsApi.list,
    refetchInterval: 10000,
  });

  const decisionMutation = useMutation({
    mutationFn: ({ id, action }: { id: number; action: 'approve' | 'reject' }) =>
      action === 'approve'
        ? approvalsApi.approve(id, { actor: authActor || 'admin', comment: comment.trim() || 'Approved' })
        : approvalsApi.reject(id, { actor: authActor || 'admin', comment: comment.trim() || 'Rejected' }),
    onSuccess: (_, vars) => {
      toast.success(`Approval #${vars.id} ${vars.action}d`);
      queryClient.invalidateQueries({ queryKey: ['approvals'] });
      queryClient.invalidateQueries({ queryKey: ['incidents'] });
      queryClient.invalidateQueries({ queryKey: ['executions'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      setDecisionTarget(null);
    },
    onError: (err: Error) => {
      toast.error(err.message);
      setDecisionTarget(null);
    },
  });

  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;
  if (isLoading) return <LoadingSkeleton rows={4} />;

  const pending = (approvals || []).filter((a) => a.status.toUpperCase() === 'PENDING');
  const approvedCount = (approvals || []).filter((a) => a.status.toUpperCase() === 'APPROVED').length;
  const rejectedCount = (approvals || []).filter((a) => a.status.toUpperCase() === 'REJECTED').length;
  const history = (approvals || []).filter((a) => a.status.toUpperCase() !== 'PENDING');

  return (
    <div className="space-y-6">
      {/* Compact Summary Strip */}
      <div className="grid grid-cols-3 gap-3">
        <div className="glass-card rounded-xl p-3.5">
          <div className="text-[11px] text-[#94A3B8]">Pending</div>
          <div className="text-xl font-bold text-[#F59E0B] mt-0.5">{pending.length}</div>
        </div>
        <div className="glass-card rounded-xl p-3.5">
          <div className="text-[11px] text-[#94A3B8]">Approved</div>
          <div className="text-xl font-bold text-[#10B981] mt-0.5">{approvedCount}</div>
        </div>
        <div className="glass-card rounded-xl p-3.5">
          <div className="text-[11px] text-[#94A3B8]">Rejected</div>
          <div className="text-xl font-bold text-[#EF4444] mt-0.5">{rejectedCount}</div>
        </div>
      </div>

      {/* Actor & Comment Bar */}
      <div className="glass-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <ShieldCheck className="w-5 h-5 text-[#F59E0B]" />
          <div>
            <div className="text-sm font-semibold text-[#F1F5F9]">
              Pending Approvals: <span className="text-[#F59E0B]">{pending.length}</span>
            </div>
            <div className="text-xs text-[#94A3B8]">High-risk runbooks require explicit human authorization</div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#94A3B8]">
            Signed in: <strong className="text-[#F1F5F9]">{authActor || 'unknown'}</strong> ({authRole})
          </span>
          <input
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Decision comment"
            disabled={!isAdmin}
            className="px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9] w-60 disabled:opacity-50"
          />
        </div>
      </div>

      {!isAdmin && (
        <div className="p-3.5 rounded-xl bg-[#F59E0B]/10 border border-[#F59E0B]/35 text-xs text-[#F59E0B]">
          Administrator role required to approve or reject high-risk recovery executions.
        </div>
      )}

      {/* Pending List */}
      {pending.length === 0 ? (
        <EmptyState
          title="No pending approvals"
          description="All high-risk remediation requests have been reviewed."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {pending.map((app) => (
            <div key={app.id} className="glass-card rounded-2xl p-5 space-y-4 border-[#F59E0B]/35">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-[#00E5FF]">Approval #{app.id}</span>
                <RiskBadge risk={app.risk_level || 'HIGH'} />
              </div>

              <div className="text-xs space-y-1">
                <div>
                  Incident:{' '}
                  <button
                    onClick={() => navigate(`/incidents/${app.incident_id}`)}
                    className="text-[#00E5FF] hover:underline font-medium cursor-pointer"
                  >
                    #{app.incident_id}
                  </button>
                </div>
                <div>
                  Runbook: <span className="font-mono text-[#F1F5F9]">{app.runbook_id}</span>
                </div>
                <div className="text-[#94A3B8]">Requested: {formatTimestamp(app.created_at)}</div>
              </div>

              <div className="flex items-center gap-2 pt-2">
                <button
                  onClick={() => isAdmin && setDecisionTarget({ approval: app, action: 'approve' })}
                  disabled={!isAdmin}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-[#00E5A0] hover:bg-[#00E5A0]/90 disabled:opacity-40 disabled:cursor-not-allowed text-[#030B17] text-xs font-semibold cursor-pointer"
                >
                  <Check className="w-4 h-4" />
                  Approve
                </button>
                <button
                  onClick={() => isAdmin && setDecisionTarget({ approval: app, action: 'reject' })}
                  disabled={!isAdmin}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-[#FF4757]/15 hover:bg-[#FF4757]/25 disabled:opacity-40 disabled:cursor-not-allowed text-[#FF4757] border border-[#FF4757]/40 text-xs font-semibold cursor-pointer"
                >
                  <X className="w-4 h-4" />
                  Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* History */}
      {history.length > 0 && (
        <div className="glass-card rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[#F1F5F9]">Approval History</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#1B3045] text-[11px] text-[#94A3B8] uppercase">
                  <th className="py-2 px-3">ID</th>
                  <th className="py-2 px-3">Incident</th>
                  <th className="py-2 px-3">Runbook</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 px-3">Actor</th>
                  <th className="py-2 px-3">Comment</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1B3045]/60">
                {history.map((app) => (
                  <tr key={app.id}>
                    <td className="py-2.5 px-3 font-mono text-[#00E5FF]">#{app.id}</td>
                    <td className="py-2.5 px-3">#{app.incident_id}</td>
                    <td className="py-2.5 px-3 font-mono">{app.runbook_id}</td>
                    <td className="py-2.5 px-3">
                      <StatusBadge status={app.status} />
                    </td>
                    <td className="py-2.5 px-3 text-[#94A3B8]">{app.actor || '—'}</td>
                    <td className="py-2.5 px-3 text-[#94A3B8]">{app.comment || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(decisionTarget)}
        title={`${decisionTarget?.action === 'approve' ? 'Approve' : 'Reject'} Request #${decisionTarget?.approval.id}?`}
        description={`Actor: "${authActor || 'admin'}" — Comment: "${comment}"`}
        confirmLabel={decisionTarget?.action === 'approve' ? 'Approve' : 'Reject'}
        destructive={decisionTarget?.action === 'reject'}
        loading={decisionMutation.isPending}
        onConfirm={() =>
          decisionTarget &&
          decisionMutation.mutate({
            id: decisionTarget.approval.id,
            action: decisionTarget.action,
          })
        }
        onCancel={() => setDecisionTarget(null)}
      />
    </div>
  );
}
