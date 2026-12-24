import { useEffect } from 'react';
import type { ThemeId } from './protocol';

/** The two looks the stylesheet defines. `auto` resolves to one of them from the Windows setting. */
export type Look = 'ember' | 'paper';

export const THEME_CHOICES: { id: ThemeId; name: string; help: string }[] = [
  { id: 'auto', name: 'Match Windows', help: 'Ember after dark, Paper in the day — follows your Windows setting.' },
  { id: 'ember', name: 'Ember', help: 'Warm graphite with an ember accent. Easy on the eyes at night.' },
  { id: 'paper', name: 'Paper', help: 'Warm paper and ink. Calm and readable in daylight.' },
];

const prefersLight = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: light)').matches;

/** Older saved names (ion, holographic, sovereign) were all dark looks. */
export function resolveLook(theme: ThemeId | string | null | undefined): Look {
  if (theme === 'paper') return 'paper';
  if (theme === 'auto' || theme == null || theme === '') return prefersLight() ? 'paper' : 'ember';
  return 'ember';
}

export function applyLook(theme: ThemeId | string | null | undefined): Look {
  const look = resolveLook(theme);
  document.documentElement.setAttribute('data-theme', look);
  document.documentElement.style.colorScheme = look === 'paper' ? 'light' : 'dark';
  return look;
}

/** Keep the page's look in step with the saved theme, and with Windows while it is `auto`. */
export function useLook(theme: ThemeId | string | null | undefined): void {
  useEffect(() => {
    applyLook(theme);
    if (theme !== 'auto' && theme != null) return;
    const mq = window.matchMedia?.('(prefers-color-scheme: light)');
    const onChange = () => applyLook(theme);
    mq?.addEventListener('change', onChange);
    return () => mq?.removeEventListener('change', onChange);
  }, [theme]);
}
