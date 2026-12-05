import { useEffect, useState } from 'react';

export function UptimeInstrument({ uptimeSeconds, bootTime, sampleAt, state }: {
  uptimeSeconds?: number | null;
  bootTime?: string;
  sampleAt: number;
  state: string;
}) {
  const [now, setNow] = useState(Date.now);
  const live = state === 'Live' && uptimeSeconds != null;
  useEffect(() => {
    if (!live) return;
    const timer = window.setInterval(() => setNow(Date.now()), 250);
    return () => window.clearInterval(timer);
  }, [live]);
  const seconds = (uptimeSeconds ?? 0) + (live ? Math.max(0, Math.floor((now - sampleAt) / 1000)) : 0);
  const parts = [Math.floor(seconds / 86400), Math.floor(seconds / 3600) % 24, Math.floor(seconds / 60) % 60, seconds % 60];
  const boot = bootTime ? new Date(bootTime).toLocaleString() : null;
  return (
    <article className="telemetry-instrument uptime-instrument" data-live={live || undefined}>
      <header><h3>System Uptime</h3><span className="instrument-status">{live ? 'Live' : state === 'Live' ? 'Unavailable' : state}</span></header>
      <div className="instrument-dial">
        <svg viewBox="0 0 180 134" aria-hidden="true">
          <circle cx="90" cy="67" r="55" className="uptime-track" />
          <circle cx="90" cy="67" r="60" className="uptime-ring" pathLength="120" strokeDasharray="1 2" />
          <circle cx="90" cy="67" r="52" className="uptime-orbit" pathLength="100" strokeDasharray="16 84" />
        </svg>
        <div className="uptime-digits" aria-label="Days, hours, minutes, seconds">
          <span>{uptimeSeconds == null ? '—' : parts.map((part) => String(part).padStart(2, '0')).join(':')}</span>
          <small>DAY · HR · MIN · SEC</small>
        </div>
      </div>
      <p title={boot || undefined}>{boot ? 'Booted ' + boot : 'Boot time unavailable'}</p>
    </article>
  );
}
