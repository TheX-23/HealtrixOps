import { useEffect, useState } from 'react';

export function UptimeInstrument({
  uptimeSeconds,
  disconnected = false,
}: {
  uptimeSeconds: number | null | undefined;
  disconnected?: boolean;
}) {
  const hasValue = !disconnected && typeof uptimeSeconds === 'number' && !Number.isNaN(uptimeSeconds);
  const [liveSeconds, setLiveSeconds] = useState<number>(uptimeSeconds || 0);

  useEffect(() => {
    if (typeof uptimeSeconds === 'number') {
      setLiveSeconds(uptimeSeconds);
    }
  }, [uptimeSeconds]);

  useEffect(() => {
    if (!hasValue) return;
    const id = window.setInterval(() => {
      setLiveSeconds((s) => s + 1);
    }, 1000);
    return () => clearInterval(id);
  }, [hasValue]);

  const d = Math.floor(liveSeconds / 86400);
  const h = Math.floor((liveSeconds % 86400) / 3600);
  const m = Math.floor((liveSeconds % 3600) / 60);
  const s = Math.floor(liveSeconds % 60);
  const pad = (n: number) => String(n).padStart(2, '0');

  return (
    <div className="glass-card glass-card-hover rounded-2xl p-4 flex flex-col items-center justify-between space-y-2">
      <div className="w-full flex items-center justify-between">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#94A3B8]">
          System Uptime
        </span>
        <span
          className="text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded border"
          style={{
            color: hasValue ? '#10B981' : '#64748B',
            borderColor: hasValue ? '#10B98140' : '#64748B40',
            backgroundColor: hasValue ? '#10B98115' : '#64748B15',
          }}
        >
          {hasValue ? 'ONLINE' : 'OFFLINE'}
        </span>
      </div>

      <div className="relative w-36 h-28 flex items-center justify-center">
        <svg viewBox="0 0 120 100" className="w-full h-full">
          <circle
            cx="60"
            cy="52"
            r="40"
            fill="none"
            stroke="#161B1F"
            strokeWidth="4"
          />
          <circle
            cx="60"
            cy="52"
            r="40"
            fill="none"
            stroke={hasValue ? '#10B981' : '#252D32'}
            strokeWidth="2"
            strokeDasharray="4 6"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center pt-1">
          <div className="text-sm font-mono font-bold text-[#F1F5F9] tracking-wider">
            {hasValue ? `${pad(d)}:${pad(h)}:${pad(m)}:${pad(s)}` : '—:—:—:—'}
          </div>
          <div className="text-[9px] font-mono text-[#64748B] mt-0.5">DD : HH : MM : SS</div>
        </div>
      </div>

      <div className="text-[11px] font-mono text-[#64748B] truncate w-full text-center">
        {hasValue ? 'Continuous Host Uptime' : 'Telemetry disconnected'}
      </div>
    </div>
  );
}
