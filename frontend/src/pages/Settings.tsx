import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, RefreshCw, Server, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { monitoringApi } from '@/api/monitoring';
import { useAppStore } from '@/store/useAppStore';

export function Settings() {
  const apiBaseUrl = useAppStore((s) => s.apiBaseUrl);
  const wsUrl = useAppStore((s) => s.wsUrl);
  const pollingIntervalMs = useAppStore((s) => s.pollingIntervalMs);
  const notificationsEnabled = useAppStore((s) => s.notificationsEnabled);
  const reducedMotion = useAppStore((s) => s.reducedMotion);
  const sidebarCollapsed = useAppStore((s) => s.sidebarCollapsed);

  const setApiBaseUrl = useAppStore((s) => s.setApiBaseUrl);
  const setWsUrl = useAppStore((s) => s.setWsUrl);
  const setPollingIntervalMs = useAppStore((s) => s.setPollingIntervalMs);
  const setNotificationsEnabled = useAppStore((s) => s.setNotificationsEnabled);
  const setReducedMotion = useAppStore((s) => s.setReducedMotion);
  const setSidebarCollapsed = useAppStore((s) => s.setSidebarCollapsed);

  const [apiInput, setApiInput] = useState(apiBaseUrl);
  const [wsInput, setWsInput] = useState(wsUrl);

  const { data: health, isFetching, refetch } = useQuery({
    queryKey: ['health'],
    queryFn: monitoringApi.health,
    retry: 1,
  });

  const handleSaveEndpoints = (e: React.FormEvent) => {
    e.preventDefault();
    setApiBaseUrl(apiInput.trim());
    setWsUrl(wsInput.trim());
    toast.success('Endpoint settings saved');
    setTimeout(() => refetch(), 150);
  };

  return (
    <div className="max-w-3xl space-y-6">
      {/* Connection Status */}
      <div className="glass-card rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Server className="w-5 h-5 text-[#00E5FF]" />
          <div>
            <div className="text-sm font-semibold text-[#F1F5F9]">Backend Connection</div>
            <div className="text-xs text-[#94A3B8]">
              AI Mode: <span className="text-[#F1F5F9]">{health?.ai_mode || '—'}</span> · Execution Mode:{' '}
              <span className="text-[#F1F5F9]">{health?.execution_mode || '—'}</span>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {health?.status === 'healthy' ? (
            <span className="inline-flex items-center gap-1.5 text-xs text-[#00E5A0] font-medium">
              <CheckCircle2 className="w-4 h-4" /> Connected
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-xs text-[#FF4757] font-medium">
              <XCircle className="w-4 h-4" /> Disconnected
            </span>
          )}
          <button
            onClick={() => refetch()}
            disabled={isFetching}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#06101E] border border-[#1B3045] text-xs text-[#F1F5F9] cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? 'animate-spin' : ''}`} />
            Test
          </button>
        </div>
      </div>

      {/* API & WebSocket URLs */}
      <form onSubmit={handleSaveEndpoints} className="glass-card rounded-2xl p-5 space-y-4 text-xs">
        <h2 className="text-sm font-semibold text-[#F1F5F9]">API & WebSocket Endpoints</h2>
        <div>
          <label className="block text-[#94A3B8] mb-1">Backend API Base URL</label>
          <input
            value={apiInput}
            onChange={(e) => setApiInput(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9] font-mono"
          />
        </div>
        <div>
          <label className="block text-[#94A3B8] mb-1">WebSocket URL</label>
          <input
            value={wsInput}
            onChange={(e) => setWsInput(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9] font-mono"
          />
        </div>
        <button
          type="submit"
          className="px-4 py-2 rounded-xl bg-[#00E5FF] text-[#030B17] font-semibold cursor-pointer"
        >
          Save Endpoints
        </button>
      </form>

      {/* UI Preferences */}
      <div className="glass-card rounded-2xl p-5 space-y-4 text-xs">
        <h2 className="text-sm font-semibold text-[#F1F5F9]">UI Preferences</h2>
        <div className="flex items-center justify-between">
          <span className="text-[#94A3B8]">Metrics Polling Interval</span>
          <select
            value={pollingIntervalMs}
            onChange={(e) => setPollingIntervalMs(Number(e.target.value))}
            className="px-3 py-1.5 rounded-xl bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]"
          >
            <option value={2000}>2 seconds</option>
            <option value={5000}>5 seconds</option>
            <option value={10000}>10 seconds</option>
            <option value={30000}>30 seconds</option>
          </select>
        </div>

        <label className="flex items-center justify-between cursor-pointer">
          <span className="text-[#94A3B8]">Toast Notifications for WebSocket Events</span>
          <input
            type="checkbox"
            checked={notificationsEnabled}
            onChange={(e) => setNotificationsEnabled(e.target.checked)}
            className="accent-[#00E5FF]"
          />
        </label>

        <label className="flex items-center justify-between cursor-pointer">
          <span className="text-[#94A3B8]">Reduced Motion</span>
          <input
            type="checkbox"
            checked={reducedMotion}
            onChange={(e) => setReducedMotion(e.target.checked)}
            className="accent-[#00E5FF]"
          />
        </label>

        <label className="flex items-center justify-between cursor-pointer">
          <span className="text-[#94A3B8]">Collapse Sidebar by Default</span>
          <input
            type="checkbox"
            checked={sidebarCollapsed}
            onChange={(e) => setSidebarCollapsed(e.target.checked)}
            className="accent-[#00E5FF]"
          />
        </label>
      </div>
    </div>
  );
}
