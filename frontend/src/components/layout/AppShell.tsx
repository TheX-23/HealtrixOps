import { lazy, Suspense, useEffect, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';
import { AuthGate } from '@/components/auth/AuthGate';
import { CommandPalette } from './CommandPalette';
import { useAppStore } from '@/store/useAppStore';
import { useWebSocket } from '@/hooks/useWebSocket';
const FloatingCopilot = lazy(() =>
  import('@/components/chat/FloatingCopilot').then((module) => ({ default: module.FloatingCopilot }))
);

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const authToken = useAppStore((s) => s.authToken);
  const [cmdOpen, setCmdOpen] = useState(false);
  const backendOnline = useAppStore((s) => s.backendOnline);
  const apiBaseUrl = useAppStore((s) => s.apiBaseUrl);
  const queryClient = useQueryClient();

  useWebSocket();

  useEffect(() => {
    if (!authToken) {
      setCmdOpen(false);
      queryClient.clear();
    }
  }, [authToken, queryClient]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (authToken && (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCmdOpen((o) => !o);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [authToken]);

  return (
    <div className="h-screen h-[100dvh] w-full overflow-hidden flex bg-[#080B14] text-[#F8FAFC] bg-command-grid">
      <Sidebar mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />

      <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
        <Topbar
          onOpenMobileMenu={() => setMobileOpen(true)}
          onOpenCommandPalette={authToken ? () => setCmdOpen(true) : undefined}
        />
        <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} />

        {!backendOnline && (
          <div className="shrink-0 bg-[#F43F5E]/15 border-b border-[#F43F5E]/40 px-4 lg:px-6 py-2 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs text-[#F8FAFC]">
              <AlertTriangle className="w-4 h-4 text-[#F43F5E] shrink-0" />
              <span>
                Backend unreachable at <code className="text-[#22D3EE]">{apiBaseUrl}</code>. Live
                data and remediation actions are unavailable.
              </span>
            </div>
            <button
              onClick={() => queryClient.invalidateQueries()}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium bg-[#F43F5E]/20 hover:bg-[#F43F5E]/30 text-[#F8FAFC] border border-[#F43F5E]/40 cursor-pointer"
            >
              <RefreshCw className="w-3 h-3" />
              Retry Connection
            </button>
          </div>
        )}

        <main className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden p-4 lg:p-6">
          <div className="max-w-[1600px] w-full mx-auto">
            {authToken ? <Outlet /> : <AuthGate />}
          </div>
        </main>
        {authToken && (
          <Suspense fallback={null}>
            <FloatingCopilot />
          </Suspense>
        )}
      </div>
    </div>
  );
}
