import type { CSSProperties } from 'react';
import './orb.css';

export type OrbTone = 'normal' | 'amber' | 'error' | 'off';

/** Reo's orb: a swirl of light in a glass ball. It turns slowly, spins while busy and swells with the voice. */
export function Orb({ level = 0, busy = false, tone = 'normal', small = false }: { level?: number; busy?: boolean; tone?: OrbTone; small?: boolean }) {
  const cls = ['mini-orb', small && 'mini-orb--small', busy && 'is-busy', tone !== 'normal' && `is-${tone}`].filter(Boolean).join(' ');
  return (
    <span className={cls} style={{ '--lvl': String(Math.min(1, level * 1.8)) } as CSSProperties} aria-hidden="true">
      <i className="mini-orb__swirl" /><i className="mini-orb__glass" />
    </span>
  );
}
