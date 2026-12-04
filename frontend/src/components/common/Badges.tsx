import { cn } from '@/utils/format';

const SEVERITY_STYLES: Record<string, string> = {
  CRITICAL: 'bg-[#FF4757]/15 text-[#FF4757] border-[#FF4757]/40',
  HIGH: 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40',
  MEDIUM: 'bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/40',
  LOW: 'bg-[#00E5A0]/15 text-[#00E5A0] border-[#00E5A0]/40',
};

const STATUS_STYLES: Record<string, string> = {
  DETECTED: 'bg-[#FF4757]/15 text-[#FF4757] border-[#FF4757]/35',
  ANALYZING: 'bg-[#8B5CF6]/15 text-[#A78BFA] border-[#8B5CF6]/40',
  PENDING_APPROVAL: 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40',
  AWAITING_APPROVAL: 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40',
  AWAITING_VERIFICATION: 'bg-[#8B5CF6]/15 text-[#A78BFA] border-[#8B5CF6]/40',
  VERIFIED_RECOVERY: 'bg-[#00E5A0]/15 text-[#00E5A0] border-[#00E5A0]/40',
  SIMULATION_ONLY: 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40',
  DIAGNOSTIC_ONLY: 'bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/40',
  UNAVAILABLE: 'bg-slate-700/30 text-slate-300 border-slate-600',
  INVALIDATED: 'bg-[#FF4757]/15 text-[#FF4757] border-[#FF4757]/40',
  EXPIRED: 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40',
  PENDING: 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40',
  APPROVED: 'bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/40',
  EXECUTING: 'bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/40',
  RUNNING: 'bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/40',
  RESOLVED: 'bg-[#00E5A0]/15 text-[#00E5A0] border-[#00E5A0]/40',
  COMPLETED: 'bg-[#00E5A0]/15 text-[#00E5A0] border-[#00E5A0]/40',
  SUCCESS: 'bg-[#00E5A0]/15 text-[#00E5A0] border-[#00E5A0]/40',
  CLOSED: 'bg-[#00E5A0]/15 text-[#00E5A0] border-[#00E5A0]/40',
  FAILED: 'bg-[#FF4757]/15 text-[#FF4757] border-[#FF4757]/40',
  REJECTED: 'bg-[#FF4757]/15 text-[#FF4757] border-[#FF4757]/40',
  OPEN: 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40',
  IN_PROGRESS: 'bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/40',
};

export function SeverityBadge({ severity }: { severity?: string | null }) {
  const key = (severity || 'LOW').toUpperCase();
  return (
    <span
      className={cn(
        'inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-semibold tracking-wide border',
        SEVERITY_STYLES[key] || 'bg-slate-800 text-slate-300 border-slate-700'
      )}
    >
      {key}
    </span>
  );
}

export function StatusBadge({ status }: { status?: string | null }) {
  const key = (status || 'UNKNOWN').toUpperCase();
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium border',
        STATUS_STYLES[key] || 'bg-slate-800/80 text-slate-300 border-slate-700'
      )}
    >
      <span className="w-1.5 h-1.5 rounded-full bg-current" />
      {key.replace(/_/g, ' ')}
    </span>
  );
}

export function RiskBadge({ risk }: { risk?: string | null }) {
  const key = (risk || 'UNKNOWN').toUpperCase();
  const style =
    key === 'HIGH' || key === 'CRITICAL'
      ? 'bg-[#FF4757]/15 text-[#FF4757] border-[#FF4757]/40'
      : key === 'MEDIUM'
      ? 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/40'
      : 'bg-[#00E5A0]/15 text-[#00E5A0] border-[#00E5A0]/40';

  return (
    <span className={cn('inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold border', style)}>
      {key} RISK
    </span>
  );
}
