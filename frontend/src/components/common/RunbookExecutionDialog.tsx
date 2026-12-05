import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { runbooksApi } from '@/api/runbooks';
import { ConfirmDialog } from '@/components/common/StateViews';
import type { Incident, Runbook } from '@/types/api';

export function requiresRunbookApproval(runbook: Runbook) {
  return runbook.requires_approval || ['HIGH', 'CRITICAL'].includes(runbook.risk_level);
}

function targetField(runbook: Runbook) {
  return (['target_service', 'target_host'] as const).find((field) => runbook.allowed_parameters?.[field]);
}

function eligibleTargets(runbook: Runbook) {
  const field = targetField(runbook);
  const allowed = field && runbook.allowed_parameters?.[field]?.allowed_values;
  return (runbook.eligible_targets ?? runbook.applicable_targets ?? []).filter((target) => !allowed || allowed.includes(target));
}

const DEMO_TARGET_IDS = new Set([
  'demo-web',
  'demo-api',
  'demo-cache',
  'demo-storage',
  'demo-worker',
  'demo-db',
]);

export function runbookBlockReason(runbook: Runbook, incident?: Incident) {
  if (runbook.enabled === false) return 'This runbook is disabled.';
  if (runbook.action_kind === 'unsupported') return 'Automated recovery is unavailable for this runbook. Review the recovery steps for manual follow-up.';
  if (!eligibleTargets(runbook).length) return 'No targets are authorized for this runbook.';
  if (!incident) return 'Select an incident to execute this runbook.';
  if (incident.is_seeded) return 'Seeded demo incidents cannot run recovery actions.';
  if (incident.monitored_target?.trim().toLowerCase() === 'host') {
    return 'Host targets are excluded from automated recovery.';
  }
  const targets = eligibleTargets(runbook);
  const monitored = incident.monitored_target?.trim().toLowerCase();
  if (monitored && DEMO_TARGET_IDS.has(monitored) && !targets.includes(monitored)) {
    return 'This runbook does not support the incident target: ' + incident.monitored_target + '.';
  }
  return null;
}

export function RunbookExecutionDialog({ runbook, incident, onClose, onApprovalRequested }: {
  runbook: Runbook;
  incident: Incident;
  onClose: () => void;
  onApprovalRequested?: () => void;
}) {
  const client = useQueryClient();
  const field = targetField(runbook);
  const targets = eligibleTargets(runbook);
  const initialTarget =
    incident.monitored_target && targets.includes(incident.monitored_target)
      ? incident.monitored_target
      : targets[0] ?? '';
  const [target, setTarget] = useState(initialTarget);
  const targetLocked = Boolean(incident.monitored_target && targets.includes(incident.monitored_target));
  const blocked = runbookBlockReason(runbook, incident);
  const needsApproval = requiresRunbookApproval(runbook);
  const categoryMismatch = incident.category && runbook.supported_categories?.length &&
    !runbook.supported_categories.some((category) => category.toUpperCase() === incident.category?.toUpperCase());
  const mutation = useMutation({
    mutationFn: runbooksApi.execute,
    onSuccess: (execution) => {
      if (execution.status === 'AWAITING_APPROVAL') {
        toast.success('Execution #' + execution.id + ' is awaiting administrator approval.');
      } else if (execution.status === 'FAILED' || execution.status === 'REJECTED') {
        toast.error('Execution #' + execution.id + ' ended with status ' + execution.status + '.');
      } else {
        toast.success('Execution #' + execution.id + ' recorded: ' + execution.status + '.');
      }
      for (const key of [['executions'], ['approvals'], ['incidents'], ['incident', String(incident.id)], ['analytics'], ['tickets']]) {
        void client.invalidateQueries({ queryKey: key });
      }
      onClose();
      if (execution.status === "AWAITING_APPROVAL") onApprovalRequested?.();
    },
  });

  return (
    <ConfirmDialog open title={'Execute ' + runbook.id + '?'}
      description={'Incident #' + incident.id + ' · ' + incident.title}
      confirmLabel={needsApproval ? 'Request Approval' : 'Execute Runbook'}
      loading={mutation.isPending} confirmDisabled={Boolean(blocked) || !targets.includes(target)}
      onConfirm={() => {
        if (blocked || !targets.includes(target) || mutation.isPending) return;
        mutation.mutate({
          incident_id: incident.id,
          runbook_id: runbook.id,
          target_id: target,
          parameters: field ? { [field]: target } : undefined,
        });
      }}
      onCancel={onClose}>
      <label className="block space-y-2 text-xs">
        <span>Execution target</span>
        <select className="w-full rounded-lg border bg-[#0B0F12] px-3 py-2"
          value={target} disabled={targetLocked || mutation.isPending}
          onChange={(event) => { setTarget(event.target.value); mutation.reset(); }}>
          <option value="">Select an approved demo target</option>
          {targets.map((item) => <option key={item}>{item}</option>)}
        </select>
      </label>
      {needsApproval && <p className="text-xs text-amber-300">Execution waits for an administrator decision.</p>}
      {Boolean(categoryMismatch) && <p className="text-xs text-amber-300">The incident category is outside this runbook’s listed categories.</p>}
      {(blocked || mutation.error) && <p role="alert" className="text-xs text-rose-300">{blocked || mutation.error?.message}</p>}
    </ConfirmDialog>
  );
}
