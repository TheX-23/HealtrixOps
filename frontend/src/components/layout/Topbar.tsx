import { useLocation, useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Bell,
  Bot,
  Database,
  LogOut,
  Menu,
  RefreshCw,
  Search,
  Settings,
  Shield,
  Wifi,
  WifiOff,
  MonitorPlay,
  Command,
} from 'lucide-react';
import { monitoringApi } from '@/api/monitoring';
import { useAppStore } from '@/store/useAppStore';
import { cn } from '@/utils/format';

const PAGE_TITLES: Record<string, string> = {
  '/': 'Operations Overview',
  '/incidents': 'Incident Management',
  '/monitoring': 'Live Infrastructure Monitoring',
  '/ai-diagnosis': 'AI Diagnosis Workspace',
  '/runbooks': 'Automated Runbooks',
  '/executions': 'Runbook Executions',
  '/approvals': 'Human-in-the-Loop Approvals',
  '/tickets': 'ITSM Tickets',
  '/analytics': 'Operations Analytics',
  '/audit': 'Audit Logs',
  '/simulator': 'Incident Simulator',
  '/copilot': 'AI Copilot',
  '/settings': 'Command Center Settings',
};

export function Topbar({
  onOpenMobileMenu,
  onOpenCommandPalette,
}: {
  onOpenMobileMenu: () => void;
  onOpenCommandPalette?: () => void;
}) {
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const authToken = useAppStore((s) => s.authToken);
  const authRole = useAppStore((s) => s.authRole);
  const clearAuthSession = useAppStore((s) => s.clearAuthSession);
  const wsStatus = useAppStore((s) => s.wsStatus);
  const backendOnline = useAppStore((s) => s.backendOnline);
  const pollingIntervalMs = useAppStore((s) => s.pollingIntervalMs);
  const globalSearch = useAppStore((s) => s.globalSearch);
  const setGlobalSearch = useAppStore((s) => s.setGlobalSearch);
  const activityFeed = useAppStore((s) => s.activityFeed);
  const demoMode = useAppStore((s) => s.demoMode);
  const toggleDemoMode = useAppStore((s) => s.toggleDemoMode);

  const { data: healthData, isError: healthError } = useQuery({
    queryKey: ['topbar-health'],
    queryFn: monitoringApi.health,
    refetchInterval: pollingIntervalMs,
    retry: 1,
  });

  const { data: aiStatusData, isError: aiError, isPending: aiPending } = useQuery({
    queryKey: ['topbar-ai-status'],
    queryFn: monitoringApi.aiStatus,
    enabled: Boolean(authToken),
    refetchInterval: authToken ? pollingIntervalMs : false,
    retry: false,
  });

  const dbConnected = !healthError && backendOnline && healthData?.database === 'connected';
  const aiReachable = !aiError && Boolean(aiStatusData);
  const aiProviderVerified = Boolean(
    aiStatusData?.api_verified?.groq || aiStatusData?.api_verified?.gemini,
  );
  const aiWorking = aiReachable && (aiProviderVerified || aiStatusData?.rule_based_fallback_enabled);

  const pageTitle =
    location.pathname.startsWith('/incidents/')
      ? 'Incident Details'
      : PAGE_TITLES[location.pathname] || 'HealtrixOps';

  const handleRefresh = () => {
    queryClient.invalidateQueries();
  };

  return (
    <header className="h-14 shrink-0 px-4 lg:px-6 bg-[#0D111C]/85 backdrop-blur-md border-b border-slate-800/80 flex items-center justify-between gap-4 z-30">
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onOpenMobileMenu}
          aria-label="Open menu"
          className="lg:hidden p-2 rounded-lg text-[#94A3B8] hover:text-[#F1F5F9] hover:bg-[#0A1929] border border-[#1B3045] cursor-pointer"
        >
          <Menu className="w-4 h-4" />
        </button>
        <h1 className="text-base sm:text-lg font-semibold text-[#F1F5F9] truncate">
          {pageTitle}
        </h1>
      </div>

      {/* Global Search */}
      <div className="hidden md:flex items-center flex-1 max-w-md">
        <div className="relative w-full">
          <Search className="w-4 h-4 text-[#94A3B8] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={globalSearch}
            onChange={(e) => setGlobalSearch(e.target.value)}
            placeholder="Search incidents, runbooks, tickets..."
            className="w-full pl-9 pr-3 py-1.5 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9] placeholder:text-[#94A3B8]/70 focus:outline-none focus:border-[#00E5FF]/60 transition-colors"
          />
        </div>
      </div>

      {/* Status & Actions */}
      <div className="flex items-center gap-2 sm:gap-3">
        {/* Backend & Database Status */}
        <div
          className={cn(
            'hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border',
            dbConnected
              ? 'bg-[#00E5A0]/10 text-[#00E5A0] border-[#00E5A0]/30'
              : 'bg-[#FF4757]/10 text-[#FF4757] border-[#FF4757]/30'
          )}
          title={
            dbConnected
              ? `Backend (8000) & Database: ${healthData?.database ?? 'connected'}`
              : 'Backend (8000) or Database Unreachable'
          }
        >
          <Database className="w-3 h-3" />
          <span>{dbConnected ? 'DB Connected' : 'DB Offline'}</span>
        </div>

        {authToken && (
          <>
            {/* AI Agent Status */}
            <div
              className={cn(
                'hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border',
                aiPending
                  ? 'bg-[#94A3B8]/10 text-[#94A3B8] border-[#94A3B8]/30'
                  : !aiReachable
                  ? 'bg-[#FF4757]/10 text-[#FF4757] border-[#FF4757]/30'
                  : aiProviderVerified
                  ? 'bg-[#00E5A0]/10 text-[#00E5A0] border-[#00E5A0]/30'
                  : 'bg-[#F59E0B]/10 text-[#F59E0B] border-[#F59E0B]/30'
              )}
              title={
                aiPending
                  ? 'Checking AI agent status'
                  : !aiReachable
                  ? 'AI Agent (8001) Unreachable'
                  : `AI Agent (8001) Active — Primary: ${aiStatusData?.primary_provider} (verified: ${Boolean(aiStatusData?.api_verified?.groq)}), Fallback: ${aiStatusData?.fallback_provider} (verified: ${Boolean(aiStatusData?.api_verified?.gemini)})`
              }
            >
              <Bot className="w-3 h-3" />
              <span>
                {aiPending ? 'Checking AI' : !aiReachable ? 'AI Offline' : aiWorking ? 'AI Connected' : 'AI Degraded'}
              </span>
            </div>

            {/* WebSocket Status */}
            <div
              className={cn(
                'flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border',
                wsStatus === 'connected'
                  ? 'bg-[#00E5FF]/10 text-[#00E5FF] border-[#00E5FF]/30'
                  : wsStatus === 'connecting' || wsStatus === 'reconnecting'
                  ? 'bg-[#F59E0B]/10 text-[#F59E0B] border-[#F59E0B]/30'
                  : 'bg-[#FF4757]/10 text-[#FF4757] border-[#FF4757]/30'
              )}
              title={`WebSocket: ${wsStatus}`}
            >
              {wsStatus === 'connected' ? (
                <Wifi className="w-3 h-3" />
              ) : (
                <WifiOff className="w-3 h-3" />
              )}
              <span className="hidden sm:inline capitalize">{wsStatus}</span>
            </div>
          </>
        )}

        {/* Notifications */}
        <button
          onClick={() => navigate('/')}
          title="Recent WebSocket activity"
          className="relative p-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-[#94A3B8] hover:text-[#F1F5F9] hover:border-[#00E5FF]/40 transition-colors cursor-pointer"
        >
          <Bell className="w-4 h-4" />
          {activityFeed.length > 0 && (
            <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#00E5FF] text-[#030B17] text-[9px] font-bold flex items-center justify-center">
              {Math.min(9, activityFeed.length)}
            </span>
          )}
        </button>

        {/* Command Palette */}
        {onOpenCommandPalette && (
          <button
            onClick={onOpenCommandPalette}
            title="Command Palette (Ctrl+K)"
            className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-[#111827] border border-slate-700/70 text-[11px] text-[#94A3B8] hover:text-[#F8FAFC] hover:border-[#8B5CF6]/50 transition-colors cursor-pointer"
          >
            <Command className="w-3 h-3" />
            <span>K</span>
          </button>
        )}

        {/* Demo Mode */}
        <button
          onClick={toggleDemoMode}
          title="Toggle Hackathon Demo Mode"
          className={cn(
            'hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-[11px] font-medium border transition-colors cursor-pointer',
            demoMode
              ? 'bg-[#8B5CF6]/20 text-[#8B5CF6] border-[#8B5CF6]/50'
              : 'bg-[#111827] text-[#94A3B8] border-slate-700/70 hover:text-[#F8FAFC]'
          )}
        >
          <MonitorPlay className="w-3.5 h-3.5" />
          <span>Demo</span>
        </button>

        {/* Refresh */}
        <button
          onClick={handleRefresh}
          title="Refresh all data"
          className="p-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-[#94A3B8] hover:text-[#00E5FF] hover:border-[#00E5FF]/40 transition-colors cursor-pointer"
        >
          <RefreshCw className="w-4 h-4" />
        </button>

        {/* Settings */}
        <button
          onClick={() => navigate('/settings')}
          title="Preferences"
          className="p-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-[#94A3B8] hover:text-[#F1F5F9] hover:border-[#00E5FF]/40 transition-colors cursor-pointer"
        >
          <Settings className="w-4 h-4" />
        </button>

        {authToken && (
          <>
            <div
              className="hidden md:flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-[#0A1929] border border-[#1B3045] text-[#F1F5F9]"
              title={`Signed in role: ${authRole}`}
            >
              <Shield className="w-3 h-3 text-[#00E5FF]" />
              <span className="capitalize">{authRole}</span>
            </div>
            <button
              onClick={() => {
                clearAuthSession();
                queryClient.clear();
              }}
              title="Sign out"
              aria-label="Sign out"
              className="p-2 rounded-xl bg-[#0A1929] border border-[#1B3045] text-[#94A3B8] hover:text-[#FF4757] hover:border-[#FF4757]/40 transition-colors cursor-pointer"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </>
        )}
      </div>
    </header>
  );
}
