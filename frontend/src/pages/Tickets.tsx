import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Search, X } from 'lucide-react';
import { toast } from 'sonner';
import { ticketsApi } from '@/api/tickets';
import { incidentsApi } from '@/api/incidents';
import { StatusBadge } from '@/components/common/Badges';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { formatTimestamp } from '@/utils/format';

export function Tickets() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [createOpen, setCreateOpen] = useState(false);

  const [incidentId, setIncidentId] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');

  const { data: tickets, isLoading, error, refetch } = useQuery({
    queryKey: ['tickets'],
    queryFn: ticketsApi.list,
  });

  const { data: incidents } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => incidentsApi.list(),
  });

  const createMutation = useMutation({
    mutationFn: ticketsApi.create,
    onSuccess: () => {
      toast.success('Ticket created');
      queryClient.invalidateQueries({ queryKey: ['tickets'] });
      setCreateOpen(false);
      setTitle('');
      setDescription('');
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      ticketsApi.update(id, { status }),
    onSuccess: () => {
      toast.success('Ticket status updated');
      queryClient.invalidateQueries({ queryKey: ['tickets'] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const filtered = useMemo(() => {
    if (!tickets) return [];
    const q = search.trim().toLowerCase();
    return tickets.filter((t) => {
      const matchStatus = statusFilter ? t.status === statusFilter : true;
      const matchQ = q
        ? t.title.toLowerCase().includes(q) ||
          t.description.toLowerCase().includes(q) ||
          String(t.id).includes(q)
        : true;
      return matchStatus && matchQ;
    });
  }, [tickets, search, statusFilter]);

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    const targetInc = Number(incidentId || incidents?.[0]?.id);
    if (!targetInc || !title.trim()) {
      toast.error('Incident and title are required');
      return;
    }
    createMutation.mutate({
      incident_id: targetInc,
      title: title.trim(),
      description: description.trim() || title.trim(),
      status: 'OPEN',
    });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 flex-1">
          <div className="relative min-w-[220px] flex-1 max-w-xs">
            <Search className="w-4 h-4 text-[#94A3B8] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tickets..."
              className="w-full pl-9 pr-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9]"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9]"
          >
            <option value="">All Statuses</option>
            <option value="OPEN">OPEN</option>
            <option value="IN_PROGRESS">IN PROGRESS</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="CLOSED">CLOSED</option>
          </select>
        </div>

        <button
          onClick={() => setCreateOpen(true)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#00E5FF] text-[#030B17] text-xs font-semibold cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          Create Ticket
        </button>
      </div>

      {error ? (
        <ErrorState message={error.message} onRetry={() => refetch()} />
      ) : isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : filtered.length === 0 ? (
        <EmptyState title="No tickets found" description="Create a ticket or adjust filters." />
      ) : (
        <div className="glass-card rounded-2xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#1B3045] bg-[#06101E]/60 text-[11px] text-[#94A3B8] uppercase">
                  <th className="py-3 px-4">Ticket ID</th>
                  <th className="py-3 px-4">Incident</th>
                  <th className="py-3 px-4">Title</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Created</th>
                  <th className="py-3 px-4 text-right">Update Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1B3045]/60">
                {filtered.map((t) => (
                  <tr key={t.id} className="hover:bg-[#06101E]/70">
                    <td className="py-3 px-4 font-mono text-[#00E5FF]">#{t.id}</td>
                    <td className="py-3 px-4">#{t.incident_id}</td>
                    <td className="py-3 px-4 font-medium text-[#F1F5F9]">{t.title}</td>
                    <td className="py-3 px-4">
                      <StatusBadge status={t.status} />
                    </td>
                    <td className="py-3 px-4 text-[#94A3B8]">{formatTimestamp(t.created_at)}</td>
                    <td className="py-3 px-4 text-right">
                      <select
                        value={t.status}
                        onChange={(e) => updateMutation.mutate({ id: t.id, status: e.target.value })}
                        className="px-2.5 py-1 rounded-lg bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                      >
                        <option value="OPEN">OPEN</option>
                        <option value="IN_PROGRESS">IN_PROGRESS</option>
                        <option value="RESOLVED">RESOLVED</option>
                        <option value="CLOSED">CLOSED</option>
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="glass-card rounded-2xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#F1F5F9]">Create ITSM Ticket</h2>
              <button onClick={() => setCreateOpen(false)} className="text-[#94A3B8] cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3 text-xs">
              <div>
                <label className="block text-[#94A3B8] mb-1">Incident</label>
                <select
                  value={incidentId || String(incidents?.[0]?.id || '')}
                  onChange={(e) => setIncidentId(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                >
                  {(incidents || []).map((inc) => (
                    <option key={inc.id} value={inc.id}>
                      #{inc.id} — {inc.title}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[#94A3B8] mb-1">Title *</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                  required
                />
              </div>
              <div>
                <label className="block text-[#94A3B8] mb-1">Description</label>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={3}
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setCreateOpen(false)}
                  className="px-4 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#94A3B8] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMutation.isPending}
                  className="px-4 py-2 rounded-xl bg-[#00E5FF] text-[#030B17] font-semibold cursor-pointer"
                >
                  Create
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
