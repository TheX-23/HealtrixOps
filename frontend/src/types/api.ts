export interface ApiEnvelope<T> {
  success: boolean;
  message: string;
  data: T;
}

export type SeverityLevel = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
export type IncidentStatus =
  | 'DETECTED'
  | 'ANALYZING'
  | 'PENDING_APPROVAL'
  | 'APPROVED'
  | 'EXECUTING'
  | 'RESOLVED'
  | 'FAILED'
  | 'ESCALATED'
  | string;

export interface HealthData {
  status: string;
  database: string;
  ai_mode?: 'mock' | 'external' | string;
  execution_mode?: 'mock' | 'external' | string;
}

export interface Incident {
  id: number;
  title: string;
  description: string;
  source: string;
  monitored_target?: string | null;
  severity: SeverityLevel;
  original_severity?: SeverityLevel | null;
  ai_severity?: SeverityLevel | null;
  effective_severity?: SeverityLevel | null;
  is_seeded?: number;
  occurrence_count?: number;
  evidence_json?: string | null;
  status: IncidentStatus;
  category?: string | null;
  logs?: string | null;
  metrics?: Record<string, unknown> | null;
  root_cause?: string | null;
  recommended_action?: string | null;
  recommended_runbook_id?: string | null;
  recommended_runbook_version?: string | null;
  analysis_status?: string | null;
  analysis_confidence?: string | null;
  analysis_provider?: string | null;
  analysis_model?: string | null;
  analysis_fallback_used?: boolean | null;
  risk_level?: string | null;
  requires_approval?: boolean;
  created_at: string;
  updated_at?: string;
  resolved_at?: string | null;
}

export interface IncidentCreatePayload {
  title: string;
  description: string;
  source: string;
  severity: SeverityLevel;
  logs?: string;
  metrics?: Record<string, unknown>;
  auto_analyze?: boolean;
}

export interface IncidentUpdatePayload {
  title?: string;
  description?: string;
  severity?: SeverityLevel;
  status?: IncidentStatus;
  category?: string;
}

export interface AuditLog {
  id: number;
  incident_id?: number | null;
  action: string;
  actor?: string | null;
  details?: string | Record<string, unknown> | null;
  timestamp: string;
}

export interface SystemMetrics {
  cpu_percent: number | null;
  memory_percent: number | null;
  disk_percent: number | null;
  uptime_seconds: number | null;
  timestamp?: string;
  [key: string]: unknown;
}

export interface MonitoringEventPayload {
  title?: string;
  description?: string;
  source: string;
  event_type: string;
  metric_name?: string;
  observed_value?: number;
  threshold?: number;
  severity: SeverityLevel;
  logs?: string;
  metrics?: Record<string, unknown>;
  timestamp?: string;
}

export interface MonitoringStatus {
  monitoring_enabled: boolean;
  running: boolean;
  sampling_interval_seconds: number;
  consecutive_violations_required: number;
  last_collection_at?: string | null;
  last_collection_error?: string | null;
  total_collections: number;
  total_incidents_created: number;
  total_deduplicated: number;
  thresholds: Record<string, number>;
}

export interface Runbook {
  id: string;
  name: string;
  description: string;
  category?: string;
  risk_level: string;
  requires_approval: boolean;
  steps?: Array<string | { step?: string; command?: string; description?: string }>;
  [key: string]: unknown;
}

export interface RunbookExecutePayload {
  incident_id: number;
  runbook_id: string;
  requested_by: string;
}

export interface Execution {
  id: number;
  incident_id: number;
  runbook_id?: string | null;
  runbook_version?: string | null;
  runbook_name?: string;
  command?: string;
  target_id?: string | null;
  execution_mode?: string;
  execution_status?: string;
  verification_status?: string;
  status: string;
  requested_by?: string;
  output?: string | null;
  error_reason?: string | null;
  duration_ms?: number | null;
  is_seeded?: number;
  error?: string | null;
  steps_completed?: unknown[];
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface Approval {
  id: number;
  incident_id: number;
  execution_id?: number | null;
  requested_action?: string;
  runbook_id?: string | null;
  runbook_version?: string | null;
  target_id?: string | null;
  approval_status?: string;
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'EXPIRED' | 'INVALIDATED' | string;
  risk_level?: string;
  requested_by?: string;
  approved_by?: string | null;
  decision_comment?: string | null;
  is_seeded?: number;
  actor?: string | null;
  comment?: string | null;
  created_at: string;
  approved_at?: string | null;
  expires_at?: string | null;
  decided_at?: string | null;
}

export interface ApprovalDecisionPayload {
  actor: string;
  comment: string;
}

export interface Ticket {
  id: number;
  incident_id: number;
  title: string;
  description: string;
  status: string;
  priority?: string;
  assignee?: string | null;
  created_at: string;
  updated_at?: string;
}

export interface TicketCreatePayload {
  incident_id: number;
  title: string;
  description: string;
  status?: string;
}

export interface TicketUpdatePayload {
  title?: string;
  description?: string;
  status?: string;
}

export interface AnalyticsOverview {
  total_incidents: number;
  critical_incidents: number;
  high_incidents: number;
  medium_incidents: number;
  low_incidents: number;
  resolved_incidents: number;
  pending_approvals: number;
  [key: string]: number | string | undefined;
}

export interface AnalyticsTrendPoint {
  date: string;
  total: number;
  critical: number;
  high: number;
  medium: number;
  low: number;
}

export type WsEventType =
  | 'incident_created'
  | 'incident_severity_changed'
  | 'ai_analysis_completed'
  | 'approval_requested'
  | 'approval_granted'
  | 'approval_rejected'
  | 'execution_started'
  | 'execution_completed'
  | 'execution_failed'
  | 'incident_resolved';

export interface WsMessage {
  event: WsEventType | string;
  data: Record<string, unknown>;
}

export interface ActivityFeedItem {
  id: string;
  event: string;
  data: Record<string, unknown>;
  timestamp: string;
}
