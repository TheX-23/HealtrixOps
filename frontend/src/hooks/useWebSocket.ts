import { useEffect, useRef } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { useAppStore } from '@/store/useAppStore';
import type { WsMessage } from '@/types/api';

const EVENT_LABELS: Record<string, string> = {
  incident_created: 'New incident detected',
  incident_severity_changed: 'Incident severity updated',
  ai_analysis_completed: 'AI diagnosis completed',
  approval_requested: 'Human approval requested',
  approval_granted: 'Approval granted',
  approval_rejected: 'Approval rejected',
  execution_started: 'Runbook execution started',
  execution_completed: 'Runbook execution completed',
  execution_failed: 'Runbook execution failed',
  incident_resolved: 'Incident resolved',
};

function isAllowedWsUrl(rawUrl: string): boolean {
  try {
    const parsed = new URL(rawUrl);
    if (parsed.searchParams.has('token') || parsed.searchParams.has('api_key')) {
      return false;
    }
    const isLocal = parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1';
    if (!isLocal && parsed.protocol !== 'wss:') {
      return false;
    }
    return parsed.protocol === 'ws:' || parsed.protocol === 'wss:';
  } catch {
    return false;
  }
}

export function useWebSocket() {
  const queryClient = useQueryClient();
  const wsUrl = useAppStore((s) => s.wsUrl);
  const authToken = useAppStore((s) => s.authToken);
  const notificationsEnabled = useAppStore((s) => s.notificationsEnabled);
  const setWsStatus = useAppStore((s) => s.setWsStatus);
  const pushActivity = useAppStore((s) => s.pushActivity);
  const clearAuthSession = useAppStore((s) => s.clearAuthSession);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const attemptRef = useRef(0);
  const unmountedRef = useRef(false);
  const authenticatedRef = useRef(false);
  const authRejectedRef = useRef(false);

  useEffect(() => {
    unmountedRef.current = false;
    authenticatedRef.current = false;
    authRejectedRef.current = false;
    attemptRef.current = 0;

    if (!authToken || !isAllowedWsUrl(wsUrl)) {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      setWsStatus('disconnected');
      return;
    }

    const connect = () => {
      if (unmountedRef.current || authRejectedRef.current) return;
      const currentToken = useAppStore.getState().authToken;
      if (!currentToken) {
        setWsStatus('disconnected');
        return;
      }

      if (
        wsRef.current &&
        (wsRef.current.readyState === WebSocket.OPEN ||
          wsRef.current.readyState === WebSocket.CONNECTING)
      ) {
        return;
      }

      authenticatedRef.current = false;
      setWsStatus(attemptRef.current > 0 ? 'reconnecting' : 'connecting');

      try {
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
          if (unmountedRef.current) {
            ws.close();
            return;
          }
          // Authenticate immediately via first-message handshake (never in URL)
          ws.send(JSON.stringify({ type: 'auth', token: currentToken }));
        };

        ws.onmessage = (evt) => {
          try {
            const parsed = JSON.parse(evt.data) as WsMessage;
            if (!parsed || typeof parsed.event !== 'string') return;

            if (!authenticatedRef.current) {
              if (parsed.event === 'auth_ok') {
                authenticatedRef.current = true;
                attemptRef.current = 0;
                setWsStatus('connected');
                queryClient.invalidateQueries({ queryKey: ['approvals'] });
              } else if (parsed.event === 'auth_error') {
                authRejectedRef.current = true;
                ws.close(1008);
                clearAuthSession('WebSocket authentication rejected. Please sign in again.');
              }
              return;
            }

            const eventName = parsed.event;
            const data = parsed.data && typeof parsed.data === 'object' ? parsed.data : {};

            pushActivity({
              id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
              event: eventName,
              data,
              timestamp: new Date().toISOString(),
            });

            queryClient.invalidateQueries({ queryKey: ['incidents'] });
            queryClient.invalidateQueries({ queryKey: ['analytics'] });
            if (eventName.includes('approval') || eventName.includes('execution') || eventName.includes('verification') || eventName === 'incident_resolved') {
              queryClient.invalidateQueries({ queryKey: ['approvals'] });
            }
            if (eventName.includes('execution')) {
              queryClient.invalidateQueries({ queryKey: ['executions'] });
            }
            if (data.incident_id) {
              queryClient.invalidateQueries({ queryKey: ['incident', String(data.incident_id)] });
              queryClient.invalidateQueries({ queryKey: ['incident-audit', String(data.incident_id)] });
            }

            if (notificationsEnabled) {
              const title = EVENT_LABELS[eventName] || eventName;
              const desc = data.incident_id ? `Incident #${data.incident_id}` : undefined;
              if (eventName === 'execution_failed' || eventName === 'approval_rejected') {
                toast.error(title, { description: desc });
              } else if (eventName === 'approval_requested' || eventName === 'incident_created') {
                toast.warning(title, { description: desc });
              } else {
                toast.success(title, { description: desc });
              }
            }
          } catch {
            // Gracefully ignore malformed WebSocket frames
          }
        };

        ws.onerror = () => {
          // onclose handles backoff or stop
        };

        ws.onclose = (evt) => {
          wsRef.current = null;
          authenticatedRef.current = false;
          setWsStatus('disconnected');

          if (
            unmountedRef.current ||
            authRejectedRef.current ||
            evt.code === 1008 ||
            !useAppStore.getState().authToken
          ) {
            return;
          }

          const delay = Math.min(30000, 1000 * Math.pow(2, attemptRef.current));
          attemptRef.current += 1;
          reconnectTimerRef.current = window.setTimeout(connect, delay);
        };
      } catch {
        setWsStatus('disconnected');
        if (authRejectedRef.current || !useAppStore.getState().authToken) {
          return;
        }
        const delay = Math.min(30000, 1000 * Math.pow(2, attemptRef.current));
        attemptRef.current += 1;
        reconnectTimerRef.current = window.setTimeout(connect, delay);
      }
    };

    connect();

    return () => {
      unmountedRef.current = true;
      authenticatedRef.current = false;
      if (reconnectTimerRef.current !== null) {
        clearTimeout(reconnectTimerRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [wsUrl, authToken, notificationsEnabled, queryClient, setWsStatus, pushActivity, clearAuthSession]);
}
