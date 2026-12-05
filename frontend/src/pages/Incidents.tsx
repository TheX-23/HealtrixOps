import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Search, Trash2, Eye, ArrowUpDown, X } from 'lucide-react';
import { toast } from 'sonner';
import { incidentsApi } from '@/api/incidents';
import { SeverityBadge, StatusBadge } from '@/components/common/Badges';
import { ConfirmDialog, EmptyState, ErrorState, LoadingSkeleton } from '@/components/common/StateViews';
import { formatRelativeTime } from '@/utils/format';
import type { Incident, SeverityLevel } from '@/types/api';

export function Incidents() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [sortDesc, setSortDesc] = useState(true);

  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Incident | null>(null);

  // Create form state
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [source, setSource] = useState('monitoring-agent');
  const [severity, setSeverity] = useState<SeverityLevel>('HIGH');
  const [logs, setLogs] = useState('');
  const [metricsText, setMetricsText] = useState('');
  const [autoAnalyze, setAutoAnalyze] = useState(true);

  const {
    data: incidents,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['incidents', severityFilter, statusFilter, categoryFilter],
    queryFn: () =>
      incidentsApi.list({
        severity: severityFilter || undefined,
        status: statusFilter || undefined,
        category: categoryFilter || undefined,
      }),
  });

  const createMutation = useMutation({
    mutationFn: incidentsApi.create,
    onSuccess: (created) => {
      toast.success(`Incident #${created.id} created`);
      queryClient.invalidateQueries({ queryKey: ['incidents'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      setCreateOpen(false);
      setTitle('');
      setDescription('');
      setLogs('');
    },
    onError: (err: Error) => {
      toast.error(err.message || 'Failed to create incident');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => incidentsApi.remove(id),
    onSuccess: () => {
      toast.success('Incident deleted');
      queryClient.invalidateQueries({ queryKey: ['incidents'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      setDeleteTarget(null);
    },
    onError: (err: Error) => {
      toast.error(err.message || 'Cannot delete incident');
      setDeleteTarget(null);
    },
  });

  const categories = useMemo(() => {
    if (!incidents) return [];
    return Array.from(new Set(incidents.map((i) => i.category).filter(Boolean))) as string[];
  }, [incidents]);

  const filtered = useMemo(() => {
    if (!incidents) return [];
    const q = search.trim().toLowerCase();
    const list = incidents.filter((i) =>
      q
        ? i.title.toLowerCase().includes(q) ||
          i.description.toLowerCase().includes(q) ||
          i.source.toLowerCase().includes(q) ||
          String(i.id).includes(q)
        : true
    );
    return [...list].sort((a, b) => (sortDesc ? b.id - a.id : a.id - b.id));
  }, [incidents, search, sortDesc]);

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !description.trim()) {
      toast.error('Title and description are required');
      return;
    }
    let parsedMetrics: Record<string, unknown> | undefined;
    if (metricsText.trim()) {
      try {
        parsedMetrics = JSON.parse(metricsText);
      } catch {
        toast.error('Metrics must be valid JSON');
        return;
      }
    }
    createMutation.mutate({
      title: title.trim(),
      description: description.trim(),
      source: source.trim() || 'manual',
      severity,
      logs: logs.trim() || undefined,
      metrics: parsedMetrics,
      auto_analyze: autoAnalyze,
    });
  };

  return (
    <div className="space-y-5">
      {incidents && <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="Incident severity counts for current API filters">
        {(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] as const).map((level) => (
          <div key={level} className="glass-card flex items-center justify-between rounded-2xl p-3.5">
            <SeverityBadge severity={level} />
            <span className="font-mono text-lg">{incidents.filter((entry) => entry.severity === level).length}</span>
          </div>
        ))}
      </div>}
      {/* Header & Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 flex-1">
          <div className="relative min-w-[220px] flex-1 max-w-xs">
            <Search className="w-4 h-4 text-[#94A3B8] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search incidents..."
              className="w-full pl-9 pr-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9] focus:outline-none focus:border-[#00E5FF]/60"
            />
          </div>

          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9]"
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9]"
          >
            <option value="">All Statuses</option>
            <option value="DETECTED">DETECTED</option>
            <option value="ANALYZING">ANALYZING</option>
            <option value="PENDING_APPROVAL">PENDING APPROVAL</option>
            <option value="EXECUTING">EXECUTING</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="FAILED">FAILED</option>
          </select>

          {categories.length > 0 && (
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="px-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9]"
            >
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          )}

          <button
            onClick={() => setSortDesc((s) => !s)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#94A3B8] hover:text-[#F1F5F9] cursor-pointer"
          >
            <ArrowUpDown className="w-3.5 h-3.5" />
            {sortDesc ? 'Newest' : 'Oldest'}
          </button>
        </div>

        <button
          onClick={() => setCreateOpen(true)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#00E5FF] hover:bg-[#00E5FF]/90 text-[#030B17] text-xs font-semibold transition-colors cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          Report Incident
        </button>
      </div>

      {/* Table */}
      {error ? (
        <ErrorState message={error.message} onRetry={() => refetch()} />
      ) : isLoading ? (
        <LoadingSkeleton rows={5} />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No incidents found"
          description="Adjust your filters or report a new infrastructure incident."
        />
      ) : (
        <div className="glass-card rounded-2xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead className="sticky top-0 z-10">
                <tr className="border-b border-[#1B3045] bg-[#06101E]/60 text-[11px] text-[#94A3B8] uppercase">
                  <th className="py-3 px-4">ID</th>
                  <th className="py-3 px-4">Title</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4">Severity</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Source</th>
                  <th className="py-3 px-4">Created</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1B3045]/60 text-xs">
                {filtered.map((inc) => (
                  <tr key={inc.id} className="hover:bg-[#06101E]/70 transition-colors">
                    <td className="py-3 px-4 font-mono text-[#00E5FF]">#{inc.id}</td>
                    <td
                      onClick={() => navigate(`/incidents/${inc.id}`)}
                      className="py-3 px-4 font-medium text-[#F1F5F9] max-w-[260px] truncate cursor-pointer hover:text-[#00E5FF]"
                    >
                      {inc.title}
                    </td>
                    <td className="py-3 px-4 text-[#94A3B8]">{inc.category || '—'}</td>
                    <td className="py-3 px-4">
                      <SeverityBadge severity={inc.severity} />
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge status={inc.status} />
                    </td>
                    <td className="py-3 px-4 text-[#94A3B8]">{inc.source}</td>
                    <td className="py-3 px-4 text-[#94A3B8]">
                      {formatRelativeTime(inc.created_at)}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          onClick={() => navigate(`/incidents/${inc.id}`)}
                          title="View Details"
                          className="p-1.5 rounded-lg bg-[#06101E] border border-[#1B3045] text-[#94A3B8] hover:text-[#00E5FF] cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => setDeleteTarget(inc)}
                          title="Delete Incident"
                          className="p-1.5 rounded-lg bg-[#06101E] border border-[#1B3045] text-[#94A3B8] hover:text-[#FF4757] cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Create Incident Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="glass-card rounded-2xl max-w-lg w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#F1F5F9]">Report New Incident</h2>
              <button
                onClick={() => setCreateOpen(false)}
                className="text-[#94A3B8] hover:text-[#F1F5F9] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-3 text-xs">
              <div>
                <label className="block text-[#94A3B8] mb-1">Title *</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g., High CPU utilization on prod-api-01"
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                  required
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1">Description *</label>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={3}
                  placeholder="Describe symptoms and impact..."
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[#94A3B8] mb-1">Source</label>
                  <input
                    value={source}
                    onChange={(e) => setSource(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                  />
                </div>
                <div>
                  <label className="block text-[#94A3B8] mb-1">Severity</label>
                  <select
                    value={severity}
                    onChange={(e) => setSeverity(e.target.value as SeverityLevel)}
                    className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
                  >
                    <option value="CRITICAL">CRITICAL</option>
                    <option value="HIGH">HIGH</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="LOW">LOW</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1">Logs (optional)</label>
                <textarea
                  value={logs}
                  onChange={(e) => setLogs(e.target.value)}
                  rows={2}
                  placeholder="Paste relevant error logs..."
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9] font-mono"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1">Metrics JSON (optional)</label>
                <input
                  value={metricsText}
                  onChange={(e) => setMetricsText(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9] font-mono"
                />
              </div>

              <label className="flex items-center gap-2 text-[#F1F5F9] pt-1 cursor-pointer">
                <input
                  type="checkbox"
                  checked={autoAnalyze}
                  onChange={(e) => setAutoAnalyze(e.target.checked)}
                  className="accent-[#00E5FF]"
                />
                Trigger AI Diagnosis automatically
              </label>

              <div className="flex justify-end gap-2 pt-3">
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
                  {createMutation.isPending ? 'Creating...' : 'Create Incident'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={`Delete Incident #${deleteTarget?.id}?`}
        description="This action permanently removes the incident record. Incidents with active executions cannot be deleted."
        confirmLabel="Delete"
        destructive
        loading={deleteMutation.isPending}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
