import { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';
import { AuthGate } from '@/components/auth/AuthGate';
import { useAppStore } from '@/store/useAppStore';
import { useWebSocket } from '@/hooks/useWebSocket';
import { FloatingCopilot } from '@/components/chat/FloatingCopilot';

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const authToken = useAppStore((s) => s.authToken);
  const backendOnline = useAppStore((s) => s.backendOnline);
  const apiBaseUrl = useAppStore((s) => s.apiBaseUrl);
  const queryClient = useQueryClient();

  useWebSocket();

  return (
    <div className="min-h-screen flex bg-[#030B17] text-[#F1F5F9]">
      <Sidebar mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />

      <div className="flex-1 flex flex-col min-w-0">
        <Topbar onOpenMobileMenu={() => setMobileOpen(true)} />

        {!backendOnline && (
          <div className="bg-[#FF4757]/15 border-b border-[#FF4757]/40 px-4 lg:px-6 py-2.5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs text-[#F1F5F9]">
              <AlertTriangle className="w-4 h-4 text-[#FF4757] shrink-0" />
              <span>
                Backend unreachable at <code className="text-[#00E5FF]">{apiBaseUrl}</code>. Live
                data and remediation actions are unavailable.
              </span>
            </div>
            <button
              onClick={() => queryClient.invalidateQueries()}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium bg-[#FF4757]/20 hover:bg-[#FF4757]/30 text-[#F1F5F9] border border-[#FF4757]/40 cursor-pointer"
            >
              <RefreshCw className="w-3 h-3" />
              Retry Connection
            </button>
          </div>
        )}

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          {authToken ? <Outlet /> : <AuthGate />}
        </main>
        <FloatingCopilot />
      </div>
    </div>
  );
}
