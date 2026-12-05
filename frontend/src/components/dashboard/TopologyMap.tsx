import { useState } from 'react';
import { Server, Database, Box, Activity, BrainCircuit } from 'lucide-react';
import { cn } from '@/utils/format';

interface TopologyNode {
  id: string;
  label: string;
  role: string;
  x: number;
  y: number;
  status: 'healthy' | 'warning' | 'critical';
  icon: typeof Server;
}

export function TopologyMap({
  backendHealthy,
  dbConnected,
  hasCriticalIncident,
}: {
  backendHealthy: boolean;
  dbConnected: boolean;
  hasCriticalIncident: boolean;
}) {
  const [selectedId, setSelectedId] = useState<string>('ai-agent');

  const nodes: TopologyNode[] = [
    {
      id: 'app-server',
      label: 'FastAPI Server',
      role: 'API & WebSocket Gateway',
      x: 50,
      y: 22,
      status: backendHealthy ? (hasCriticalIncident ? 'warning' : 'healthy') : 'critical',
      icon: Server,
    },
    {
      id: 'ai-agent',
      label: 'Healtrix AI Core',
      role: 'Groq / Gemini Triage Engine',
      x: 50,
      y: 52,
      status: backendHealthy ? 'healthy' : 'warning',
      icon: BrainCircuit,
    },
    {
      id: 'database',
      label: 'SQLite / DB',
      role: 'Incident & Audit Store',
      x: 18,
      y: 78,
      status: dbConnected ? 'healthy' : 'critical',
      icon: Database,
    },
    {
      id: 'docker',
      label: 'Docker Targets',
      role: 'Controlled Demo Containers',
      x: 50,
      y: 84,
      status: hasCriticalIncident ? 'warning' : 'healthy',
      icon: Box,
    },
    {
      id: 'monitor',
      label: 'Telemetry Agent',
      role: 'Psutil Metrics Collector',
      x: 82,
      y: 78,
      status: backendHealthy ? 'healthy' : 'critical',
      icon: Activity,
    },
  ];

  const selected = nodes.find((n) => n.id === selectedId) || nodes[1];

  const statusColor = (s: TopologyNode['status']) =>
    s === 'healthy' ? '#10B981' : s === 'warning' ? '#F59E0B' : '#F43F5E';

  return (
    <div className="glass-card rounded-2xl p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-display font-semibold text-[#F8FAFC]">
            Infrastructure Topology
          </h2>
          <p className="text-xs text-[#94A3B8]">
            Illustrative service dependency map with live health states
          </p>
        </div>
        <span className="px-2 py-0.5 rounded-md bg-[#161D2D] border border-slate-700/60 text-[10px] text-[#94A3B8]">
          Illustrative Topology
        </span>
      </div>

      <div className="relative h-56 rounded-xl bg-[#080B14] border border-slate-800/80 overflow-hidden bg-command-grid">
        <svg className="absolute inset-0 w-full h-full pointer-events-none">
          {[
            ['app-server', 'ai-agent'],
            ['ai-agent', 'database'],
            ['ai-agent', 'docker'],
            ['ai-agent', 'monitor'],
          ].map(([fromId, toId]) => {
            const a = nodes.find((n) => n.id === fromId)!;
            const b = nodes.find((n) => n.id === toId)!;
            return (
              <line
                key={`${fromId}-${toId}`}
                x1={`${a.x}%`}
                y1={`${a.y}%`}
                x2={`${b.x}%`}
                y2={`${b.y}%`}
                stroke="rgba(139, 92, 246, 0.35)"
                strokeWidth="1.5"
                strokeDasharray="4 4"
              />
            );
          })}
        </svg>

        {nodes.map((node) => {
          const Icon = node.icon;
          const color = statusColor(node.status);
          const isSelected = node.id === selectedId;
          return (
            <button
              key={node.id}
              onClick={() => setSelectedId(node.id)}
              style={{ left: `${node.x}%`, top: `${node.y}%` }}
              className={cn(
                'absolute -translate-x-1/2 -translate-y-1/2 flex items-center gap-2 px-2.5 py-1.5 rounded-xl bg-[#111827]/95 border text-xs transition-all cursor-pointer',
                isSelected
                  ? 'border-[#8B5CF6] shadow-[0_0_16px_rgba(139,92,246,0.35)] scale-105'
                  : 'border-slate-700/70 hover:border-slate-500'
              )}
            >
              <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: color }} />
              <Icon className="w-3.5 h-3.5 text-[#22D3EE] shrink-0" />
              <span className="font-medium text-[#F8FAFC] whitespace-nowrap text-[11px]">
                {node.label}
              </span>
            </button>
          );
        })}
      </div>

      <div className="flex items-center justify-between text-xs px-3 py-2 rounded-xl bg-[#0D111C] border border-slate-800/80">
        <div>
          <span className="font-semibold text-[#F8FAFC]">{selected.label}</span>
          <span className="text-[#94A3B8] ml-2">— {selected.role}</span>
        </div>
        <span
          className="text-[11px] font-semibold uppercase"
          style={{ color: statusColor(selected.status) }}
        >
          {selected.status}
        </span>
      </div>
    </div>
  );
}
