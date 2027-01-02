import { useEffect, useRef, useState } from 'react';
import './mini.css';
import { Orb } from './Orb';
import { findSite } from './text';
import { send } from './socket';
import { useHud } from './store';

/**
 * The mini bar and its answer card: small always-on-top windows that show Reo at work while the main window is out
 * of sight. The host (reo/core/minibar.py) refuses to show them while the main window is in front.
 */
export type MiniKind = 'bar' | 'toast';

interface HostApi {
  status(): Promise<{ away: boolean }>;
  fit(w: number, h: number, innerW: number): Promise<boolean>;
  show(): Promise<boolean>;
  hide(): Promise<boolean>;
  open_reo(): Promise<boolean>;
  show_folder(path: string): Promise<boolean>;
}

const host = (): HostApi | null => (window as unknown as { pywebview?: { api?: HostApi } }).pywebview?.api ?? null;

/** Ask the host to show or hide this window while `want` holds, re-asking so it appears once Reo's window is left. */
function useVisible(want: boolean) {
  useEffect(() => {
    const ask = () => { void (want ? host()?.show() : host()?.hide()); };
    ask();
    window.addEventListener('pywebviewready', ask);
    const id = want ? window.setInterval(ask, 1200) : undefined;
    return () => { window.removeEventListener('pywebviewready', ask); if (id) window.clearInterval(id); };
  }, [want]);
}

/** Tell the host the card's size, so the window is exactly the card. */
function useFit(ref: React.RefObject<HTMLDivElement | null>, key: unknown) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const report = () => { const r = el.getBoundingClientRect(); void host()?.fit(r.width + 20, r.height + 20, window.innerWidth); }; // with the 10px for the shadow
    report();
    window.addEventListener('pywebviewready', report);
    const ro = new ResizeObserver(report);
    ro.observe(el);
    return () => { ro.disconnect(); window.removeEventListener('pywebviewready', report); };
  }, [ref, key]);
}

/** Is Reo's window open but the user in another app? Asked of the host a few times a second. */
function useAway(): boolean {
  const [away, setAway] = useState(false);
  useEffect(() => {
    let alive = true;
    const ask = async () => {
      try { const s = await host()?.status(); if (alive && s) setAway(!!s.away); } catch { /* host not ready yet */ }
    };
    void ask();
    const id = window.setInterval(() => void ask(), 500);
    window.addEventListener('pywebviewready', ask);
    return () => { alive = false; window.clearInterval(id); window.removeEventListener('pywebviewready', ask); };
  }, []);
  return away;
}

const STEP_WORDS: Record<string, string> = {
  website_build: 'Building the page', files_open: 'Opening it', browser_open: 'Opening the browser',
  web_search: 'Searching the web', browser_search: 'Searching the web', app_open: 'Opening the app',
  memory_remember: 'Remembering that', shell_run: 'Running a command',
};

function stepText(tool: string, summary: string): string {
  return STEP_WORDS[tool] ?? (summary ? summary.slice(0, 80) : tool.replace(/_/g, ' '));
}

export function MiniBar() {
  const voice = useHud((s) => s.voice);
  const agent = useHud((s) => s.agent);
  const busy = useHud((s) => s.busy);
  const approvals = useHud((s) => s.approvals);
  const talkKey = useHud((s) => s.hotkeys.summon);
  const name = useHud((s) => s.settings?.assistant_name) || 'Reo';
  const step = useHud((s) => [...s.activity].reverse().find((r) => r.status === 'running' || r.status === 'waiting'));
  const online = useHud((s) => s.conn === 'online');
  const away = useAway();
  const working = busy || agent === 'thinking' || agent === 'acting';
  // Reo's window stands aside as this bar while you work in another app; it also appears for a spoken request
  // when the window is closed to the tray.
  const mode = !online ? null : voice.active ? 'listening' : approvals.length ? 'approval' : working ? 'working'
    : away ? 'ready' : null;
  useVisible(mode !== null);
  if (!mode) return <div className="mini-root" />;
  const bars = voice.levels.slice(-7);
  while (bars.length < 7) bars.unshift(0);
  const plain = name.replace(/\./g, '');
  const shown = plain.charAt(0).toUpperCase() + plain.slice(1);
  const label = { listening: 'Listening', approval: 'Needs your OK', working: 'Working', ready: 'Ready' }[mode];
  const heard = voice.text.length > 64 ? `…${voice.text.slice(-62)}` : voice.text; // the latest words stay in view
  const text = mode === 'listening' ? (heard || 'Go ahead, I\'m listening…')
    : mode === 'approval' ? approvals[0].summary || `${shown} wants to do something and needs your OK.`
      : mode === 'working' ? (step ? `${stepText(step.tool, step.summary)}…` : 'Thinking…')
        : `Say “${shown}” or press ${talkKey}`;
  const open = () => void host()?.open_reo();
  return (
    <div className="mini-root mini-root--bar">
      <div className={`mini-bar mini-bar--${mode}`} role="status" aria-live="polite">
        <button type="button" className="mini-bar__open" onClick={open} aria-label={`Open ${shown}: ${label}. ${text}`}>
          <Orb level={mode === 'listening' ? voice.level : 0} busy={mode === 'working'} />
          <span className="mini-bar__text"><small>{label}</small><span>{text}</span></span>
        </button>
        {mode === 'listening' && (
          <>
            <div className="mini-bars" aria-hidden="true">{bars.map((l, i) => <i key={i} style={{ height: `${6 + Math.min(1, l * 2.2) * 20}px` }} />)}</div>
            <button type="button" className="mini-btn" onClick={() => send({ type: 'voice.stop' })}>Send</button>
          </>
        )}
        {mode === 'working' && <button type="button" className="mini-btn mini-btn--quiet" onClick={() => send({ type: 'run.cancel' })}>Stop</button>}
        {mode === 'approval' && <button type="button" className="mini-btn mini-btn--primary" onClick={open}>Open {shown}</button>}
        {mode === 'ready' && (
          <>
            <button type="button" className="mini-btn mini-btn--icon" onClick={() => send({ type: 'voice.listen' })} aria-label={`Talk (${talkKey})`}>
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><rect x="9" y="2" width="6" height="12" rx="3" /><path d="M5 10a7 7 0 0 0 14 0M12 17v5" /></svg>
            </button>
            <button type="button" className="mini-btn" onClick={open}>Open</button>
          </>
        )}
      </div>
    </div>
  );
}


interface Card { id: string; title: string; text: string; folder: string | null; error: boolean }

/** A finished answer becomes a card: "Your website is ready" with Show folder, or the reply itself. */
export function toastFor(id: string, text: string, error = false): Card {
  const found = findSite(text);
  const site = found && [found.path, found.path];
  if (site) {
    return { id, title: 'Your website is ready', text: "It's open in your browser.", folder: site[1], error: false };
  }
  const clean = text.replace(/\s+/g, ' ').trim();
  return { id, title: error ? 'Something went wrong' : 'Reo', text: clean.length > 180 ? `${clean.slice(0, 177)}…` : clean, folder: null, error };
}

export function MiniToast() {
  const [card, setCard] = useState<Card | null>(null);
  const live = useRef(new Set<string>());
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => useHud.subscribe((s, prev) => {
    // Only replies seen streaming here become cards, so loading the history never pops one up.
    for (const item of s.transcript) {
      if (item.kind !== 'assistant') continue;
      if (item.streaming) live.current.add(item.id);
      else if (live.current.delete(item.id) && item.text.trim()) setCard(toastFor(item.id, item.text));
    }
    const last = s.transcript[s.transcript.length - 1];
    if (last && last !== prev.transcript[prev.transcript.length - 1] && last.kind === 'notice' && last.level === 'error') {
      setCard(toastFor(last.id, last.text, true));
    }
  }), []);
  useEffect(() => {
    if (!card) return;
    const id = window.setTimeout(() => setCard(null), card.folder ? 12_000 : 9_000);
    return () => window.clearTimeout(id);
  }, [card]);
  useVisible(card !== null);
  useFit(box, card);
  if (!card) return <div className="mini-root" />;
  return (
    <div className="mini-root mini-root--toast">
      <div ref={box} className={`mini-toast${card.error ? ' is-error' : ''}`} role="status" aria-live="polite">
        <div className="mini-toast__head"><Orb small tone={card.error ? 'error' : 'normal'} />{card.title}
          <button type="button" className="mini-x" aria-label="Close" onClick={() => setCard(null)}>×</button></div>
        <p>{card.text}</p>
        <div className="mini-toast__acts">
          {card.folder && <button type="button" className="mini-btn mini-btn--primary" onClick={() => void host()?.show_folder(card.folder!)}>Show folder</button>}
          {card.folder && <button type="button" className="mini-btn" onClick={() => { setCard(null); send({ type: 'voice.listen' }); }}>Change it</button>}
          {!card.folder && <button type="button" className="mini-btn" onClick={() => void host()?.open_reo()}>Open Reo</button>}
        </div>
      </div>
    </div>
  );
}
