import { useEffect, useRef } from 'react';
import { useHud } from './store';
import { Orb, type OrbTone } from './Orb';

/**
 * Presence: one living line that says what Reo is doing, in place of a decorative orb.
 *   idle      a slow breath           listening  moves with the microphone level
 *   thinking  a pulse travelling      acting     the pulse, with ticks for each step
 *   approval  an amber hold           fault      flat and red
 */
type Mode = 'idle' | 'listening' | 'thinking' | 'acting' | 'approval' | 'fault' | 'offline';

const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export function usePresenceMode(): Mode {
  const conn = useHud((s) => s.conn);
  const agent = useHud((s) => s.agent);
  const hearing = useHud((s) => s.voice.active);
  if (conn !== 'online') return 'offline';
  if (hearing) return 'listening';
  if (agent === 'awaiting_approval') return 'approval';
  if (agent === 'error') return 'fault';
  if (agent === 'acting') return 'acting';
  if (agent === 'thinking') return 'thinking';
  return 'idle';
}

export function PresenceLine({ mode }: { mode: Mode }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const modeRef = useRef(mode);
  modeRef.current = mode;
  const level = useRef(0);
  const kick = useRef<() => void>(() => {});
  useEffect(() => useHud.subscribe((s) => { level.current = s.voice.level; }), []);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;
    let raf = 0;
    let smooth = 0;
    let energy = 0;
    const draw = (now: number) => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      if (!w || !h) { raf = requestAnimationFrame(draw); return; }
      if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
        canvas.width = Math.round(w * dpr);
        canvas.height = Math.round(h * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      const m = modeRef.current;
      const quiet = still();
      const t = quiet ? 0 : now / 1000;
      const mid = h / 2;
      const color = m === 'approval' ? css('--amber') : m === 'fault' || m === 'offline' ? css('--danger')
        : m === 'idle' ? css('--text-faint') : css('--ion');

      // Target energy per mode; the line eases toward it so changes never snap.
      smooth += ((m === 'listening' ? Math.min(1, level.current * 1.6) : 0) - smooth) * 0.25;
      const target = m === 'listening' ? 0.25 + smooth * 0.75 : m === 'thinking' || m === 'acting' ? 0.35
        : m === 'approval' ? 0.22 : m === 'idle' ? 0.08 : 0;
      energy += (target - energy) * 0.08;

      // A soft fade at both ends so the line reads as a signal, not a border.
      const grad = ctx.createLinearGradient(0, 0, w, 0);
      grad.addColorStop(0, 'transparent');
      grad.addColorStop(0.12, color);
      grad.addColorStop(0.88, color);
      grad.addColorStop(1, 'transparent');
      ctx.strokeStyle = grad;
      ctx.lineWidth = m === 'idle' ? 1.25 : 1.75;
      ctx.lineCap = 'round';
      if (m === 'offline') ctx.setLineDash([3, 6]); else ctx.setLineDash([]);

      const amp = (h * 0.36) * energy;
      const pulseX = ((t * 0.32) % 1.4 - 0.2) * w; // travels left to right, then rests briefly off-screen
      ctx.beginPath();
      for (let x = 0; x <= w; x += 2) {
        const u = x / w;
        const edge = Math.sin(Math.PI * u); // calm at the ends, alive in the middle
        let y = Math.sin(u * 9 + t * 1.6) * 0.55 + Math.sin(u * 23 - t * 2.3) * 0.3 + Math.sin(u * 41 + t * 3.1) * 0.15;
        if (m === 'thinking' || m === 'acting') {
          const d = (x - pulseX) / (w * 0.08);
          y = y * 0.35 + Math.exp(-d * d) * Math.sin(u * 60 - t * 8) * 1.4;
        }
        const yy = mid + y * amp * edge;
        if (x === 0) ctx.moveTo(x, yy); else ctx.lineTo(x, yy);
      }
      ctx.stroke();

      if (m === 'acting') {
        ctx.fillStyle = color;
        for (let i = 1; i < 12; i++) {
          const x = (i / 12) * w;
          ctx.globalAlpha = Math.max(0, 1 - Math.abs(x - pulseX) / (w * 0.25)) * 0.9;
          ctx.fillRect(x - 0.75, mid - 5, 1.5, 10);
        }
        ctx.globalAlpha = 1;
      }
      if (!quiet || m === 'listening') raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    const wake = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(draw); };
    kick.current = wake;
    document.addEventListener('visibilitychange', wake);
    return () => { cancelAnimationFrame(raf); document.removeEventListener('visibilitychange', wake); };
  }, []);

  // With reduced motion the loop stops after one frame, so draw again when the mode changes.
  useEffect(() => { kick.current(); }, [mode]);
  return <canvas ref={ref} className="presence__line" aria-hidden="true" />;
}

const WORDS: Record<Mode, string> = {
  idle: 'Ready', listening: 'Listening', thinking: 'Thinking', acting: 'Working', approval: 'Needs your OK', fault: 'Something went wrong', offline: 'Reconnecting',
};

const TONE: Record<Mode, OrbTone> = {
  idle: 'normal', listening: 'normal', thinking: 'normal', acting: 'normal', approval: 'amber', fault: 'error', offline: 'off',
};

export function Presence() {
  const mode = usePresenceMode();
  const level = useHud((s) => s.voice.level);
  const detail = useHud((s) => s.agentDetail);
  const hotkey = useHud((s) => s.hotkeys.summon);
  const wake = useHud((s) => s.integrations?.wake);
  const name = (useHud((s) => s.settings?.assistant_name) || 'Reo').replace(/\./g, '');
  const hint = mode === 'idle'
    ? (wake && wake.state === 'listening' ? `Say “${name}” or press ${hotkey}` : `Press ${hotkey} to talk, or type below`)
    : mode === 'listening' ? 'Go ahead — I act when you pause'
    : mode === 'approval' ? 'Review the request on the right'
    : mode === 'offline' ? 'The core is restarting'
    : detail || '';
  return (
    <div className={`presence presence--${mode}`} role="status" aria-live="polite">
      <div className="presence__words">
        <span className="presence__state"><Orb small level={mode === 'listening' ? level : 0} busy={mode === 'thinking' || mode === 'acting'} tone={TONE[mode]} />{WORDS[mode]}</span>
        {hint && <span className="presence__hint" title={hint}>{hint}</span>}
      </div>
      <PresenceLine mode={mode} />
    </div>
  );
}
