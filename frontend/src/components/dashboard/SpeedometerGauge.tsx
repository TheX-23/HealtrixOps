import type { CSSProperties } from 'react';

const radius = 55;
const center = 90;
const originY = 78;
const arc = Math.PI * radius * 4 / 3;
const point = (angle: number, r: number) => [
  center + Math.sin(angle * Math.PI / 180) * r,
  originY - Math.cos(angle * Math.PI / 180) * r,
];
const ticks = Array.from({ length: 51 }, (_, index) => {
  const angle = -120 + index * 4.8;
  return { index, outside: point(angle, 64), inside: point(angle, index % 5 ? 60 : 57), label: point(angle, 75) };
});

export function SpeedometerGauge({
  label, value, accentColor, detail, state, thresholds = { elevated: 60, critical: 80 },
}: {
  label: string;
  value: number | null | undefined;
  accentColor: string;
  detail?: string;
  state: string;
  thresholds?: { elevated: number; critical: number };
}) {
  const valid = typeof value === 'number' && Number.isFinite(value);
  const reading = valid ? Math.min(100, Math.max(0, value)) : 0;
  const live = state === 'Live' && valid;
  const critical = live && reading >= thresholds.critical;
  const elevated = live && reading >= thresholds.elevated;
  const tone = !live ? '#64748B' : critical ? '#EF4444' : elevated ? '#F59E0B' : accentColor;
  const status = !live ? (state === 'Live' ? 'Unavailable' : state) : critical ? 'Critical' : elevated ? 'Elevated' : 'Normal';

  return (
    <article className="telemetry-instrument" style={{ '--instrument-tone': tone } as CSSProperties}
      data-alert={critical || undefined} title={detail}>
      <header><h3>{label}</h3><span className="instrument-status">{status}</span></header>
      <div className="instrument-dial">
        <svg viewBox="0 0 180 134" aria-hidden="true">
          <circle cx={center} cy={originY} r={radius} className="instrument-track" transform="rotate(150 90 78)"
            strokeDasharray={arc + ' ' + 2 * Math.PI * radius} />
          <circle cx={center} cy={originY} r={radius} className="instrument-arc" transform="rotate(150 90 78)"
            strokeDasharray={arc + ' ' + 2 * Math.PI * radius} strokeDashoffset={arc * (1 - reading / 100)} />
          {ticks.map(({ index, inside, outside, label: location }) => (
            <g key={index}>
              <line x1={inside[0]} y1={inside[1]} x2={outside[0]} y2={outside[1]}
                className={index % 5 ? 'instrument-tick' : 'instrument-tick instrument-tick-major'} />
              {index % 10 === 0 && <text x={location[0]} y={location[1]} textAnchor="middle" dominantBaseline="middle">{index * 2}</text>}
            </g>
          ))}
          {valid && <g className="instrument-needle" style={{ transform: 'rotate(' + (-120 + reading * 2.4) + 'deg)' }}>
            <path d="M 88 85 L 90 30 L 92 85 Z" />
          </g>}
          <circle cx={center} cy={originY} r="3.5" className="instrument-pivot" />
        </svg>
        <output aria-label={label}>{valid ? reading.toFixed(1) : '—'}{valid && <small>%</small>}</output>
      </div>
      <p>{detail || '—'}</p>
    </article>
  );
}
