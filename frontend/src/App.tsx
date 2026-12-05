import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'sonner';
import { ErrorBoundary } from '@/components/common/StateViews';
import { AppShell } from '@/components/layout/AppShell';
import { Overview } from '@/pages/Overview';
import { Incidents } from '@/pages/Incidents';
import { IncidentDetails } from '@/pages/IncidentDetails';
import { Monitoring } from '@/pages/Monitoring';
import { AIDiagnosis } from '@/pages/AIDiagnosis';
import { AICopilot } from '@/pages/AICopilot';
import { Runbooks } from '@/pages/Runbooks';
import { Executions } from '@/pages/Executions';
import { Approvals } from '@/pages/Approvals';
import { Tickets } from '@/pages/Tickets';
import { Analytics } from '@/pages/Analytics';
import { AuditLogs } from '@/pages/AuditLogs';
import { IncidentSimulator } from '@/components/dashboard/IncidentSimulator';
import { Settings } from '@/pages/Settings';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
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
