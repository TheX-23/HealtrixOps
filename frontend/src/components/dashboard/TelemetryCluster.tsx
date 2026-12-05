import { SpeedometerGauge } from './SpeedometerGauge';
import { UptimeInstrument } from './UptimeInstrument';
import type { SystemMetrics } from '@/types/api';

function capacity(used?: number, available?: number, total?: number, divisor = 1) {
  const format = (value?: number) => typeof value === 'number' ? (value / divisor).toFixed(1) : '—';
  return format(used) + ' used · ' + format(available) + ' free · ' + format(total) + ' GiB total';
}

export function TelemetryCluster({ sample, state, receivedAt }: {
  sample?: SystemMetrics;
  state: string;
  receivedAt: number;
}) {
  const updated = sample?.collected_at ? Date.parse(sample.collected_at) : receivedAt;
  const cpuDetail = typeof sample?.cpu_logical_cores === 'number'
    ? sample.cpu_logical_cores + ' logical cores' : 'Core count unavailable';
  return (
    <section className="telemetry-cluster" aria-label="Infrastructure instruments">
      <div className="telemetry-cluster-meta">
        <span>{sample?.scope || 'Backend runtime'} · {state}</span>
        <span>{updated ? 'Last sample ' + new Date(updated).toLocaleTimeString() : 'Awaiting first sample'}</span>
      </div>
      <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <SpeedometerGauge label="CPU Utilization" value={sample?.cpu_percent} accentColor="#22D3EE"
          detail={cpuDetail} state={state} />
        <SpeedometerGauge label="Memory Usage" value={sample?.memory_percent} accentColor="#F59E0B"
          detail={sample && capacity(sample.memory_used_mb, sample.memory_available_mb, sample.memory_total_mb, 1024)}
          thresholds={{ elevated: 80, critical: 90 }} state={state} />
        <SpeedometerGauge label="Disk Usage" value={sample?.disk_percent} accentColor="#10B981"
          detail={sample && [sample.disk_filesystem, capacity(sample.disk_used_gb, sample.disk_available_gb, sample.disk_total_gb)].filter(Boolean).join(' · ')}
          thresholds={{ elevated: 85, critical: 95 }} state={state} />
        <UptimeInstrument uptimeSeconds={sample?.uptime_seconds} bootTime={sample?.boot_time} sampleAt={receivedAt} state={state} />
      </div>
    </section>
  );
}
