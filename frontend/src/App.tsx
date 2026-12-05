import { lazy, Suspense } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'sonner';
import { ApiError } from '@/api/client';
import { ErrorBoundary, LoadingSkeleton } from '@/components/common/StateViews';
import { AppShell } from '@/components/layout/AppShell';
const Overview = lazy(() => import('@/pages/Overview').then((m) => ({ default: m.Overview })));
const Incidents = lazy(() => import('@/pages/Incidents').then((m) => ({ default: m.Incidents })));
const IncidentDetails = lazy(() =>
  import('@/pages/IncidentDetails').then((m) => ({ default: m.IncidentDetails }))
);
const Monitoring = lazy(() => import('@/pages/Monitoring').then((m) => ({ default: m.Monitoring })));
const AIDiagnosis = lazy(() =>
  import('@/pages/AIDiagnosis').then((m) => ({ default: m.AIDiagnosis }))
);
const AICopilot = lazy(() => import('@/pages/AICopilot').then((m) => ({ default: m.AICopilot })));
const Runbooks = lazy(() => import('@/pages/Runbooks').then((m) => ({ default: m.Runbooks })));
const Executions = lazy(() => import('@/pages/Executions').then((m) => ({ default: m.Executions })));
const Approvals = lazy(() => import('@/pages/Approvals').then((m) => ({ default: m.Approvals })));
const Tickets = lazy(() => import('@/pages/Tickets').then((m) => ({ default: m.Tickets })));
const Analytics = lazy(() => import('@/pages/Analytics').then((m) => ({ default: m.Analytics })));
const AuditLogs = lazy(() => import('@/pages/AuditLogs').then((m) => ({ default: m.AuditLogs })));
const IncidentSimulator = lazy(() => import('@/components/dashboard/IncidentSimulator').then((m) => ({ default: m.IncidentSimulator })));
const Settings = lazy(() => import('@/pages/Settings').then((m) => ({ default: m.Settings })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5000,
      retry: (failureCount, error) => {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
          return false;
        }
        return failureCount < 1;
      },
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Suspense fallback={<LoadingSkeleton rows={6} />}>
            <Routes>
              <Route element={<AppShell />}>
                <Route path="/" element={<Overview />} />
                <Route path="/incidents" element={<Incidents />} />
                <Route path="/incidents/:id" element={<IncidentDetails />} />
                <Route path="/monitoring" element={<Monitoring />} />
                <Route path="/ai-diagnosis" element={<AIDiagnosis />} />
                <Route path="/copilot" element={<AICopilot />} />
                <Route path="/runbooks" element={<Runbooks />} />
                <Route path="/executions" element={<Executions />} />
                <Route path="/approvals" element={<Approvals />} />
                <Route path="/tickets" element={<Tickets />} />
                <Route path="/analytics" element={<Analytics />} />
                <Route path="/audit" element={<AuditLogs />} />
                <Route path="/simulator" element={<IncidentSimulator />} />
                <Route path="/settings" element={<Settings />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
        <Toaster
          theme="dark"
          position="bottom-right"
          toastOptions={{
            style: {
              background: '#0A1929',
              border: '1px solid #1B3045',
              color: '#F1F5F9',
            },
          }}
        />
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;
