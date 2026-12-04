import { useEffect, useRef } from 'react';
import type { AICoreState } from './AICoreOrb';

const STATE_COLORS: Record<AICoreState, { primary: string; secondary: string; label: string }> = {
  monitoring: { primary: '#22D3EE', secondary: '#F59E0B', label: 'MONITORING' },
  investigating: { primary: '#FF9D24', secondary: '#22D3EE', label: 'INVESTIGATING' },
  executing: { primary: '#22D3EE', secondary: '#10B981', label: 'EXECUTING' },
  awaiting_approval: { primary: '#F59E0B', secondary: '#FF9D24', label: 'AWAITING APPROVAL' },
  recovered: { primary: '#10B981', secondary: '#22D3EE', label: 'RECOVERY VERIFIED' },
  critical: { primary: '#EF4444', secondary: '#F59E0B', label: 'CRITICAL FAILURE' },
};

export function NeuralSphere({ state }: { state: AICoreState }) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const mouseRef = useRef({ x: 0, y: 0 });
  const cfg = STATE_COLORS[state];

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let rafId = 0;
    let angleY = 0;
    let angleX = 0.25;
    let paused = false;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      canvas.width = rect.width * dpr;
      canvas.height = rect.height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();

    // Generate Fibonacci sphere points
    const N = 220;
    const points: Array<{ x: number; y: number; z: number }> = [];
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < N; i++) {
      const y = 1 - (i / (N - 1)) * 2;
      const radiusAtY = Math.sqrt(1 - y * y);
      const theta = goldenAngle * i;
      points.push({
        x: Math.cos(theta) * radiusAtY,
        y,
        z: Math.sin(theta) * radiusAtY,
      });
    }

    const onVis = () => {
      paused = document.hidden;
    };
    document.addEventListener('visibilitychange', onVis);
    window.addEventListener('resize', resize);

    const draw = () => {
      if (!paused) {
        const w = canvas.width / dpr;
        const h = canvas.height / dpr;
        const cx = w / 2;
        const cy = h / 2;
        const R = Math.min(w, h) * 0.36;

        ctx.clearRect(0, 0, w, h);

        // Ambient core glow
        const grad = ctx.createRadialGradient(cx, cy, R * 0.1, cx, cy, R * 1.3);
        grad.addColorStop(0, `${cfg.primary}22`);
        grad.addColorStop(0.6, `${cfg.secondary}0A`);
        grad.addColorStop(1, 'transparent');
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, w, h);

        const speed = state === 'investigating' || state === 'executing' ? 0.012 : 0.004;
        if (!reducedMotion) {
          angleY += speed;
          angleX = 0.25 + mouseRef.current.y * 0.25;
        }

        const cosY = Math.cos(angleY + mouseRef.current.x * 0.35);
        const sinY = Math.sin(angleY + mouseRef.current.x * 0.35);
        const cosX = Math.cos(angleX);
        const sinX = Math.sin(angleX);

        const projected = points.map((p) => {
          const x1 = p.x * cosY - p.z * sinY;
          const z1 = p.z * cosY + p.x * sinY;
          const y2 = p.y * cosX - z1 * sinX;
          const z2 = z1 * cosX + p.y * sinX;
          const scale = 2.4 / (2.4 - z2);
          return {
            sx: cx + x1 * R * scale,
            sy: cy + y2 * R * scale,
            z: z2,
            scale,
          };
        });

        // Draw neural connections for front-facing nodes
        ctx.lineWidth = 0.7;
        for (let i = 0; i < projected.length; i += 2) {
          const a = projected[i];
          if (a.z < -0.2) continue;
          for (let j = i + 1; j < Math.min(i + 12, projected.length); j++) {
            const b = projected[j];
            const dx = a.sx - b.sx;
            const dy = a.sy - b.sy;
            const dist = dx * dx + dy * dy;
            if (dist < (R * 0.42) ** 2) {
              ctx.strokeStyle = i % 3 === 0 ? `${cfg.secondary}35` : `${cfg.primary}40`;
              ctx.beginPath();
              ctx.moveTo(a.sx, a.sy);
              ctx.lineTo(b.sx, b.sy);
              ctx.stroke();
            }
          }
        }

        // Draw particles
        for (let i = 0; i < projected.length; i++) {
          const p = projected[i];
          const alpha = Math.max(0.15, (p.z + 1) / 2);
          ctx.fillStyle = i % 5 === 0 ? cfg.secondary : cfg.primary;
          ctx.globalAlpha = alpha;
          ctx.beginPath();
          ctx.arc(p.sx, p.sy, Math.max(1.1, p.scale * 1.4), 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.globalAlpha = 1;
      }
      rafId = requestAnimationFrame(draw);
    };

    rafId = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(rafId);
      document.removeEventListener('visibilitychange', onVis);
      window.removeEventListener('resize', resize);
    };
  }, [cfg.primary, cfg.secondary, state]);

  return (
    <div
      className="relative w-full h-64 sm:h-72 rounded-xl bg-[#07090B] border border-[#252D32] overflow-hidden"
      onMouseMove={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        mouseRef.current = {
          x: ((e.clientX - rect.left) / rect.width - 0.5) * 2,
          y: ((e.clientY - rect.top) / rect.height - 0.5) * 2,
        };
      }}
    >
      <canvas ref={canvasRef} className="w-full h-full block" />
      <div className="absolute top-3 left-3 flex items-center gap-2 px-2.5 py-1 rounded-md bg-[#101416]/90 border border-[#252D32] text-[10px] font-mono">
        <span
          className="w-2 h-2 rounded-full"
          style={{ backgroundColor: cfg.primary, boxShadow: `0 0 8px ${cfg.primary}` }}
        />
        <span className="text-[#F1F5F9] tracking-wider">{cfg.label}</span>
      </div>
      <div className="absolute bottom-3 right-3 text-[10px] font-mono text-[#64748B]">
        HEALTRIX NEURAL CORE // 220 NODES
      </div>
    </div>
  );
}
