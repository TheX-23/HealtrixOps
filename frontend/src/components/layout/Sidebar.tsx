import { NavLink } from 'react-router-dom';
import { motion } from 'framer-motion';
import { useQuery } from '@tanstack/react-query';
import {
  LayoutDashboard,
  AlertOctagon,
  Activity,
  BrainCircuit,
  BookOpen,
  PlayCircle,
  ShieldCheck,
  Ticket,
  BarChart3,
  Settings,
  FlaskConical,
  ListChecks,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Sparkles,
} from 'lucide-react';
import { analyticsApi } from '@/api/analytics';
import { monitoringApi } from '@/api/monitoring';
import { useAppStore } from '@/store/useAppStore';
import { cn } from '@/utils/format';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/incidents', label: 'Incidents', icon: AlertOctagon, badgeKey: 'incidents' as const },
  { to: '/monitoring', label: 'Monitoring', icon: Activity },
  { to: '/ai-diagnosis', label: 'AI Diagnosis', icon: BrainCircuit },
  { to: '/copilot', label: 'AI Copilot', icon: Sparkles },
  { to: '/runbooks', label: 'Runbooks', icon: BookOpen },
  { to: '/executions', label: 'Executions', icon: PlayCircle },
  { to: '/approvals', label: 'Approvals', icon: ShieldCheck, badgeKey: 'approvals' as const },
  { to: '/tickets', label: 'Tickets', icon: Ticket },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/simulator', label: 'Simulator', icon: FlaskConical },
  { to: '/audit', label: 'Audit Logs', icon: ListChecks },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function Sidebar({
  mobileOpen,
  onCloseMobile,
}: {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}) {
  const signedIn = useAppStore((state) => Boolean(state.authToken));
  const collapsed = useAppStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useAppStore((s) => s.toggleSidebar);

  const { data: overview } = useQuery({
    queryKey: ['analytics', 'overview'],
    queryFn: analyticsApi.overview,
    enabled: signedIn,
    refetchInterval: 15000,
    retry: 1,
  });

  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: monitoringApi.health,
    refetchInterval: 15000,
    retry: 1,
  });

  const activeIncidents = overview
    ? Math.max(0, (overview.total_incidents || 0) - (overview.resolved_incidents || 0))
    : 0;
  const pendingApprovals = overview?.pending_approvals || 0;

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={cn(
          'fixed lg:static inset-y-0 left-0 z-50 flex flex-col bg-[#06101E] border-r border-[#1B3045] transition-all duration-200 shrink-0',
          collapsed ? 'w-[74px]' : 'w-64',
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
      >
        {/* Brand */}
        <div className="h-14 shrink-0 px-4 flex items-center justify-between border-b border-slate-800/80">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#00E5FF] via-[#0EA5E9] to-[#8B5CF6] p-[1px] shrink-0 shadow-[0_0_16px_rgba(0,229,255,0.25)]">
              <div className="w-full h-full rounded-[11px] bg-[#06101E] flex items-center justify-center">
                <Activity className="w-5 h-5 text-[#00E5FF]" />
              </div>
            </div>
            {!collapsed && (
              <div className="truncate">
                <div className="text-[13px] font-display font-bold tracking-tight text-[#F8FAFC] whitespace-nowrap">
                  HealtrixOps{' '}
                  <span className="bg-gradient-to-r from-[#F59E0B] to-[#22D3EE] bg-clip-text text-transparent">
                    AI
                  </span>
                </div>
                <div className="text-[10px] text-[#22D3EE] tracking-wide">
                  Detect. Diagnose. Heal.
                </div>
              </div>
            )}
          </div>
          <button
            onClick={toggleSidebar}
            aria-label="Toggle sidebar"
            className="hidden lg:flex w-7 h-7 rounded-lg items-center justify-center text-[#94A3B8] hover:text-[#F1F5F9] hover:bg-[#0A1929] border border-transparent hover:border-[#1B3045] transition-colors cursor-pointer"
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 overflow-y-auto py-4 px-2.5 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const badgeCount =
              item.badgeKey === 'incidents'
                ? activeIncidents
                : item.badgeKey === 'approvals'
                ? pendingApprovals
                : 0;

            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={onCloseMobile}
                className={({ isActive }) =>
                  cn(
                    'relative group flex items-center justify-between px-3 py-2.5 rounded-xl text-xs font-medium transition-colors',
                    isActive
                      ? 'text-[#F8FAFC]'
                      : 'text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-[#111827]/70'
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <motion.div
                        layoutId="activeNavIndicator"
                        transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                        className="absolute inset-0 rounded-xl bg-[#8B5CF6]/15 border border-[#8B5CF6]/40 shadow-[0_0_16px_-4px_rgba(139,92,246,0.35)]"
                      />
                    )}
                    <div className="relative z-10 flex items-center gap-3 min-w-0">
                      <Icon className={cn('w-4 h-4 shrink-0', isActive && 'text-[#22D3EE]')} />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </div>
                    {!collapsed && badgeCount > 0 && (
                      <span
                        className={cn(
                          'relative z-10 px-1.5 py-0.5 text-[10px] font-semibold rounded-md',
                          item.badgeKey === 'approvals'
                            ? 'bg-[#F59E0B]/20 text-[#F59E0B]'
                            : 'bg-[#F43F5E]/20 text-[#F43F5E]'
                        )}
                      >
                        {badgeCount}
                      </span>
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* AI Operations Agent Status Panel */}
        <div className="p-3 border-t border-[#1B3045]">
          <div className="rounded-xl ai-panel-glow p-3">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-[#8B5CF6]/20 border border-[#8B5CF6]/40 flex items-center justify-center text-[#C026D3] shrink-0">
                <Cpu className="w-4 h-4" />
              </div>
              {!collapsed && (
                <div className="min-w-0 flex-1">
                  <div className="text-xs font-semibold text-[#F1F5F9] truncate">
                    AI Ops Agent
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px] text-[#94A3B8] mt-0.5">
                    <span
                      className={cn(
                        'w-1.5 h-1.5 rounded-full',
                        health?.status === 'healthy' ? 'bg-[#00E5A0]' : 'bg-[#F59E0B]'
                      )}
                    />
                    <span className="capitalize">{health?.ai_mode || 'standby'} mode</span>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
