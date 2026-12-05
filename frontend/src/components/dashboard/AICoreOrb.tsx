import { motion } from 'framer-motion';
import { cn } from '@/utils/format';

export type AICoreState =
  | 'monitoring'
  | 'investigating'
  | 'executing'
  | 'awaiting_approval'
  | 'recovered'
  | 'critical';

const STATE_CONFIG: Record<
  AICoreState,
  { color: string; glow: string; label: string; sublabel: string }
> = {
  monitoring: {
    color: '#22D3EE',
    glow: 'rgba(34, 211, 238, 0.35)',
    label: 'Monitoring',
    sublabel: 'Telemetry stream nominal',
  },
  investigating: {
    color: '#8B5CF6',
    glow: 'rgba(139, 92, 246, 0.45)',
    label: 'Investigating',
    sublabel: 'AI root-cause analysis active',
  },
  executing: {
    color: '#22D3EE',
    glow: 'rgba(34, 211, 238, 0.45)',
    label: 'Executing',
    sublabel: 'Running automated runbook',
  },
  awaiting_approval: {
    color: '#F59E0B',
    glow: 'rgba(245, 158, 11, 0.4)',
    label: 'Awaiting Approval',
    sublabel: 'Human authorization required',
  },
  recovered: {
    color: '#10B981',
    glow: 'rgba(16, 185, 129, 0.4)',
    label: 'Recovered',
    sublabel: 'Incident verified & resolved',
  },
  critical: {
    color: '#F43F5E',
    glow: 'rgba(244, 63, 94, 0.45)',
    label: 'Critical Alert',
    sublabel: 'Immediate attention required',
  },
};

export function mapStatusToCoreState(status?: string | null): AICoreState {
  const s = (status || '').toUpperCase();
  if (s === 'ANALYZING') return 'investigating';
  if (s === 'EXECUTING' || s === 'APPROVED') return 'executing';
  if (s === 'PENDING_APPROVAL') return 'awaiting_approval';
  if (s === 'RESOLVED') return 'recovered';
  if (s === 'FAILED' || s === 'CRITICAL' || s === 'DETECTED') return 'critical';
  return 'monitoring';
}

export function AICoreOrb({
  state,
  size = 'md',
}: {
  state: AICoreState;
  size?: 'md' | 'lg';
}) {
  const cfg = STATE_CONFIG[state];
  const dim = size === 'lg' ? 128 : 96;

  return (
    <div className="flex items-center gap-4">
      <div
        className="relative flex items-center justify-center shrink-0"
        style={{ width: dim, height: dim }}
      >
        {/* Outer ambient halo */}
        <motion.div
          className="absolute inset-0 rounded-full"
          style={{
            background: `radial-gradient(circle, ${cfg.glow} 0%, transparent 70%)`,
          }}
          animate={
            state === 'recovered'
              ? { scale: [1, 1.2, 1], opacity: [0.6, 0.9, 0.6] }
              : { scale: [0.95, 1.08, 0.95], opacity: [0.5, 0.85, 0.5] }
          }
          transition={{ duration: state === 'critical' ? 1.4 : 2.8, repeat: Infinity, ease: 'easeInOut' }}
        />

        {/* Orbital SVG */}
        <svg viewBox="0 0 120 120" className="w-full h-full">
          <motion.circle
            cx="60"
            cy="60"
            r="50"
            fill="none"
            stroke={cfg.color}
            strokeWidth="1.5"
            strokeDasharray="10 8"
            strokeOpacity="0.55"
            animate={{ rotate: state === 'investigating' || state === 'executing' ? 360 : 120 }}
            transition={{
              duration: state === 'investigating' ? 4 : 14,
              repeat: Infinity,
              ease: 'linear',
            }}
            style={{ transformOrigin: '60px 60px' }}
          />
          <motion.circle
            cx="60"
            cy="60"
            r="38"
            fill="none"
            stroke={cfg.color}
            strokeWidth="2"
            strokeDasharray={state === 'executing' ? '40 20' : '60 180'}
            strokeLinecap="round"
            animate={{ rotate: -360 }}
            transition={{ duration: state === 'executing' ? 2.5 : 8, repeat: Infinity, ease: 'linear' }}
            style={{ transformOrigin: '60px 60px' }}
          />
          <circle cx="60" cy="60" r="24" fill="#080B14" stroke={cfg.color} strokeWidth="2" />
          <motion.circle
            cx="60"
            cy="60"
            r="10"
            fill={cfg.color}
            animate={{ scale: [0.85, 1.15, 0.85] }}
            transition={{ duration: 2, repeat: Infinity, ease: 'easeInOut' }}
            style={{ transformOrigin: '60px 60px' }}
          />
        </svg>
      </div>

      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span
            className={cn('w-2 h-2 rounded-full')}
            style={{ backgroundColor: cfg.color, boxShadow: `0 0 8px ${cfg.color}` }}
          />
          <span className="text-sm font-display font-semibold text-[#F8FAFC]">{cfg.label}</span>
        </div>
        <p className="text-xs text-[#94A3B8] mt-0.5">{cfg.sublabel}</p>
      </div>
    </div>
  );
}
