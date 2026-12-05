import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { incidentsApi } from '@/api/incidents';
import { ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { useAppStore } from '@/store/useAppStore';
import { formatTimestamp, safeStringify } from '@/utils/format';

export function AuditLogs() {
  const admin = useAppStore((state) => state.authRole === 'admin');
  const [selected, setSelected] = useState('');
  const [search, setSearch] = useState('');
  const [action, setAction] = useState('');
  const [paused, setPaused] = useState(false);
  const incidents = useQuery({ queryKey: ['incidents'], queryFn: () => incidentsApi.list(), enabled: admin });
  const id = selected || String(incidents.data?.[0]?.id ?? '');
  const events = useQuery({
    queryKey: ['incident-audit', id], queryFn: () => incidentsApi.auditLogs(id),
    enabled: admin && Boolean(id) && !paused,
  });
  if (!admin) return <p className="glass-card rounded-2xl p-5 text-sm">Administrator access is required to view audit records.</p>;
  if (incidents.error) return <ErrorState message={incidents.error.message} onRetry={() => incidents.refetch()} />;
  if (incidents.isLoading) return <LoadingSkeleton rows={4} />;
  const entries = events.data ?? [];
  const kinds = [...new Set(entries.map((entry) => entry.action))].sort();
  const query = search.trim().toLowerCase();
  const visible = entries.filter((entry) => (!action || action === entry.action) &&
    [entry.action, entry.actor, formatTimestamp(entry.created_at)].join(' ').toLowerCase().includes(query));
  return (
    <section className="glass-card rounded-2xl p-4 space-y-4">
      <div className="flex flex-wrap gap-3">
        <select aria-label="Audit incident" value={id} onChange={(e) => { setSelected(e.target.value); setAction(''); setPaused(false); }}>
          {!id && <option value="">No incidents</option>}
          {incidents.data?.map((entry) => <option key={entry.id} value={entry.id}>#{entry.id} {entry.title}</option>)}
        </select>
        <input aria-label="Search audit events" placeholder="Search event or actor" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Audit event type" value={action} onChange={(e) => setAction(e.target.value)}>
          <option value="">All events</option>{kinds.map((kind) => <option key={kind}>{kind}</option>)}
        </select>
        <button type="button" className="workspace-control" onClick={() => setPaused((value) => !value)}>{paused ? 'Resume updates' : 'Pause updates'}</button>
      </div>
      {events.isLoading ? <LoadingSkeleton rows={4} /> : events.error ? (
        <ErrorState message={events.error.message} onRetry={() => events.refetch()} />
      ) : visible.length === 0 ? <p className="py-4 text-sm text-slate-400">No matching audit events.</p> : (
        <div className="divide-y divide-[#252D32] font-mono text-xs">
          {[...visible].reverse().map((entry) => (
            <details key={entry.id} className="py-2.5">
              <summary className="cursor-pointer break-words">
                <time className="mr-3 text-slate-400">{formatTimestamp(entry.created_at)}</time>
                <span className={/FAILED|REJECTED|BLOCKED/.test(entry.action) ? 'text-rose-300' : /VERIFIED|GRANTED/.test(entry.action) ? 'text-emerald-300' : 'text-cyan-300'}>{entry.action}</span>
                <span className="ml-3 text-slate-400">{entry.actor ?? '—'}</span>
              </summary>
              <pre className="mt-2 whitespace-pre-wrap break-words text-slate-300">{entry.details ? safeStringify(entry.details) : 'No details recorded.'}</pre>
            </details>
          ))}
        </div>
      )}
    </section>
  );
}
