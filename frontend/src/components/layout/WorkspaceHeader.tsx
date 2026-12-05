import type { CSSProperties } from 'react';
import { useLocation } from 'react-router-dom';
import { Activity, AlertOctagon, BarChart3, BookOpen, BrainCircuit, FlaskConical, ListChecks, PlayCircle, Settings, ShieldCheck, Sparkles, Ticket } from 'lucide-react';

const sections = {
  monitoring: { title: 'Infrastructure Monitoring', description: 'Inspect live resource usage and configured service probes.', icon: Activity, tone: '#22D3EE' },
  incidents: { title: 'Incident Response', description: 'Triage incidents and inspect their recovery history.', icon: AlertOctagon, tone: '#F87171' },
  'incident-detail': { title: 'Incident Record', description: 'Review detection, diagnosis, recovery, and audit evidence.', icon: AlertOctagon, tone: '#F87171' },
  'ai-diagnosis': { title: 'AI Investigation', description: 'Follow the recorded lifecycle and inspect supporting evidence.', icon: BrainCircuit, tone: '#F59E0B' },
  copilot: { title: 'AI Copilot', description: 'Open a conversation about infrastructure and incidents.', icon: Sparkles, tone: '#22D3EE' },
  runbooks: { title: 'Runbook Library', description: 'Review automation steps, prerequisites, and approval requirements.', icon: BookOpen, tone: '#F59E0B' },
  executions: { title: 'Execution Records', description: 'Inspect runbook outcomes and recorded execution output.', icon: PlayCircle, tone: '#10B981' },
  approvals: { title: 'Security & Approvals', description: 'Review pending recovery actions and recorded decisions.', icon: ShieldCheck, tone: '#F59E0B' },
  simulator: { title: 'Incident Simulator', description: 'Submit controlled test alerts and follow the resulting incident.', icon: FlaskConical, tone: '#F59E0B' },
  tickets: { title: 'Service Desk', description: 'Track operational tickets and their linked incidents.', icon: Ticket, tone: '#22D3EE' },
  analytics: { title: 'Operations Analytics', description: 'Review incident, execution, and approval trends.', icon: BarChart3, tone: '#10B981' },
  audit: { title: 'Audit Logs', description: 'Inspect recorded security and recovery events by incident.', icon: ListChecks, tone: '#22D3EE' },
  settings: { title: 'Settings', description: 'Manage connection endpoints and workspace preferences.', icon: Settings, tone: '#94A3B8' },
};

export function WorkspaceHeader() {
  const { pathname } = useLocation();
  const key = pathname.startsWith('/incidents/') ? 'incident-detail' : pathname.split('/')[1];
  const section = sections[key as keyof typeof sections];
  if (!section) return null;
  const Icon = section.icon;
  return (
    <div className="workspace-heading" style={{ '--workspace-accent': section.tone } as CSSProperties}>
      <div className="workspace-heading-icon"><Icon aria-hidden="true" size={23} /></div>
      <div><h2>{section.title}</h2><p>{section.description}</p></div>
    </div>
  );
}
