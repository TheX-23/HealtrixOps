import { cn } from '@/utils/format';

interface SpeedometerGaugeProps {
  label: string;
  value: number | null | undefined;
  accentColor: string;
  subtitle?: string;
  disconnected?: boolean;
  thresholds?: { elevated: number; critical: number };
}

export function SpeedometerGauge({
  label,
  value,
  accentColor,
  subtitle,
  disconnected = false,
  thresholds = { elevated: 60, critical: 80 },
}: SpeedometerGaugeProps) {
  const hasValue = !disconnected && typeof value === 'number' && !Number.isNaN(value);
  const clamped = hasValue ? Math.min(100, Math.max(0, value)) : 0;

  const status = !hasValue
    ? { text: 'OFFLINE', color: '#64748B' }
    : clamped >= thresholds.critical
    ? { text: 'CRITICAL', color: '#EF4444' }
    : clamped >= thresholds.elevated
    ? { text: 'ELEVATED', color: '#F59E0B' }
    : { text: 'NORMAL', color: '#10B981' };

  const activeColor = !hasValue
    ? '#252D32'
    : clamped >= thresholds.critical
    ? '#EF4444'
    : clamped >= thresholds.elevated
    ? '#F59E0B'
    : accentColor;

  // 240-degree arc from -210deg to +30deg (radius 44, center 60,60)
  const r = 44;
  const circumference = 2 * Math.PI * r;
  const arcLength = circumference * (240 / 360);
  const dashOffset = arcLength - (arcLength * clamped) / 100;
  const needleAngle = -120 + (clamped / 100) * 240;

  return (
    <div className="glass-card glass-card-hover rounded-2xl p-4 flex flex-col items-center justify-between space-y-2">
      <div className="w-full flex items-center justify-between">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#94A3B8]">
          {label}
        </span>
        <span
          className={cn('text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded border')}
          style={{
            color: status.color,
            borderColor: `${status.color}40`,
            backgroundColor: `${status.color}15`,
          }}
        >
          {status.text}
        </span>
      </div>

      <div className="relative w-36 h-28 flex items-center justify-center">
        <svg viewBox="0 0 120 100" className="w-full h-full overflow-visible">
          {/* Background 240-deg track */}
          <circle
            cx="60"
            cy="60"
            r={r}
            fill="none"
            stroke="#161B1F"
            strokeWidth="8"
            strokeDasharray={`${arcLength} ${circumference}`}
            strokeLinecap="round"
            transform="rotate(150 60 60)"
          />

          {/* Active glowing arc */}
          <circle
            cx="60"
            cy="60"
            r={r}
            fill="none"
            stroke={activeColor}
            strokeWidth="8"
            strokeDasharray={`${arcLength} ${circumference}`}
            strokeDashoffset={dashOffset}
            strokeLinecap="round"
            transform="rotate(150 60 60)"
            style={{
              transition: 'stroke-dashoffset 0.65s cubic-bezier(0.22, 1, 0.36, 1), stroke 0.3s ease',
              filter: hasValue ? `drop-shadow(0 0 6px ${activeColor}66)` : 'none',
            }}
          />

          {/* Needle */}
          <g
            transform={`rotate(${needleAngle} 60 60)`}
            style={{ transition: 'transform 0.65s cubic-bezier(0.22, 1, 0.36, 1)' }}
          >
            <line
              x1="60"
              y1="60"
              x2="60"
              y2="24"
              stroke={hasValue ? '#F1F5F9' : '#64748B'}
              strokeWidth="2"
              strokeLinecap="round"
            />
            <circle cx="60" cy="60" r="4" fill={activeColor} />
          </g>

          {/* Scale labels */}
          <text x="16" y="88" fill="#64748B" fontSize="8" fontFamily="JetBrains Mono">0</text>
          <text x="94" y="88" fill="#64748B" fontSize="8" fontFamily="JetBrains Mono">100</text>
        </svg>

        <div className="absolute bottom-1 text-center">
          <div className="text-xl font-mono font-bold text-[#F1F5F9] tracking-tight">
            {hasValue ? `${clamped.toFixed(1)}%` : '—'}
          </div>
        </div>
      </div>

      <div className="text-[11px] font-mono text-[#64748B] truncate w-full text-center">
        {subtitle || (hasValue ? 'Live Psutil Telemetry' : 'Awaiting telemetry')}
      </div>
    </div>
  );
}
