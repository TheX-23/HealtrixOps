import { lazy, Suspense, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Maximize2, MessageSquare, X } from 'lucide-react';
const CopilotView = lazy(() => import('./CopilotView').then((module) => ({ default: module.CopilotView })));

export function FloatingCopilot() {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  // Hide floating widget on the dedicated /copilot page
  if (location.pathname === '/copilot') return null;

  return (
    <>
      {open && (
        <div className="fixed bottom-20 right-5 z-50 w-[92vw] sm:w-[420px] h-[560px] max-h-[75vh] shadow-2xl rounded-2xl border border-[#8B5CF6]/40 bg-[#030B17] flex flex-col overflow-hidden">
          <div className="flex items-center justify-end gap-1.5 px-3 py-1.5 bg-[#06101E] border-b border-[#1B3045]">
            <button
              onClick={() => {
                setOpen(false);
                navigate('/copilot');
              }}
              title="Open full-screen Copilot"
              className="p-1 text-[#94A3B8] hover:text-[#00E5FF] cursor-pointer"
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setOpen(false)}
              title="Close"
              className="p-1 text-[#94A3B8] hover:text-[#FF4757] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="flex-1 min-h-0">
            <Suspense fallback={<p className="p-4 text-sm">Loading Copilot?</p>}>
              <CopilotView compact />
            </Suspense>
          </div>
        </div>
      )}

      <button
        onClick={() => setOpen((o) => !o)}
        aria-label="Toggle Healtrix AI Copilot"
        className="fixed bottom-5 right-5 z-50 w-12 h-12 rounded-2xl bg-gradient-to-br from-[#8B5CF6] to-[#00E5FF] text-[#030B17] shadow-[0_0_24px_rgba(0,229,255,0.35)] hover:scale-105 transition-transform flex items-center justify-center cursor-pointer"
      >
        {open ? <X className="w-5 h-5" /> : <MessageSquare className="w-5 h-5" />}
      </button>
    </>
  );
}
