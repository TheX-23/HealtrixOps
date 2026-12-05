import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, Sparkles, MonitorPlay, ArrowRight } from 'lucide-react';
import { useAppStore } from '@/store/useAppStore';

const COMMANDS = [
  { label: 'Overview Command Center', path: '/' },
  { label: 'Incident Center', path: '/incidents' },
  { label: 'Live Monitoring', path: '/monitoring' },
  { label: 'AI Investigation', path: '/ai-diagnosis' },
  { label: 'HealtrixOps AI Copilot', path: '/copilot' },
  { label: 'Automated Runbooks', path: '/runbooks' },
  { label: 'Runbook Executions', path: '/executions' },
  { label: 'Security & Approvals', path: '/approvals' },
  { label: 'ITSM Tickets', path: '/tickets' },
  { label: 'Analytics Dashboard', path: '/analytics' },
  { label: 'Incident Simulator', path: '/simulator' },
  { label: 'Audit Logs', path: '/audit' },
  { label: 'Settings', path: '/settings' },
];

export function CommandPalette({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const navigate = useNavigate();
  const toggleDemoMode = useAppStore((s) => s.toggleDemoMode);
  const [query, setQuery] = useState('');

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (open) onClose();
      } else if (e.key === 'Escape' && open) {
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  const filtered = COMMANDS.filter((c) =>
    c.label.toLowerCase().includes(query.trim().toLowerCase())
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-24 bg-black/70 backdrop-blur-sm p-4"
      onClick={onClose}
    >
      <div
        className="glass-card rounded-2xl max-w-lg w-full overflow-hidden border border-[#8B5CF6]/40"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2.5 px-4 py-3 border-b border-slate-800">
          <Search className="w-4 h-4 text-[#94A3B8]" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to page or run command..."
            className="flex-1 bg-transparent text-xs text-[#F8FAFC] placeholder:text-[#94A3B8] focus:outline-none"
          />
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#161D2D] text-[#94A3B8]">ESC</span>
        </div>

        <div className="max-h-72 overflow-y-auto p-2 space-y-1">
          <button
            onClick={() => {
              toggleDemoMode();
              onClose();
            }}
            className="w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs text-[#22D3EE] hover:bg-[#161D2D] cursor-pointer"
          >
            <span className="flex items-center gap-2">
              <MonitorPlay className="w-3.5 h-3.5" />
              Toggle Hackathon Demo Mode
            </span>
            <Sparkles className="w-3.5 h-3.5" />
          </button>

          {filtered.map((cmd) => (
            <button
              key={cmd.path}
              onClick={() => {
                navigate(cmd.path);
                onClose();
              }}
              className="w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs text-[#F8FAFC] hover:bg-[#161D2D] cursor-pointer"
            >
              <span>{cmd.label}</span>
              <ArrowRight className="w-3.5 h-3.5 text-[#94A3B8]" />
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
