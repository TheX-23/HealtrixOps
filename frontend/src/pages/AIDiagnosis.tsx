import { useState } from 'react';
import { motion } from 'framer-motion';
import { useQuery } from '@tanstack/react-query';
import { BrainCircuit, CheckCircle2, FileText, ShieldCheck } from 'lucide-react';
import { incidentsApi } from '@/api/incidents';
import { RiskBadge, SeverityBadge, StatusBadge } from '@/components/common/Badges';
import { EmptyState, LoadingSkeleton } from '@/components/common/StateViews';
import { useAppStore } from '@/store/useAppStore';
import { formatTimestamp, safeStringify } from '@/utils/format';

export function AIDiagnosis() {
  const isAdmin = useAppStore((state) => state.authRole === 'admin');
  const { data: incidents, isLoading } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => incidentsApi.list(),
  });

  const [selectedId, setSelectedId] = useState<string>('');
  const activeIncident =
    incidents?.find((i) => String(i.id) === selectedId) || incidents?.[0] || null;

  const { data: auditLogs } = useQuery({
    queryKey: ['incident-audit', String(activeIncident?.id || '')],
    queryFn: () => incidentsApi.auditLogs(activeIncident!.id),
    enabled: isAdmin && Boolean(activeIncident?.id),
  });

  if (isLoading) return <LoadingSkeleton rows={4} />;
  if (!incidents || incidents.length === 0) {
    return (
      <EmptyState
        title="No incidents to diagnose"
        description="Create or ingest an incident to inspect AI root cause analysis."
      />
    );
  }

  const stages = [
    'Detect',
    'Analyse',
    'Diagnose',
    'Select Runbook',
    'Security Validation',
    'Execute',
    'Verify',
    'Resolve',
  ];
  const s = (activeIncident?.status || '').toUpperCase();
  const stageIdx = ({
    DETECTED: 0, ANALYZING: 1, DIAGNOSED: activeIncident?.recommended_runbook_id ? 3 : 2,
    AWAITING_APPROVAL: 4, PENDING_APPROVAL: 4, EXECUTING: 5, AWAITING_VERIFICATION: 6, RESOLVED: 7,
  } as Record<string, number>)[s] ?? -1;
  const processing = s === 'ANALYZING' || s === 'EXECUTING' || s === 'AWAITING_VERIFICATION';

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-6"
    >
      {/* 8-Stage Autonomous Investigation Pipeline */}
      <div className="glass-card rounded-2xl p-4">
        <div className="text-[11px] font-mono uppercase tracking-wider text-[#94A3B8] mb-3">
          Autonomous Investigation Lifecycle
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
          {stages.map((label, idx) => {
            const done = s === "RESOLVED" || idx < stageIdx;
            const current = s !== "RESOLVED" && idx === stageIdx;
            return (
              <div
                key={label}
                aria-current={current ? "step" : undefined}
                data-processing={current && processing ? true : undefined}
                className={`px-2.5 py-2 rounded-xl border text-[11px] font-medium flex items-center gap-1.5 ${
                  current
                    ? 'bg-[#F59E0B]/15 border-[#F59E0B]/50 text-[#F59E0B]'
                    : done
                    ? 'bg-[#10B981]/10 border-[#10B981]/40 text-[#10B981]'
                    : 'bg-[#0B0F12] border-[#252D32] text-[#64748B]'
                }`}
              >
                {done ? <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> : <span className="font-mono">{idx + 1}.</span>}
                <span className="truncate">{label}</span>
              </div>
            );
          })}
        </div>
      </div>
      <div className="ai-panel-glow rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#8B5CF6]/20 border border-[#8B5CF6]/40 flex items-center justify-center text-[#C026D3]">
            <BrainCircuit className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#F1F5F9]">AI Diagnosis Workspace</h2>
            <p className="text-xs text-[#94A3B8]">
              Inspect backend-generated root cause analysis and remediation plans
            </p>
          </div>
        </div>

        <select
          value={String(activeIncident?.id || '')}
          onChange={(e) => setSelectedId(e.target.value)}
          className="px-3 py-2 rounded-xl bg-[#06101E] border border-[#8B5CF6]/40 text-xs text-[#F1F5F9] min-w-[260px]"
        >
          {incidents.map((inc) => (
            <option key={inc.id} value={inc.id}>
              #{inc.id} — {inc.title} ({inc.severity})
            </option>
          ))}
        </select>
      </div>

      {activeIncident && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="ai-panel-glow rounded-2xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <SeverityBadge severity={activeIncident.severity} />
                <StatusBadge status={activeIncident.status} />
              </div>
              <RiskBadge risk={activeIncident.risk_level} />
            </div>

            <div className="space-y-3 text-xs">
              <div className="p-3.5 rounded-xl bg-[#06101E]/85 border border-[#1B3045]">
                <div className="text-[#94A3B8] text-[11px]">Detected Category</div>
                <div className="text-sm font-semibold text-[#F1F5F9] mt-0.5">
                  {activeIncident.category || 'Uncategorized'}
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-[#06101E]/85 border border-[#1B3045]">
                <div className="text-[#94A3B8] text-[11px]">Root Cause Analysis</div>
                <div className="text-[#F1F5F9] mt-1 leading-relaxed">
                  {activeIncident.root_cause || 'No root cause recorded yet.'}
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-[#06101E]/85 border border-[#1B3045]">
                <div className="text-[#94A3B8] text-[11px]">Recommended Remediation</div>
                <div className="text-[#F1F5F9] mt-1 leading-relaxed">
                  {activeIncident.recommended_action || 'No remediation action recommended.'}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="p-3.5 rounded-xl bg-[#06101E]/85 border border-[#1B3045]">
                  <div className="text-[#94A3B8] text-[11px]">Suggested Runbook</div>
                  <div className="font-mono text-[#00E5FF] font-semibold mt-0.5">
                    {activeIncident.recommended_runbook_id || 'None'}
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-[#06101E]/85 border border-[#1B3045]">
                  <div className="text-[#94A3B8] text-[11px]">Human Approval</div>
                  <div className="flex items-center gap-1.5 text-[#F1F5F9] font-semibold mt-0.5">
                    <ShieldCheck className="w-3.5 h-3.5 text-[#F59E0B]" />
                    {activeIncident.requires_approval ? 'Required' : 'Not Required'}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="space-y-6">
            <div className="glass-card rounded-2xl p-5 space-y-3">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-[#00E5FF]" />
                <h3 className="text-sm font-semibold text-[#F1F5F9]">Incident Context & Logs</h3>
              </div>
              <p className="text-xs text-[#94A3B8]">{activeIncident.description}</p>
              <pre className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] text-[11px] font-mono text-[#94A3B8] overflow-x-auto max-h-40 whitespace-pre-wrap">
                {activeIncident.logs || 'No logs attached.'}
              </pre>
              {activeIncident.metrics && (
                <pre className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] text-[11px] font-mono text-[#00E5FF] overflow-x-auto max-h-32">
                  {safeStringify(activeIncident.metrics)}
                </pre>
              )}
            </div>

            <div className="glass-card rounded-2xl p-5 space-y-3">
              <h3 className="text-sm font-semibold text-[#F1F5F9]">Related Audit Events</h3>
              {!auditLogs || auditLogs.length === 0 ? (
                <p className="text-xs text-[#94A3B8]">No audit events for this incident.</p>
              ) : (
                <div className="space-y-2 max-h-48 overflow-y-auto">
                  {auditLogs.map((log) => (
                    <div key={log.id} className="p-2.5 rounded-xl bg-[#06101E] border border-[#1B3045] text-xs flex justify-between">
                      <span className="text-[#F1F5F9]">{log.action}</span>
                      <span className="text-[#94A3B8]">{formatTimestamp(log.created_at)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </motion.div>
  );
}
