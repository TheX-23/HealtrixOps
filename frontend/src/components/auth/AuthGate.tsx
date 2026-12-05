import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { KeyRound, Lock, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import { authApi } from '@/api/auth';
import { ApiError } from '@/api/client';
import { useAppStore } from '@/store/useAppStore';

export function AuthGate() {
  const queryClient = useQueryClient();
  const authError = useAppStore((s) => s.authError);
  const setAuthSession = useAppStore((s) => s.setAuthSession);

  const [tokenInput, setTokenInput] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = tokenInput.trim()
      .replace(/^(?:ADMIN_API_TOKEN|OPERATOR_API_TOKEN)\s*=\s*/, '')
      .replace(/^Bearer\s+/i, '')
      .trim()
      .replace(/^(["'])(.*)\1$/, '$2');
    if (!trimmed) {
      setLocalError('Enter your operator or administrator access token.');
      return;
    }

    setSubmitting(true);
    setLocalError(null);
    try {
      const session = await authApi.login(trimmed);
      setAuthSession(trimmed, session.actor, session.role);
      setTokenInput('');
      queryClient.invalidateQueries();
      toast.success(`Signed in as ${session.actor} (${session.role})`);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Authentication failed.';
      setLocalError(
        err instanceof ApiError && err.status === 401
          ? 'This token was rejected. Use the current operator or administrator token for this server.'
          : message,
      );
    } finally {
      setSubmitting(false);
    }
  };

  const displayError = localError ?? (tokenInput ? null : authError);

  return (
    <div className="min-h-[70vh] flex items-center justify-center px-4">
      <div className="glass-card workspace-auth rounded-2xl p-6 sm:p-8 max-w-md w-full space-y-6 border border-[#1B3045]">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl bg-[#00E5FF]/15 border border-[#00E5FF]/40 flex items-center justify-center text-[#00E5FF]">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-[#F1F5F9]">HealtrixOps Command Access</h2>
            <p className="text-xs text-[#94A3B8]">
              Authenticate with your server-issued operator or administrator token
            </p>
          </div>
        </div>

        {displayError && (
          <div role="alert" className="p-3 rounded-xl bg-[#FF4757]/10 border border-[#FF4757]/35 text-xs text-[#FF4757]">
            {displayError}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="healtrix-auth-token" className="block text-xs text-[#94A3B8] mb-1.5">
              Access Token
            </label>
            <div className="relative">
              <KeyRound className="w-4 h-4 text-[#94A3B8] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="healtrix-auth-token"
                type="password"
                autoComplete="off"
                value={tokenInput}
                onChange={(e) => {
                  setTokenInput(e.target.value);
                  setLocalError(null);
                }}
                placeholder="Enter access token..."
                disabled={submitting}
                className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#06101E] border border-[#1B3045] text-xs text-[#F1F5F9] placeholder:text-[#94A3B8]/60 focus:outline-none focus:border-[#00E5FF]/60"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#00E5FF] hover:bg-[#00E5FF]/90 disabled:opacity-60 text-[#030B17] text-xs font-semibold cursor-pointer transition-colors"
          >
            <Lock className="w-3.5 h-3.5" />
            {submitting ? 'Verifying Credential...' : 'Sign In'}
          </button>
        </form>

        <p className="text-[11px] text-[#94A3B8] leading-relaxed">
          Credentials are held in memory only for this session and are never persisted to browser
          storage.
        </p>
      </div>
    </div>
  );
}
