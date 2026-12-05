import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { ActivityFeedItem, SystemMetrics } from '@/types/api';

export type WsConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'reconnecting';

interface MetricSample extends SystemMetrics {
  capturedAt: string;
}

interface AppState {
  // Preferences (persisted)
  apiBaseUrl: string;
  wsUrl: string;
  pollingIntervalMs: number;
  notificationsEnabled: boolean;
  reducedMotion: boolean;
  sidebarCollapsed: boolean;
  demoMode: boolean;

  // Live runtime state (non-persisted)
  authToken: string | null;
  authActor: string | null;
  authRole: string | null;
  authError: string | null;
  wsStatus: WsConnectionStatus;
  backendOnline: boolean;
  globalSearch: string;
  activityFeed: ActivityFeedItem[];
  metricHistory: MetricSample[];

  // Actions
  setAuthSession: (token: string, actor: string, role: string) => void;
  clearAuthSession: (reason?: string) => void;
  setApiBaseUrl: (url: string) => void;
  setWsUrl: (url: string) => void;
  setPollingIntervalMs: (ms: number) => void;
  setNotificationsEnabled: (enabled: boolean) => void;
  setReducedMotion: (reduced: boolean) => void;
  toggleSidebar: () => void;
  setSidebarCollapsed: (collapsed: boolean) => void;
  toggleDemoMode: () => void;
  setWsStatus: (status: WsConnectionStatus) => void;
  setBackendOnline: (online: boolean) => void;
  setGlobalSearch: (q: string) => void;
  pushActivity: (item: ActivityFeedItem) => void;
  clearActivity: () => void;
  pushMetricSample: (sample: SystemMetrics) => void;
}

const defaultApiUrl = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
const defaultWsUrl = import.meta.env.VITE_WS_URL || deriveWsUrl(defaultApiUrl);

function deriveWsUrl(apiUrl: string): string {
  return apiUrl.replace(/^http/, 'ws').replace(/\/+$/, '') + '/ws/incidents';
}

function sanitizePersistedApiUrl(url: unknown): string {
  if (typeof url !== 'string' || !url.trim() || url.includes('/api/ai/status')) {
    return defaultApiUrl;
  }
  return /^https?:\/\/(localhost|127\.0\.0\.1):8001\/?$/i.test(url)
    ? defaultApiUrl
    : url;
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      apiBaseUrl: defaultApiUrl,
      wsUrl: defaultWsUrl,
      pollingIntervalMs: 2000,
      notificationsEnabled: true,
      reducedMotion: false,
      sidebarCollapsed: false,
      demoMode: false,

      authToken: null,
      authActor: null,
      authRole: null,
      authError: null,
      wsStatus: 'disconnected',
      backendOnline: true,
      globalSearch: '',
      activityFeed: [],
      metricHistory: [],

      setAuthSession: (authToken, authActor, authRole) =>
        set({ authToken, authActor, authRole, authError: null }),
      clearAuthSession: (reason) =>
        set({
          authToken: null,
          authActor: null,
          authRole: null,
          authError: reason ?? null,
          wsStatus: 'disconnected',
          activityFeed: [],
          metricHistory: [],
          globalSearch: '',
        }),
      setApiBaseUrl: (apiBaseUrl) => set({ apiBaseUrl }),
      setWsUrl: (wsUrl) => set({ wsUrl }),
      setPollingIntervalMs: (pollingIntervalMs) => set({ pollingIntervalMs }),
      setNotificationsEnabled: (notificationsEnabled) => set({ notificationsEnabled }),
      setReducedMotion: (reducedMotion) => set({ reducedMotion }),
      toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
      setSidebarCollapsed: (sidebarCollapsed) => set({ sidebarCollapsed }),
      toggleDemoMode: () => set((s) => ({ demoMode: !s.demoMode, sidebarCollapsed: !s.demoMode })),
      setWsStatus: (wsStatus) => set({ wsStatus }),
      setBackendOnline: (backendOnline) => set({ backendOnline }),
      setGlobalSearch: (globalSearch) => set({ globalSearch }),
      pushActivity: (item) =>
        set((s) => ({
          activityFeed: [item, ...s.activityFeed].slice(0, 50),
        })),
      clearActivity: () => set({ activityFeed: [] }),
      pushMetricSample: (sample) =>
        set((s) => sample.collected_at && s.metricHistory.at(-1)?.collected_at === sample.collected_at ? s : ({
          metricHistory: [
            ...s.metricHistory,
            { ...sample, capturedAt: new Date().toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' }) },
          ].slice(-30),
        })),
    }),
    {
      name: 'healtrixops-preferences',
      partialize: (state) => ({
        apiBaseUrl: state.apiBaseUrl,
        wsUrl: state.wsUrl,
        pollingIntervalMs: state.pollingIntervalMs,
        notificationsEnabled: state.notificationsEnabled,
        reducedMotion: state.reducedMotion,
        sidebarCollapsed: state.sidebarCollapsed,
      }),
      merge: (persistedState, currentState) => {
        const persisted = (persistedState as Partial<AppState> | undefined) ?? {};
        const apiBaseUrl = sanitizePersistedApiUrl(persisted.apiBaseUrl);
        const wsUrl = persisted.wsUrl;
        return {
          ...currentState,
          ...persisted,
          apiBaseUrl,
          wsUrl: wsUrl && !/^ws:\/\/(localhost|127\.0\.0\.1):8001\/ws\/incidents\/?$/i.test(wsUrl)
            ? wsUrl
            : import.meta.env.VITE_WS_URL || deriveWsUrl(apiBaseUrl),
        };
      },
    }
  )
);
