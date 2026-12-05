import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, BrainCircuit, Play, Clock, FileText } from 'lucide-react';
import { toast } from 'sonner';
import { incidentsApi } from '@/api/incidents';
import { executionsApi } from '@/api/executions';
import { ticketsApi } from '@/api/tickets';
import { RunbookExecutionDialog } from '@/components/common/RunbookExecutionDialog';
import { runbooksApi } from '@/api/runbooks';
import { SeverityBadge, StatusBadge, RiskBadge } from '@/components/common/Badges';
import { ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { useAppStore } from '@/store/useAppStore';
import { formatTimestamp, safeStringify } from '@/utils/format';

export function IncidentDetails() {
  const admin = useAppStore((state) => state.authRole === "admin");
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [newStatus, setNewStatus] = useState('');

  const {
    data: incident,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['incident', id],
    queryFn: () => incidentsApi.get(id!),
    enabled: Boolean(id),
  });

  const { data: auditLogs, error: auditError } = useQuery({
    queryKey: ['incident-audit', id],
    queryFn: () => incidentsApi.auditLogs(id!),
    enabled: admin && Boolean(id),
  });

  const { data: recommendedRunbook } = useQuery({
    queryKey: ['runbook', incident?.recommended_runbook_id],
    queryFn: () => runbooksApi.get(incident!.recommended_runbook_id!),
    enabled: Boolean(incident?.recommended_runbook_id),
  });

  const { data: executions } = useQuery({
    queryKey: ['executions'],
    queryFn: executionsApi.list,
  });

  const { data: tickets } = useQuery({
    queryKey: ['tickets'],
    queryFn: ticketsApi.list,
  });

  const updateMutation = useMutation({
    mutationFn: (status: string) => incidentsApi.update(id!, { status }),
    onSuccess: () => {
      toast.success('Incident updated');
      queryClient.invalidateQueries({ queryKey: ['incident', id] });
      queryClient.invalidateQueries({ queryKey: ['incidents'] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const [showRunbook, setShowRunbook] = useState(false);
  const recommendation = incident?.recommended_runbook_id;
  const runbook = useQuery({
    queryKey: ['runbooks', recommendation],
    queryFn: () => runbooksApi.get(recommendation!),
    enabled: showRunbook && Boolean(recommendation),
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (error || !incident) {
    return <ErrorState message={error?.message || 'Incident not found'} onRetry={() => refetch()} />;
  }

  const relatedExecutions = (executions || []).filter((e) => e.incident_id === incident.id);
  const relatedTickets = (tickets || []).filter((t) => t.incident_id === incident.id);

  const detected = incident.first_seen_at || incident.created_at;
  const elapsed = incident.resolved_at ? Date.parse(incident.resolved_at) - Date.parse(detected) : null;
  return (
    <div className="space-y-6">
      <section className="glass-card rounded-2xl p-4" aria-label="Incident timeline">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[
            ['Affected infrastructure', incident.monitored_target || 'Unavailable'],
            ['Detected', formatTimestamp(detected)],
            ['Analyzed', formatTimestamp(incident.analyzed_at)],
            ['Time to resolution', elapsed !== null && Number.isFinite(elapsed) && elapsed >= 0 ? (elapsed / 60000).toFixed(1) + ' min' : '?'],
          ].map(([label, value]) => <div key={label}><p className="text-xs text-slate-400">{label}</p><p className="mt-1 text-sm">{value}</p></div>)}
        </div>
      </section>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          onClick={() => navigate('/incidents')}
          className="inline-flex items-center gap-2 text-xs text-[#94A3B8] hover:text-[#F1F5F9] cursor-pointer"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Incidents
        </button>

        <div className="flex items-center gap-2">
          <select
            value={newStatus || incident.status}
            onChange={(e) => {
              setNewStatus(e.target.value);
              updateMutation.mutate(e.target.value);
            }}
            className="px-3 py-1.5 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9]"
          >
            <option value="DETECTED">DETECTED</option>
            <option value="ANALYZING">ANALYZING</option>
            <option value="DIAGNOSED">DIAGNOSED</option>
            <option value="AWAITING_APPROVAL">AWAITING APPROVAL</option>
            <option value="AWAITING_VERIFICATION">AWAITING VERIFICATION</option>
            <option value="EXECUTING">EXECUTING</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="FAILED">FAILED</option>
          </select>

          {incident.recommended_runbook_id && (
            <button
              onClick={() => setShowRunbook(true)}
              disabled={Boolean(incident.is_seeded) || (showRunbook && runbook.isLoading)}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#00E5FF] text-[#030B17] text-xs font-semibold cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" />
              {showRunbook && runbook.isLoading ? 'Loading runbook?' : 'Run ' + incident.recommended_runbook_id}
            </button>
          )}
        </div>
      </div>

      {/* Header Card */}
      <div className="glass-card rounded-2xl p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-sm text-[#00E5FF]">#{incident.id}</span>
              <SeverityBadge severity={incident.severity} />
              <StatusBadge status={incident.status} />
              {Boolean(incident.is_seeded) && <span className="text-xs">Seeded record</span>}
            </div>
            <h2 className="text-xl font-bold text-[#F1F5F9] mt-2">{incident.title}</h2>
            <p className="text-sm text-[#94A3B8] mt-1">{incident.description}</p>
          </div>
          <div className="text-xs text-[#94A3B8] space-y-1 text-right">
            <div>Source: <span className="text-[#F1F5F9]">{incident.source}</span></div>
            <div>Original severity {incident.original_severity ?? 'Unavailable'}</div>
            <div>AI severity {incident.ai_severity ?? 'Unavailable'}</div>
            <div>Effective severity {incident.effective_severity ?? incident.severity}</div>
            <div>Category: <span className="text-[#F1F5F9]">{incident.category || '—'}</span></div>
            <div>Created: <span className="text-[#F1F5F9]">{formatTimestamp(incident.created_at)}</span></div>
          </div>
        </div>
      </div>

      {/* AI Diagnosis & Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="ai-panel-glow rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <BrainCircuit className="w-5 h-5 text-[#C026D3]" />
              <h3 className="text-sm font-semibold text-[#F1F5F9]">AI Root Cause & Remediation</h3>
            </div>
            <RiskBadge risk={recommendedRunbook?.risk_level ?? incident.risk_level} />
          </div>
          <div className="space-y-2.5 text-xs">
            <div className="p-3 rounded-xl bg-[#06101E]/80 border border-[#1B3045]">
              <div className="text-[#94A3B8] text-[11px]">Root Cause</div>
              <div className="text-[#94A3B8] mt-1">
                {[incident.analysis_provider, incident.analysis_model, incident.analysis_confidence].filter(Boolean).join(' ? ')}
              </div>
              <div className="text-[#F1F5F9] mt-1">{incident.root_cause || 'Not yet diagnosed'}</div>
            </div>
            <div className="p-3 rounded-xl bg-[#06101E]/80 border border-[#1B3045]">
              <div className="text-[#94A3B8] text-[11px]">Recommended Action</div>
              <div className="text-[#F1F5F9] mt-1">{incident.recommended_action || '—'}</div>
            </div>
            <div className="flex items-center justify-between p-3 rounded-xl bg-[#06101E]/80 border border-[#1B3045]">
              <span className="text-[#94A3B8]">Recommended Runbook</span>
              <span className="font-mono text-[#00E5FF] font-semibold">
                {incident.recommended_runbook_id || 'None'}
                {recommendedRunbook?.requires_approval && ' ? Approval required'}
              </span>
            </div>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4 text-[#00E5FF]" />
            <h3 className="text-sm font-semibold text-[#F1F5F9]">Logs & Metrics</h3>
          </div>
          <pre className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] text-[11px] font-mono text-[#94A3B8] overflow-x-auto max-h-40 whitespace-pre-wrap">
            {incident.logs || 'No logs attached.'}
          </pre>
          {incident.evidence_json && (
            <pre className="p-3 rounded-xl bg-[#06101E] text-xs overflow-x-auto whitespace-pre-wrap">
              {incident.evidence_json}
            </pre>
          )}
          {incident.metrics && (
            <pre className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] text-[11px] font-mono text-[#00E5FF] overflow-x-auto max-h-32">
              {safeStringify(incident.metrics)}
            </pre>
          )}
        </div>
      </div>

      {/* Executions, Tickets, Audit Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="glass-card rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[#F1F5F9]">Executions ({relatedExecutions.length})</h3>
          {relatedExecutions.length === 0 ? (
            <p className="text-xs text-[#94A3B8]">No executions yet.</p>
          ) : (
            <div className="space-y-2">
              {relatedExecutions.map((ex) => (
                <div key={ex.id} className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[#00E5FF]">#{ex.id} ({ex.runbook_id})</span>
                    <StatusBadge status={ex.status} />
                    <span>Verification {ex.verification_status ?? "Unknown"}</span>
                  </div>
                  <div className="text-[11px] text-[#94A3B8]">{formatTimestamp(ex.started_at ?? ex.created_at)}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[#F1F5F9]">Tickets ({relatedTickets.length})</h3>
          {relatedTickets.length === 0 ? (
            <p className="text-xs text-[#94A3B8]">No linked tickets.</p>
          ) : (
            <div className="space-y-2">
              {relatedTickets.map((t) => (
                <div key={t.id} className="p-3 rounded-xl bg-[#06101E] border border-[#1B3045] text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-[#F1F5F9] truncate">{t.title}</span>
                    <StatusBadge status={t.status} />
                  </div>
                  <div className="text-[11px] text-[#94A3B8]">Ticket #{t.id}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-[#8B5CF6]" />
            <h3 className="text-sm font-semibold text-[#F1F5F9]">Audit Timeline</h3>
          </div>
          {!admin ? <p className="text-xs text-slate-400">Administrator access is required for audit history.</p> : auditError ? (
            <p className="text-xs text-rose-300">{auditError.message}</p>
          ) : !auditLogs || auditLogs.length === 0 ? (
            <p className="text-xs text-[#94A3B8]">No audit entries.</p>
          ) : (
            <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
              {auditLogs.map((log) => (
                <div key={log.id} className="p-2.5 rounded-xl bg-[#06101E] border border-[#1B3045] text-xs">
                  <div className="font-medium text-[#F1F5F9]">{log.action}</div>
                  <div className="text-[11px] text-[#94A3B8] flex justify-between mt-0.5">
                    <span>{log.actor || 'system'}</span>
                    <span>{formatTimestamp(log.timestamp)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
      {showRunbook && runbook.data && (
        <RunbookExecutionDialog runbook={runbook.data} incident={incident} onClose={() => setShowRunbook(false)} />
      )}
      {showRunbook && runbook.error && (
        <ErrorState message={runbook.error.message} onRetry={() => runbook.refetch()} />
      )}
    </div>
  );
}
